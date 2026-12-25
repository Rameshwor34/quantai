"""Per-decision offline replay of local attested provider claims.

No historical-as-issued claim: only capture timestamps recorded in local attestations are used.
"""

from __future__ import annotations

import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from quantai.data.attested_equity_panel import (
    SCOPES,
    _date,
    _input_files,
    _known_event_dates,
    _load_identity,
    _time,
)
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, sha256_file, verify_manifest
from quantai.data.pit import PointInTimeUniverse
from quantai.data.provider_attestation import read_attestation_bundle

FILES = {"asof_equity_decisions": "decisions.parquet", "asof_equity_metadata": "metadata.json"}


def _inventory(root: Path) -> dict:
    files = _input_files(root)
    decisions = root / "decisions.csv"
    if not decisions.is_file() or not decisions.resolve().is_relative_to(root.resolve()):
        raise ValueError("explicit local decision schedule required")
    return {**files, "decisions.csv": sha256_file(decisions)}


def _schedule(path: Path, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    columns = ["decision_id", "ticker", "decision_at", "decision_session", "event_session"]
    raw = pd.read_csv(path, dtype=str)
    if not set(columns).issubset(raw.columns) or raw.empty:
        raise ValueError("nonempty explicit decision schedule required")
    f = raw[columns].copy()
    if f.isna().any().any() or f["decision_id"].duplicated().any() or not f["ticker"].map(lambda t: bool(t.strip()) and t == t.strip()).all():
        raise ValueError("invalid or duplicate decision identity")
    f["decision_at"] = f["decision_at"].map(_time)
    for col in ("decision_session", "event_session"):
        f[col] = f[col].map(_date)
        if not f[col].isin(calendar).all():
            raise ValueError("decision and event sessions must be in explicit calendar")
    if (f["event_session"] > f["decision_session"]).any():
        raise ValueError("historical event session cannot follow decision session")
    if f.duplicated(["ticker", "decision_at", "event_session"]).any():
        raise ValueError("duplicate ticker/event/decision instant")
    return f.sort_values(["decision_at", "decision_id"]).reset_index(drop=True)


def _captures(root: Path, scope: str, calendar: pd.DatetimeIndex, identities: pd.DataFrame) -> list:
    if scope not in SCOPES:
        raise ValueError("explicit local source scope required")
    result = []
    for folder in sorted((root / "snapshots").iterdir()):
        env, bars = read_attestation_bundle(folder)
        r = env["request"]
        if r["source_scope"] != scope:
            raise ValueError("mixed capture scopes prohibited")
        lo, hi = _date(r["start"]), _date(r["end"])
        expected = list(calendar[(calendar >= lo) & (calendar <= hi)].strftime("%Y-%m-%d"))
        if lo < calendar[0] or hi > calendar[-1] or not expected or expected != r["expected_sessions"]:
            raise ValueError("capture expected-session scope differs from replay calendar")
        mapped = identities[(identities["provider"] == r["provider"]) & (identities["symbol"] == r["symbol"])
                            & (identities["exchange"] == r["exchange"]) & (identities["exchange_timezone"] == r["exchange_timezone"])
                            & (identities["start"] <= lo) & (identities["end"] >= hi)]
        if len(mapped) != 1:
            raise ValueError("capture lacks unique dated identity")
        result.append({"env": env, "request": r, "captured": _time(r["captured_at"]), "lo": lo, "hi": hi,
                       "ticker": mapped.iloc[0]["ticker"], "identity_index": int(mapped.index[0]),
                       "bars": bars.set_index("date"), "events": _known_event_dates((folder / "response.json").read_bytes(), r)})
    return result


def _spell(universe, ticker, day):
    for i, (s, e) in enumerate(universe.intervals.get(ticker, [])):
        if day >= s and (e is None or day <= e):
            return i
    return None


def _decision(row, captures, universe, identities, calendar):
    event, session, instant = row.event_session, row.decision_session, row.decision_at
    target = event.date().isoformat()
    base = {"decision_id": row.decision_id, "ticker": row.ticker, "decision_at_utc": instant.isoformat(),
            "decision_session": session.date().isoformat(), "event_session": target,
            "status": "unresolved", "snapshot_id": None, "source_timestamp_utc": None, "captured_at_utc": None,
            "response_sha256": None, "source_symbol": None, "exchange_timezone": None, "identity_reference": None,
            "close": None, "volume": None, "prior_available_close": None, "revision_delta": None,
            "return_status": "unavailable", "provider_claim_return": None, "future_captures_excluded": 0,
            "eligible_captures": 0, "older_available_captures": 0}
    spell = _spell(universe, row.ticker, event)
    decision_spell = _spell(universe, row.ticker, session)
    if spell is None or spell != decision_spell:
        return {**base, "status": "not_in_same_membership_spell"}
    maps = identities[(identities["ticker"] == row.ticker) & (identities["start"] <= event) & (identities["end"] >= session)]
    if len(maps) != 1:
        return {**base, "status": "not_in_same_instrument_identity"}
    identity = maps.iloc[0]
    zone = ZoneInfo(identity["exchange_timezone"])
    if instant.astimezone(zone).date() != session.date():
        raise ValueError("decision instant does not map to declared exchange-local decision session")
    matching = [c for c in captures if c["identity_index"] == maps.index[0] and c["lo"] <= event <= c["hi"]]
    available = [c for c in matching if c["captured"] <= instant]
    base["future_captures_excluded"] = len(matching) - len(available)
    base["eligible_captures"] = len(available)
    if not available:
        return {**base, "status": "no_capture_available_by_decision"}
    identities_at_cutoff = {c["env"]["request_identity_sha256"] for c in available}
    if len(identities_at_cutoff) != 1:
        return {**base, "status": "ambiguous_overlapping_available_request_windows"}
    available.sort(key=lambda c: (c["captured"], c["env"]["snapshot_id"]), reverse=True)
    latest = available[0]
    base["older_available_captures"] = len(available) - 1
    if len(available) > 1 and available[1]["captured"] == latest["captured"]:
        return {**base, "status": "ambiguous_latest_capture_timestamp"}
    env, bars = latest["env"], latest["bars"]
    base.update({"snapshot_id": env["snapshot_id"], "response_sha256": env["response_sha256"],
                 "captured_at_utc": latest["captured"].isoformat(), "source_symbol": latest["request"]["symbol"],
                 "exchange_timezone": zone.key, "identity_reference": identity["identity_reference"]})
    if target not in bars.index:
        return {**base, "status": "latest_capture_missing_event_bar"}
    bar = bars.loc[target]
    if _time(bar["source_timestamp_utc"]) > instant:
        raise ValueError("event source timestamp after decision cutoff")
    base.update({"status": "available_provider_claim", "source_timestamp_utc": bar["source_timestamp_utc"],
                 "close": float(bar["close"]), "volume": float(bar["volume"])})
    if len(available) > 1:
        previous = available[1]
        # Compare only an unambiguous immediate predecessor vintage, not a stale substitute.
        if (len(available) == 2 or available[2]["captured"] != previous["captured"]) and target in previous["bars"].index:
            old = float(previous["bars"].loc[target, "close"])
            base["prior_available_close"] = old
            base["revision_delta"] = float(bar["close"]) - old
    i = calendar.get_loc(event)
    if i == 0:
        base["return_status"] = "no_prior_calendar_session"
    else:
        prior_day = calendar[i - 1]
        prior_label = prior_day.date().isoformat()
        if _spell(universe, row.ticker, prior_day) != spell:
            base["return_status"] = "membership_spell_boundary"
        elif prior_day < identity["start"]:
            base["return_status"] = "instrument_identity_boundary"
        elif not (latest["lo"] <= prior_day <= latest["hi"]):
            base["return_status"] = "capture_request_boundary"
        elif prior_label not in bars.index:
            base["return_status"] = "missing_prior_expected_session"
        elif target in latest["events"]:
            base["return_status"] = "unverified_provider_declared_event"
        else:
            base["return_status"] = "same_capture_provider_claim_only"
            base["provider_claim_return"] = float(bar["close"]) / float(bars.loc[prior_label, "close"]) - 1.
    return base


def replay_asof(input_root: Path, *, scope: str) -> dict:
    root = Path(input_root).resolve()
    inventory = _inventory(root)
    calendar = pd.DatetimeIndex(pd.read_csv(root / "calendar.csv")["date"].map(_date))
    if calendar.empty or not calendar.is_unique or not calendar.is_monotonic_increasing:
        raise ValueError("invalid explicit expected session calendar")
    universe = PointInTimeUniverse.from_intervals(pd.read_csv(root / "membership.csv"))
    identities = _load_identity(root / "instrument_map.csv")
    decisions = _schedule(root / "decisions.csv", calendar)
    captures = _captures(root, scope, calendar, identities)
    rows = pd.DataFrame([_decision(r, captures, universe, identities, calendar) for r in decisions.itertuples(index=False)])
    if _inventory(root) != inventory:
        raise ValueError("source or decision schedule changed during replay")
    revisions = rows["revision_delta"].dropna().astype(float)
    observed = rows["status"].eq("available_provider_claim")
    meta = {"schema_version": 1, "source_scope": scope, "input_sha256": inventory,
            "decision_count": len(rows), "available_claims": int(observed.sum()), "missing_or_blocked_claims": int((~observed).sum()),
            "status_counts": {str(k): int(v) for k, v in rows["status"].value_counts().sort_index().items()},
            "return_status_counts": {str(k): int(v) for k, v in rows["return_status"].value_counts().sort_index().items()},
            "future_capture_exclusions_per_decision": int(rows["future_captures_excluded"].sum()),
            "older_available_capture_choices": int(rows["older_available_captures"].sum()),
            "distinct_selected_snapshots": int(rows["snapshot_id"].nunique()),
            "prior_vintage_comparisons": len(revisions), "nonzero_revision_comparisons": int(revisions.ne(0).sum()),
            "max_absolute_close_revision": float(revisions.abs().max()) if len(revisions) else None,
            "provider_claim_return_count": int(rows["provider_claim_return"].notna().sum()),
            "real_market_evidence_admitted": False, "historical_publication_vintage_verified": False,
            "interpretation": "Local capture availability at explicit decision clock; provider event timestamps are not publication timestamps. No realized returns or authentic historical-vintage claim."}
    return {"decisions": rows, "metadata": meta}


def write_replay(root: Path, output: Path, *, scope: str) -> dict:
    root, out = Path(root).resolve(), Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):
        raise ValueError("output must be new and separate from source root")
    result = replay_asof(root, scope=scope)
    out.mkdir(parents=True, exist_ok=False)
    result["decisions"].to_parquet(out / "decisions.parquet", index=False)
    meta = result["metadata"]
    meta["decision_rows_sha256"] = sha256_file(out / "decisions.parquet")
    meta["metadata_sha256"] = lineage_digest(meta)
    (out / "metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    manifest = {"datasets": {}}
    for name, filename in FILES.items():
        register_dataset(manifest, name, source="Local attested decision-clock replay", licence="Local fixture or caller-asserted scope only",
                         path=filename, synthetic=scope == "synthetic_fixture", coverage={"decisions": meta["decision_count"]},
                         rows=meta["decision_count"] if filename.endswith("parquet") else None, base_dir=out,
                         notes="No real market evidence or historical-vintage authentication.")
    save_manifest(manifest, out / "manifest.yaml")
    return meta


def audit_replay(root: Path, output: Path) -> dict:
    out = Path(output)
    manifest = load_manifest(out / "manifest.yaml")
    if issues := verify_manifest(manifest, out, names=FILES):
        raise ValueError(f"decision replay manifest gate: {issues}")
    meta = json.loads((out / "metadata.json").read_text(encoding="utf-8"))
    digest = meta.pop("metadata_sha256")
    if lineage_digest(meta) != digest:
        raise ValueError("decision replay metadata digest mismatch")
    for name, filename in FILES.items():
        entry = manifest["datasets"][name]
        if entry["path"] != filename or entry["synthetic"] != (meta["source_scope"] == "synthetic_fixture"):
            raise ValueError("decision replay manifest scope or path mismatch")
    output_hash = meta.pop("decision_rows_sha256")
    replay = replay_asof(root, scope=meta["source_scope"])
    if meta != replay["metadata"] or manifest["datasets"]["asof_equity_decisions"]["rows"] != len(replay["decisions"]):
        raise ValueError("decision replay metadata or row count differs")
    if output_hash != sha256_file(out / "decisions.parquet") or not pd.read_parquet(out / "decisions.parquet").equals(replay["decisions"]):
        raise ValueError("decision replay rows differ from source reconstruction")
    return {"status": "local_asof_replay_verified", "metadata_sha256": digest, **meta}
