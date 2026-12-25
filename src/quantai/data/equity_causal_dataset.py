"""Separate causal as-of feature construction and later target evaluation, local fixtures only."""

from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from quantai.data.attested_equity_panel import _date, _known_event_dates, _load_identity, _time
from quantai.data.equity_asof_replay import _decision, _inventory, _schedule, _spell
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, sha256_file, verify_manifest
from quantai.data.pit import PointInTimeUniverse
from quantai.data.provider_attestation import read_attestation_bundle

FILES = {"causal_equity_features": "features.parquet", "causal_equity_targets": "targets.parquet",
         "causal_equity_metadata": "metadata.json"}


def _load(root: Path, scope: str):
    inventory = _inventory(root)
    calendar = pd.DatetimeIndex(pd.read_csv(root / "calendar.csv")["date"].map(_date))
    if calendar.empty or not calendar.is_unique or not calendar.is_monotonic_increasing:
        raise ValueError("invalid explicit expected-session calendar")
    universe = PointInTimeUniverse.from_intervals(pd.read_csv(root / "membership.csv"))
    identities = _load_identity(root / "instrument_map.csv")
    decisions = _schedule(root / "decisions.csv", calendar)
    if not decisions["event_session"].eq(decisions["decision_session"]).all():
        raise ValueError("feature decision must anchor the same explicit event and decision session; no stale-anchor substitution")
    if scope not in {"synthetic_fixture", "authorized_local_response"}:
        raise ValueError("explicit source scope required")
    return inventory, calendar, universe, identities, decisions


def _capture_headers(root: Path, scope: str):
    """Read only envelope timestamps/scope, not future response price payloads."""
    headers = []
    for path in sorted((root / "snapshots").iterdir()):
        env = json.loads((path / "attestation.json").read_text(encoding="utf-8"))
        if env["request"]["source_scope"] != scope:
            raise ValueError("mixed capture scopes prohibited")
        headers.append((path, _time(env["request"]["captured_at"])))
    return headers


def _captures_before(headers, cutoff, calendar, identities, cache):
    """Verify/parse only payloads with declared capture timestamp at or before this cutoff."""
    selected = []
    for path, captured in headers:
        if captured > cutoff:
            continue
        if path not in cache:
            env, bars = read_attestation_bundle(path)
            r = env["request"]
            lo, hi = _date(r["start"]), _date(r["end"])
            expected = list(calendar[(calendar >= lo) & (calendar <= hi)].strftime("%Y-%m-%d"))
            if lo < calendar[0] or hi > calendar[-1] or not expected or expected != r["expected_sessions"]:
                raise ValueError("capture expected-session scope differs from calendar")
            mapped = identities[(identities["provider"] == r["provider"]) & (identities["symbol"] == r["symbol"])
                                & (identities["exchange"] == r["exchange"]) & (identities["exchange_timezone"] == r["exchange_timezone"])
                                & (identities["start"] <= lo) & (identities["end"] >= hi)]
            if len(mapped) != 1 or _time(r["captured_at"]) != captured:
                raise ValueError("capture lacks unique dated identity or stable capture time")
            cache[path] = {"env": env, "request": r, "captured": captured, "lo": lo, "hi": hi,
                           "ticker": mapped.iloc[0]["ticker"], "identity_index": int(mapped.index[0]),
                           "bars": bars.set_index("date"), "events": _known_event_dates((path / "response.json").read_bytes(), r)}
        selected.append(cache[path])
    return selected


def _positive_int(value, label):
    if type(value) is not int or value < 1:
        raise ValueError(f"{label} must be a positive integer")


def _segments(capture, days, ticker, universe, identities):
    """No bridging of membership, identity, missing expected bars or capture requests."""
    first, last = days[0], days[-1]
    spell = _spell(universe, ticker, first)
    if spell is None or any(_spell(universe, ticker, d) != spell for d in days):
        return None, "membership_spell_boundary"
    identity = identities.loc[capture["identity_index"]]
    if first < identity["start"] or last > identity["end"]:
        return None, "instrument_identity_boundary"
    if first < capture["lo"] or last > capture["hi"]:
        return None, "capture_request_boundary"
    labels = list(days.strftime("%Y-%m-%d"))
    if not set(labels).issubset(capture["bars"].index):
        return None, "missing_expected_session_bar"
    if set(labels[1:]) & capture["events"]:
        return None, "provider_declared_corporate_event"
    return capture["bars"].loc[labels], "provider_claim_only"


def build_features(input_root: Path, *, scope: str, lookback: int) -> tuple[pd.DataFrame, dict]:
    """No evaluation cutoff, target horizon or target object is accepted by this function."""
    _positive_int(lookback, "lookback")
    root = Path(input_root).resolve()
    inventory, calendar, universe, identities, decisions = _load(root, scope)
    headers, parsed = _capture_headers(root, scope), {}
    rows = []
    for decision in decisions.itertuples(index=False):
        captures = _captures_before(headers, decision.decision_at, calendar, identities, parsed)
        lookup = {c["env"]["snapshot_id"]: c for c in captures}
        replay = _decision(decision, captures, universe, identities, calendar)
        anchor = decision.event_session
        pos = calendar.get_loc(anchor)
        row = {"decision_id": decision.decision_id, "ticker": decision.ticker, "anchor_session": anchor.date().isoformat(),
               "decision_at_utc": decision.decision_at.isoformat(), "feature_status": replay["status"],
               "feature_snapshot_id": replay["snapshot_id"], "feature_response_sha256": replay["response_sha256"],
               "feature_capture_at_utc": replay["captured_at_utc"], "anchor_source_timestamp_utc": replay["source_timestamp_utc"],
               "lookback_returns": lookback, "feature_window_start": None, "feature_window_end": anchor.date().isoformat(),
               "rolling_mean_return": None, "rolling_std_return": None, "rolling_cumulative_return": None,
               "feature_basis": "local_provider_claim_only"}
        if replay["status"] != "available_provider_claim":
            rows.append(row)
            continue
        if pos < lookback:
            row["feature_status"] = "insufficient_expected_session_history"
            rows.append(row)
            continue
        days = calendar[pos - lookback:pos + 1]
        row["feature_window_start"] = days[0].date().isoformat()
        capture = lookup[replay["snapshot_id"]]
        bars, status = _segments(capture, days, decision.ticker, universe, identities)
        row["feature_status"] = status
        if bars is not None:
            if any(_time(t) > decision.decision_at for t in bars["source_timestamp_utc"]) or capture["captured"] > decision.decision_at:
                raise ValueError("feature source timestamp or capture exceeds decision")
            prices = bars["close"].to_numpy(dtype=float)
            returns = prices[1:] / prices[:-1] - 1.
            row.update({"rolling_mean_return": float(returns.mean()), "rolling_std_return": float(returns.std(ddof=0)),
                        "rolling_cumulative_return": float(prices[-1] / prices[0] - 1.)})
        rows.append(row)
    result = pd.DataFrame(rows)
    if _inventory(root) != inventory:
        raise ValueError("source inventory changed during feature construction")
    metadata = {"input_sha256": inventory, "lookback_returns": lookback, "decision_count": len(result),
                "available_features": int(result["feature_status"].eq("provider_claim_only").sum()),
                "status_counts": {str(k): int(v) for k, v in result["feature_status"].value_counts().sort_index().items()},
                "future_capture_payloads_parsed_by_feature_builder": False,
                "inventory_note": "Future file bytes are hashed only for source integrity; future response price payloads are not parsed."}
    return result, metadata


def _pick_target(captures, ticker, start, end, cutoff):
    # Target uses one capture spanning the whole future measurement interval; no stitching.
    matches = [c for c in captures if c["ticker"] == ticker and c["lo"] <= start and c["hi"] >= end and c["captured"] <= cutoff]
    if not matches:
        return None, "no_target_capture_by_evaluation_cutoff"
    if len({c["env"]["request_identity_sha256"] for c in matches}) != 1:
        return None, "ambiguous_target_request_windows"
    matches.sort(key=lambda c: (c["captured"], c["env"]["snapshot_id"]), reverse=True)
    if len(matches) > 1 and matches[0]["captured"] == matches[1]["captured"]:
        return None, "ambiguous_target_capture_timestamp"
    return matches[0], "provider_claim_only"


def build_targets(input_root: Path, *, scope: str, horizon: int, evaluation_cutoff: str,
                  decision_ids: set[str] | None = None) -> tuple[pd.DataFrame, dict]:
    """Independent later target evaluation; no feature data or feature snapshot is consumed."""
    _positive_int(horizon, "horizon")
    root = Path(input_root).resolve()
    cutoff = _time(evaluation_cutoff)
    inventory, calendar, universe, identities, decisions = _load(root, scope)
    if decision_ids is not None:
        if not decision_ids or not decision_ids.issubset(set(decisions["decision_id"])):
            raise ValueError("target replay decision subset must be nonempty and known")
        decisions = decisions[decisions["decision_id"].isin(decision_ids)].copy()
    captures = _captures_before(_capture_headers(root, scope), cutoff, calendar, identities, {})
    rows = []
    for decision in decisions.itertuples(index=False):
        anchor = decision.event_session
        if cutoff <= decision.decision_at:
            raise ValueError("evaluation cutoff must be strictly after every decision")
        pos = calendar.get_loc(anchor)
        row = {"decision_id": decision.decision_id, "ticker": decision.ticker, "target_anchor_session": anchor.date().isoformat(),
               "target_end_session": None, "evaluation_cutoff_utc": cutoff.isoformat(), "target_horizon_sessions": horizon,
               "target_status": "target_horizon_outside_calendar", "target_snapshot_id": None, "target_response_sha256": None,
               "target_capture_at_utc": None, "target_anchor_source_timestamp_utc": None, "target_end_source_timestamp_utc": None,
               "target_anchor_close_from_evaluation_vintage": None, "target_end_close_from_evaluation_vintage": None,
               "target_provider_claim_return": None, "target_basis": "local_provider_claim_only"}
        if pos + horizon >= len(calendar):
            rows.append(row)
            continue
        days = calendar[pos:pos + horizon + 1]
        end = days[-1]
        row["target_end_session"] = end.date().isoformat()
        # Require same membership and explicit identity across target interval before choosing vintage.
        member_spell = _spell(universe, decision.ticker, anchor)
        if member_spell is None or any(_spell(universe, decision.ticker, d) != member_spell for d in days):
            row["target_status"] = "membership_spell_boundary"
            rows.append(row)
            continue
        identity = identities[(identities["ticker"] == decision.ticker) & (identities["start"] <= anchor) & (identities["end"] >= end)]
        if len(identity) != 1:
            row["target_status"] = "instrument_identity_boundary"
            rows.append(row)
            continue
        zone = ZoneInfo(identity.iloc[0]["exchange_timezone"])
        if decision.decision_at.astimezone(zone).date() != anchor.date():
            raise ValueError("decision instant does not map to target anchor exchange-local session")
        if cutoff.astimezone(zone).date() < end.date():
            row["target_status"] = "evaluation_cutoff_precedes_target_session"
            rows.append(row)
            continue
        capture, status = _pick_target(captures, decision.ticker, anchor, end, cutoff)
        row["target_status"] = status
        if capture is None:
            rows.append(row)
            continue
        row.update({"target_snapshot_id": capture["env"]["snapshot_id"],
                    "target_response_sha256": capture["env"]["response_sha256"],
                    "target_capture_at_utc": capture["captured"].isoformat()})
        bars, status = _segments(capture, days, decision.ticker, universe, identities)
        row["target_status"] = status
        if bars is not None:
            if any(_time(t) > cutoff for t in bars["source_timestamp_utc"]) or capture["captured"] > cutoff:
                raise ValueError("target source timestamp or capture exceeds evaluation cutoff")
            # A future endpoint is not a target if it predates the actual decision instant.
            if _time(bars.iloc[-1]["source_timestamp_utc"]) <= decision.decision_at:
                raise ValueError("target endpoint not strictly after decision")
            a, b = float(bars.iloc[0]["close"]), float(bars.iloc[-1]["close"])
            row.update({"target_anchor_source_timestamp_utc": bars.iloc[0]["source_timestamp_utc"],
                        "target_end_source_timestamp_utc": bars.iloc[-1]["source_timestamp_utc"],
                        "target_anchor_close_from_evaluation_vintage": a,
                        "target_end_close_from_evaluation_vintage": b, "target_provider_claim_return": b / a - 1.})
        rows.append(row)
    result = pd.DataFrame(rows)
    if _inventory(root) != inventory:
        raise ValueError("source inventory changed during target evaluation")
    metadata = {"input_sha256": inventory, "horizon_sessions": horizon, "evaluation_cutoff_utc": cutoff.isoformat(),
                "decision_count": len(result), "available_targets": int(result["target_status"].eq("provider_claim_only").sum()),
                "status_counts": {str(k): int(v) for k, v in result["target_status"].value_counts().sort_index().items()},
                "basis": "single evaluation vintage; no mixing feature-time anchor price with later adjusted close"}
    return result, metadata


def build_separated(root: Path, *, scope: str, lookback: int, horizon: int, evaluation_cutoff: str) -> dict:
    features, fmeta = build_features(root, scope=scope, lookback=lookback)
    targets, tmeta = build_targets(root, scope=scope, horizon=horizon, evaluation_cutoff=evaluation_cutoff)
    if fmeta["input_sha256"] != tmeta["input_sha256"] or not features["decision_id"].equals(targets["decision_id"]):
        raise ValueError("feature and target source inventory/decision identity mismatch")
    metadata = {"schema_version": 1, "source_scope": scope, "features": fmeta, "targets": tmeta,
                "feature_target_joint_materialized": False, "real_market_evidence_admitted": False,
                "historical_publication_vintage_verified": False,
                "interpretation": "Local as-of provider claims only; later target evaluation isolated. No verified market returns."}
    return {"features": features, "targets": targets, "metadata": metadata}


def write_separated(root: Path, output: Path, **settings) -> dict:
    root, out = Path(root).resolve(), Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):
        raise ValueError("output must be a fresh separate directory")
    built = build_separated(root, **settings)
    out.mkdir(parents=True, exist_ok=False)
    for key in ("features", "targets"):
        built[key].to_parquet(out / f"{key}.parquet", index=False)
    meta = built["metadata"]
    meta["output_sha256"] = {k: sha256_file(out / f"{k}.parquet") for k in ("features", "targets")}
    meta["metadata_sha256"] = lineage_digest(meta)
    (out / "metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    manifest = {"datasets": {}}
    for name, filename in FILES.items():
        key = filename.split(".")[0]
        register_dataset(manifest, name, source="Local causal attested-equity fixture replay",
                         licence="Local fixture or caller-asserted scope only", path=filename,
                         rows=len(built[key]) if key != "metadata" else None,
                         coverage={"decisions": meta["features"]["decision_count"]},
                         synthetic=meta["source_scope"] == "synthetic_fixture", base_dir=out,
                         notes="Separate feature and evaluation target tables; no market evidence or publication-vintage validation.")
    save_manifest(manifest, out / "manifest.yaml")
    return meta


def audit_separated(root: Path, output: Path) -> dict:
    out = Path(output)
    manifest = load_manifest(out / "manifest.yaml")
    if issues := verify_manifest(manifest, out, names=FILES):
        raise ValueError(f"causal bundle manifest gate: {issues}")
    meta = json.loads((out / "metadata.json").read_text(encoding="utf-8"))
    digest = meta.pop("metadata_sha256")
    if lineage_digest(meta) != digest:
        raise ValueError("causal bundle metadata digest mismatch")
    for name, filename in FILES.items():
        entry = manifest["datasets"][name]
        if entry["path"] != filename or entry["synthetic"] != (meta["source_scope"] == "synthetic_fixture"):
            raise ValueError("causal bundle manifest scope/path mismatch")
    hashes = meta.pop("output_sha256")
    rebuilt = build_separated(root, scope=meta["source_scope"], lookback=meta["features"]["lookback_returns"],
                              horizon=meta["targets"]["horizon_sessions"], evaluation_cutoff=meta["targets"]["evaluation_cutoff_utc"])
    if meta != rebuilt["metadata"]:
        raise ValueError("causal bundle metadata differs from source replay")
    for key in ("features", "targets"):
        path = out / f"{key}.parquet"
        entry = manifest["datasets"][f"causal_equity_{key}"]
        if entry["rows"] != len(rebuilt[key]) or sha256_file(path) != hashes[key] or not pd.read_parquet(path).equals(rebuilt[key]):
            raise ValueError(f"causal {key} rows differ from source replay")
    return {"status": "local_causal_separation_replayed", "metadata_sha256": digest, **meta}
