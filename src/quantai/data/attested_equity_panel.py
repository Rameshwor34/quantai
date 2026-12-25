"""Strict offline attested equity panel fixture pipeline. No market-data acquisition."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from quantai.data.audit import membership_check
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import load_manifest, register_dataset, save_manifest, sha256_file, verify_manifest
from quantai.data.pit import PointInTimeUniverse
from quantai.data.provider_attestation import read_attestation_bundle

FILES = {"attested_equity_panel": "panel.parquet", "attested_equity_lineage": "lineage.parquet",
         "attested_equity_missing": "missing.parquet", "attested_equity_metadata": "metadata.json"}
INPUTS = ("calendar.csv", "membership.csv", "instrument_map.csv")
SCOPES = {"synthetic_fixture", "authorized_local_response"}


def _date(value):
    d = pd.Timestamp(value)
    if pd.isna(d) or d.tz is not None or d != d.normalize():
        raise ValueError("expected nonmissing calendar date")
    return d


def _time(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("decision cutoff must carry timezone")
    return dt.astimezone(UTC)


def _input_files(root: Path) -> dict:
    """Fixed filenames and content-addressed snapshot directories; no loose parquet admission."""
    root = root.resolve()
    paths = [root / name for name in INPUTS]
    snapshots = root / "snapshots"
    if not snapshots.is_dir():
        raise ValueError("snapshot directory missing; legacy caches not admissible")
    for folder in sorted(snapshots.iterdir()):
        if not folder.is_dir() or not folder.resolve().is_relative_to(root):
            raise ValueError("snapshot inventory requires in-root attestation directories")
        paths.extend([folder / "response.json", folder / "attestation.json"])
    inventory = {}
    for path in paths:
        if not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError(f"missing or outside-root attestation input: {path.name}")
        inventory[path.relative_to(root).as_posix()] = sha256_file(path)
    return inventory


def _load_identity(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str)
    required = ["ticker", "provider", "symbol", "exchange", "exchange_timezone", "start", "end", "identity_reference"]
    if not set(required).issubset(frame.columns):
        raise ValueError("explicit dated instrument identity map required")
    f = frame[required].copy()
    for col in required:
        if f[col].isna().any() or not f[col].map(lambda x: bool(x.strip())).all():
            raise ValueError(f"missing identity mapping field {col}")
    for col in ("start", "end"):
        f[col] = f[col].map(_date)
    if (f["end"] < f["start"]).any():
        raise ValueError("invalid identity mapping interval")
    for _, group in f.groupby("ticker"):
        g = group.sort_values("start")
        if (g["start"].iloc[1:].to_numpy() <= g["end"].iloc[:-1].to_numpy()).any():
            raise ValueError("overlapping ticker identity spells")
    for _, group in f.groupby(["provider", "symbol", "exchange", "exchange_timezone"]):
        g = group.sort_values("start")
        if (g["start"].iloc[1:].to_numpy() <= g["end"].iloc[:-1].to_numpy()).any():
            raise ValueError("same provider instrument assigned concurrently to multiple identity spells")
    return f.sort_values(["ticker", "start"]).reset_index(drop=True)


def _known_event_dates(raw: bytes, request: dict) -> set[str]:
    """Provider-declared split/dividend dates only; absence remains unverified."""
    chart = json.loads(raw)["chart"]["result"][0]
    events = chart.get("events") or {}
    dates = set()
    for kind in ("splits", "dividends", "capitalGains"):
        for event in (events.get(kind) or {}).values():
            stamp = event["date"]
            if type(stamp) is not int:
                raise ValueError("invalid provider-declared corporate event timestamp")
            d = datetime.fromtimestamp(stamp, UTC).astimezone(ZoneInfo(request["exchange_timezone"])).date().isoformat()
            if request["start"] <= d <= request["end"]:
                dates.add(d)
    return dates


def choose_vintages(root: Path, *, cutoff: str, scope: str) -> tuple[list, dict]:
    """Choose latest captured-at-or-before cutoff for exact request identity; no future fallback."""
    if scope not in SCOPES:
        raise ValueError("explicit valid source scope required")
    asof = _time(cutoff)
    available = {}
    counts = {"snapshot_candidates": 0, "future_captures_excluded": 0, "older_vintages_excluded": 0}
    for path in sorted((root / "snapshots").iterdir()):
        env, rows = read_attestation_bundle(path)
        req = env["request"]
        if req["source_scope"] != scope:
            raise ValueError("mixed synthetic and potentially real capture scopes prohibited")
        counts["snapshot_candidates"] += 1
        captured = _time(req["captured_at"])
        if captured > asof:
            counts["future_captures_excluded"] += 1
            continue
        item = (env, rows, path, captured)
        key = env["request_identity_sha256"]
        prior = available.get(key)
        if prior:
            if captured == prior[3] and env["snapshot_id"] != prior[0]["snapshot_id"]:
                raise ValueError("ambiguous distinct captures at identical cutoff timestamp")
            counts["older_vintages_excluded"] += 1
            if captured < prior[3]:
                continue
        available[key] = item
    return [available[k] for k in sorted(available)], counts


def construct_panel(input_root: Path, *, start: str, end: str, cutoff: str, scope: str) -> dict:
    """Build a local provider-claim panel restricted to explicit source, identity and member spells."""
    root = Path(input_root).resolve()
    inventory = _input_files(root)
    start, end = _date(start), _date(end)
    asof = _time(cutoff)
    if start > end:
        raise ValueError("study window inverted")
    cal = pd.read_csv(root / "calendar.csv")
    calendar = pd.DatetimeIndex(cal["date"].map(_date))
    if calendar.empty or not calendar.is_unique or not calendar.is_monotonic_increasing or not ((calendar >= start) & (calendar <= end)).all():
        raise ValueError("explicit calendar must be unique increasing and within study bounds")
    membership = pd.read_csv(root / "membership.csv")
    valid = membership_check(membership)
    if not valid["passed"]:
        raise ValueError(f"invalid membership intervals: {valid['issues']}")
    universe = PointInTimeUniverse.from_intervals(membership)
    identities = _load_identity(root / "instrument_map.csv")
    chosen, vintage_counts = choose_vintages(root, cutoff=cutoff, scope=scope)
    scheduled = {}
    for ticker, spells in sorted(universe.intervals.items()):
        for i, (s, e) in enumerate(spells):
            for d in calendar[(calendar >= s) & ((calendar <= e) if e is not None else True)]:
                scheduled[(ticker, d)] = i
    if not scheduled:
        raise ValueError("no planned member sessions")
    candidate_windows = {}
    rows = []
    skipped_nonmember = 0
    for env, observed, path, _ in chosen:
        req = env["request"]
        lo, hi = _date(req["start"]), _date(req["end"])
        if lo < start or hi > end:
            raise ValueError("snapshot request exceeds study bounds")
        expected = list(calendar[(calendar >= lo) & (calendar <= hi)].strftime("%Y-%m-%d"))
        if not expected or req["expected_sessions"] != expected:
            raise ValueError("snapshot expected-session list must match declared study calendar slice")
        mapping = identities[(identities["provider"] == req["provider"]) & (identities["symbol"] == req["symbol"])
                             & (identities["exchange"] == req["exchange"]) & (identities["exchange_timezone"] == req["exchange_timezone"])
                             & (identities["start"] <= lo) & (identities["end"] >= hi)]
        if len(mapping) != 1:
            raise ValueError("snapshot window has no unique explicit identity mapping")
        identity = mapping.iloc[0]
        ticker = identity["ticker"]
        for prev_lo, prev_hi in candidate_windows.setdefault(ticker, []):
            if lo <= prev_hi and hi >= prev_lo:
                raise ValueError("overlapping distinct selected snapshot windows for ticker")
        candidate_windows[ticker].append((lo, hi))
        events = _known_event_dates((path / "response.json").read_bytes(), req)
        for row in observed.to_dict("records"):
            date = _date(row["date"])
            if (ticker, date) not in scheduled:
                skipped_nonmember += 1
                continue
            rows.append({**row, "ticker": ticker, "date": date, "membership_spell": scheduled[ticker, date],
                         "identity_reference": identity["identity_reference"],
                         "identity_spell": f"{identity['start'].date()}:{identity['end'].date()}:{identity['symbol']}",
                         "captured_at": req["captured_at"],
                         "provider_declared_event": row["date"] in events,
                         "corporate_action_independently_verified": False})
    if not rows:
        raise ValueError("no admitted observations under declared scope and cutoff")
    lineage = pd.DataFrame(rows).sort_values(["ticker", "date"]).reset_index(drop=True)
    if lineage.duplicated(["ticker", "date"]).any():
        raise ValueError("duplicate admitted ticker/session")
    position = {d: i for i, d in enumerate(calendar)}
    lineage["provider_claim_return"] = np.nan
    lineage["return_status"] = "first_observation_or_missing_prior"
    for _, group in lineage.groupby("ticker", sort=True):
        prev = None
        for r in group.itertuples():
            reason = "first_observation_or_missing_prior"
            if prev is not None:
                if r.membership_spell != prev.membership_spell:
                    reason = "membership_spell_boundary"
                elif r.identity_spell != prev.identity_spell:
                    reason = "instrument_identity_boundary"
                elif r.snapshot_id != prev.snapshot_id:
                    reason = "capture_snapshot_boundary"
                elif position[r.date] != position[prev.date] + 1:
                    reason = "missing_expected_session"
                elif r.provider_declared_event:
                    reason = "unverified_provider_declared_corporate_event"
                else:
                    reason = "provider_claim_only_no_event_declared"
                    lineage.at[r.Index, "provider_claim_return"] = r.close / prev.close - 1.
            lineage.at[r.Index, "return_status"] = reason
            prev = r
    # Do not fill missing prices or infer delisting from missing source bars.
    present = set(zip(lineage["ticker"], lineage["date"]))
    missing = pd.DataFrame([{"ticker": t, "date": d, "membership_spell": i, "reason": "no_cutoff_available_attested_bar"}
                            for (t, d), i in sorted(scheduled.items()) if (t, d) not in present],
                           columns=["ticker", "date", "membership_spell", "reason"])
    lineage = lineage.sort_values(["date", "ticker"]).reset_index(drop=True)
    panel = lineage[["date", "ticker", "close", "volume"]].copy()
    if _input_files(root) != inventory:
        raise ValueError("attested source inventory changed during build")
    metadata = {"schema_version": 1, "source_scope": scope, "start": start.date().isoformat(), "end": end.date().isoformat(),
                "decision_cutoff": asof.isoformat(), "input_sha256": inventory,
                "selected_snapshot_ids": [x[0]["snapshot_id"] for x in chosen], "vintage_counts": vintage_counts,
                "expected_member_sessions": len(scheduled), "observed_member_sessions": len(panel),
                "missing_member_sessions": len(missing), "outside_membership_bars_excluded": skipped_nonmember,
                "calendar_sessions": len(calendar), "provider_claim_return_intervals": int(lineage["provider_claim_return"].notna().sum()),
                "independent_adjustment_verified": False, "historical_publication_vintage_verified": False,
                "real_market_evidence_admitted": False,
                "interpretation": "Fixed capture cutoff only; not historical as-issued validation. Returns are provider claims; missing, seams and declared corporate events omitted; absence of an event declaration not proof."}
    return {"panel": panel, "lineage": lineage, "missing": missing, "metadata": metadata}


def write_panel(input_root: Path, output: Path, **settings) -> dict:
    """Fresh output directory with independent manifest and deterministic content metadata."""
    root, out = Path(input_root).resolve(), Path(output).resolve()
    if out.exists() or out.is_relative_to(root) or root.is_relative_to(out):
        raise ValueError("output must be new and separate from source root")
    built = construct_panel(root, **settings)
    out.mkdir(parents=True, exist_ok=False)
    for key in ("panel", "lineage", "missing"):
        built[key].to_parquet(out / f"{key}.parquet", index=False)
    meta = built["metadata"]
    meta["output_sha256"] = {f"{k}.parquet": sha256_file(out / f"{k}.parquet") for k in ("panel", "lineage", "missing")}
    meta["metadata_sha256"] = lineage_digest(meta)
    (out / "metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    manifest = {"datasets": {}}
    for name, filename in FILES.items():
        key = filename.split(".")[0]
        register_dataset(manifest, name, source="Local attested provider response fixture workflow",
                         licence="Synthetic fixture local" if meta["source_scope"] == "synthetic_fixture" else "Authorization reference asserted by caller; local integrity only",
                         path=filename, rows=len(built[key]) if key != "metadata" else None,
                         coverage={"start": meta["start"], "end": meta["end"], "expected_member_sessions": meta["expected_member_sessions"]},
                         synthetic=meta["source_scope"] == "synthetic_fixture", base_dir=out,
                         notes="Not independently authenticated or historical-vintage verified; no market evidence admission")
    save_manifest(manifest, out / "manifest.yaml")
    return meta


def audit_panel(input_root: Path, output: Path) -> dict:
    """Independent full replay of local source evidence and row content, not just stored hashes."""
    out = Path(output)
    manifest = load_manifest(out / "manifest.yaml")
    if issues := verify_manifest(manifest, out, names=FILES):
        raise ValueError(f"attested output manifest failed: {issues}")
    for name, filename in FILES.items():
        if manifest["datasets"][name]["path"] != filename:
            raise ValueError("noncanonical attested output path")
    meta = json.loads((out / "metadata.json").read_text(encoding="utf-8"))
    expected_digest = meta.pop("metadata_sha256")
    if any(manifest["datasets"][name].get("synthetic") != (meta["source_scope"] == "synthetic_fixture") for name in FILES):
        raise ValueError("manifest synthetic flag disagrees with admitted source scope")
    if lineage_digest(meta) != expected_digest:
        raise ValueError("attested metadata digest mismatch")
    settings = {"start": meta["start"], "end": meta["end"], "cutoff": meta["decision_cutoff"], "scope": meta["source_scope"]}
    rebuilt = construct_panel(input_root, **settings)
    stored_hashes = meta.pop("output_sha256")
    if meta != rebuilt["metadata"]:
        raise ValueError("attested metadata differs from source replay")
    for name in ("panel", "lineage", "missing"):
        file = f"{name}.parquet"
        declared_rows = manifest["datasets"][f"attested_equity_{name}"]["rows"]
        if declared_rows != len(rebuilt[name]) or sha256_file(out / file) != stored_hashes[file] or not pd.read_parquet(out / file).equals(rebuilt[name]):
            raise ValueError(f"attested {name} differs from source replay")
    return {"status": "local_integrity_replay_passed", "metadata_sha256": expected_digest,
            "source_scope": meta["source_scope"], "expected_member_sessions": meta["expected_member_sessions"],
            "observed_member_sessions": meta["observed_member_sessions"], "missing_member_sessions": meta["missing_member_sessions"],
            "provider_claim_return_intervals": meta["provider_claim_return_intervals"],
            "real_market_evidence_admitted": False}
