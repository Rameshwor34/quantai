"""Membership-source vintage disagreement on a fixed observed-session calendar.

Two archives of the same source are scenarios, not independent membership ground truth.
Calendar carry-forward stops at each file's last effective snapshot; no publication-time claim.
"""

from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equity_provenance import lineage_digest, verify_source_fingerprints
from quantai.data.equity_reconstruction_audit import FILES
from quantai.data.manifest import load_manifest, sha256_file, verify_manifest
from quantai.data.sp500 import read_history

SCENARIOS = ("current", "archived", "intersection", "union", "current_only", "archived_only")


def asof_membership_sets(history: pd.DataFrame, calendar) -> list[frozenset]:
    """Use only dated effective snapshots up to each session, never extrapolate beyond last date."""
    if history.empty or not {"date", "members"}.issubset(history.columns):
        raise ValueError("nonempty validated membership history required")
    dates = pd.DatetimeIndex(history["date"])
    if dates.hasnans or dates.tz is not None or not dates.is_unique or not dates.is_monotonic_increasing or not dates.equals(dates.normalize()):
        raise ValueError("invalid history snapshot dates")
    if not all(isinstance(m, (set, frozenset)) and m and all(isinstance(t, str) and t for t in m) for m in history["members"]):
        raise ValueError("invalid membership snapshot labels")
    cal = pd.DatetimeIndex(calendar)
    if cal.empty or cal.hasnans or cal.tz is not None or not cal.is_unique or not cal.is_monotonic_increasing or not cal.equals(cal.normalize()):
        raise ValueError("invalid explicit observed-session calendar")
    if cal[0] < dates[0] or cal[-1] > dates[-1]:
        raise ValueError("calendar exceeds effective membership snapshot coverage")
    pos = dates.searchsorted(cal, side="right") - 1
    return [frozenset(history["members"].iloc[i]) for i in pos]


def agreement_summary(current: list, archive: list, calendar) -> dict:
    cal = pd.DatetimeIndex(calendar)
    if len(current) != len(cal) or len(archive) != len(cal) or not len(cal):
        raise ValueError("membership scenario lists must match calendar")
    def summarize(indices):
        union = intersection = a_only = b_only = exact = max_diff = 0
        seen_a, seen_b = set(), set()
        dates = []
        for i in indices:
            a, b = current[i], archive[i]
            union += len(a | b)
            intersection += len(a & b)
            a_only += len(a - b)
            b_only += len(b - a)
            exact += a == b
            if a != b:
                dates.append(cal[i].date().isoformat())
            max_diff = max(max_diff, len(a ^ b))
            seen_a.update(a)
            seen_b.update(b)
        return {"sessions": len(indices), "exact_agreement_sessions": int(exact),
                "disagreement_sessions": len(indices) - int(exact),
                "current_member_slots": intersection + a_only, "archived_member_slots": intersection + b_only,
                "intersection_member_slots": intersection, "union_member_slots": union,
                "current_only_slots": a_only, "archived_only_slots": b_only,
                "pooled_membership_jaccard": intersection / union if union else None,
                "maximum_symmetric_difference_per_session": max_diff,
                "current_unique_tickers": len(seen_a), "archived_unique_tickers": len(seen_b),
                "union_unique_tickers": len(seen_a | seen_b),
                "first_disagreement_session": dates[0] if dates else None,
                "last_disagreement_session": dates[-1] if dates else None}
    return {"overall": summarize(range(len(cal))),
            "by_year": {str(y): summarize(np.flatnonzero(cal.year == y)) for y in sorted(set(cal.year))}}


def _events(sets: list, calendar) -> set[tuple[str, str, int]]:
    if len(sets) != len(calendar):
        raise ValueError("transition sets must align exactly with observed calendar")
    events = set()
    for i in range(1, len(sets)):
        events.update((t, "entry", i) for t in sets[i] - sets[i - 1])
        events.update((t, "exit", i) for t in sets[i - 1] - sets[i])
    return events


def transition_summary(current: list, archived: list, calendar) -> dict:
    """Exact observed-session event matches; pair unmatched offsets only when uniquely identified."""
    a, b = _events(current, calendar), _events(archived, calendar)
    exact = a & b
    unmatched_a, unmatched_b = a - exact, b - exact
    ga, gb = defaultdict(list), defaultdict(list)
    for t, direction, pos in sorted(unmatched_a):
        ga[t, direction].append(pos)
    for t, direction, pos in sorted(unmatched_b):
        gb[t, direction].append(pos)
    offsets, ambiguous = [], 0
    one_sided_a, one_sided_b = 0, 0
    for key in sorted(set(ga) | set(gb)):
        x, y = ga[key], gb[key]
        if len(x) == len(y) == 1:
            offsets.append(y[0] - x[0])
        elif x and y:
            ambiguous += 1
        elif x:
            one_sided_a += len(x)
        elif y:
            one_sided_b += len(y)
    return {"current_events": len(a), "archived_events": len(b), "exact_matched_events": len(exact),
            "current_unmatched_events": len(unmatched_a), "archived_unmatched_events": len(unmatched_b),
            "current_entry_events": sum(d == "entry" for _, d, _ in a),
            "current_exit_events": sum(d == "exit" for _, d, _ in a),
            "archived_entry_events": sum(d == "entry" for _, d, _ in b),
            "archived_exit_events": sum(d == "exit" for _, d, _ in b),
            "unambiguous_unmatched_timing_pairs": len(offsets),
            "archived_minus_current_observed_session_offsets": {
                "min": min(offsets) if offsets else None, "median": float(np.median(offsets)) if offsets else None,
                "max": max(offsets) if offsets else None,
                "archived_later": sum(x > 0 for x in offsets), "archived_earlier": sum(x < 0 for x in offsets)},
            "ambiguous_ticker_direction_groups_unpaired": ambiguous,
            "one_sided_current_events": one_sided_a, "one_sided_archived_events": one_sided_b,
            "interpretation": "Observed-session membership changes, not exact source announcement or publication timing; ambiguous repeated events remain unpaired."}


def _coverage_price_sets(calendar, panel: pd.DataFrame):
    cal = pd.DatetimeIndex(calendar)
    p = panel[["date", "ticker", "close", "volume"]].copy()
    p["date"] = pd.to_datetime(p["date"])
    if p.duplicated(["date", "ticker"]).any() or not p["date"].isin(cal).all():
        raise ValueError("duplicate or off-calendar price row")
    if not p["ticker"].map(lambda t: isinstance(t, str) and bool(t.strip()) and t == t.strip()).all():
        raise ValueError("invalid ticker labels")
    close = pd.to_numeric(p["close"], errors="coerce")
    volume = pd.to_numeric(p["volume"], errors="coerce")
    if not np.isfinite(close).all() or (close <= 0).any() or not np.isfinite(volume).all() or (volume < 0).any():
        raise ValueError("invalid observed price or volume")
    p["volume"] = volume
    observed = {d: set(g["ticker"]) for d, g in p.groupby("date")}
    liquid = {d: set(g["ticker"]) for d, g in p[p["volume"] > 0].groupby("date")}
    return observed, liquid


def conditional_price_coverage(current: list, archived: list, calendar, panel: pd.DataFrame) -> dict:
    """Same fixed price panel across universe scenarios; absent assets stay in denominators."""
    cal = pd.DatetimeIndex(calendar)
    if len(current) != len(cal) or len(archived) != len(cal):
        raise ValueError("membership scenario lists must match calendar")
    observed, liquid = _coverage_price_sets(cal, panel)
    buckets = defaultdict(lambda: {k: [0, 0, 0] for k in SCENARIOS})
    for d, a, b in zip(cal, current, archived, strict=True):
        scenarios = {"current": a, "archived": b, "intersection": a & b, "union": a | b,
                     "current_only": a - b, "archived_only": b - a}
        for k, members in scenarios.items():
            increments = [len(members), len(members & observed.get(d, set())), len(members & liquid.get(d, set()))]
            for group in ("overall", str(d.year)):
                buckets[group][k] = [x + y for x, y in zip(buckets[group][k], increments, strict=True)]
    result = {}
    for group, bucket in buckets.items():
        result[group] = {scenario: {"expected_member_slots": n, "priced_member_slots": have,
                                   "positive_volume_member_slots": pos, "missing_price_slots": n - have,
                                   "zero_reported_volume_slots": have - pos,
                                   "price_coverage": have / n if n else None,
                                   "positive_volume_coverage": pos / n if n else None}
                         for scenario, (n, have, pos) in bucket.items()}
    return result


def audit_membership_vintages(bundle: Path, source_root: Path, archive_history: Path) -> dict:
    """Verify reconstruction bytes, then compare exact common vintage support on its calendar."""
    bundle, source_root, archive = Path(bundle), Path(source_root).resolve(), Path(archive_history).resolve()
    root = bundle / "raw/real"
    manifest = load_manifest(bundle / "manifest.yaml")
    if issues := verify_manifest(manifest, bundle, names=FILES):
        raise ValueError(f"reconstruction manifest gate: {issues}")
    for name, filename in FILES.items():
        registered = Path(manifest["datasets"][name]["path"])
        if not registered.is_absolute():
            registered = bundle / registered
        if registered.resolve() != (root / filename).resolve():
            raise ValueError("noncanonical reconstruction manifest path")
    meta = json.loads((root / "equities_provenance.json").read_text(encoding="utf-8"))
    digest = meta.pop("metadata_sha256")
    if lineage_digest(meta) != digest:
        raise ValueError("reconstruction metadata digest mismatch")
    for filename in list(FILES.values())[:-1]:
        if meta["output_sha256"].get(filename) != sha256_file(root / filename):
            raise ValueError(f"reconstruction output fingerprint mismatch: {filename}")
    if issues := verify_source_fingerprints(meta["inputs"], source_root):
        raise ValueError(f"reconstruction source snapshot gate: {issues}")
    source = meta["inputs"]["membership_history"]
    current = (source_root / source["path"]).resolve()
    if not archive.is_relative_to(source_root) or archive == current:
        raise ValueError("separate in-root archived membership file required")
    hashes = {"current": sha256_file(current), "archived": sha256_file(archive)}
    if hashes["current"] != source["sha256"]:
        raise ValueError("current membership source is not reconstruction-pinned")
    h1, h2 = read_history(current), read_history(archive)
    common_start = max(h1["date"].min(), h2["date"].min(), pd.Timestamp(meta["window"]["start"]))
    common_end = min(h1["date"].max(), h2["date"].max(), pd.Timestamp(meta["window"]["end"]))
    if common_start > common_end:
        raise ValueError("no common effective snapshot coverage")
    panel = pd.read_parquet(root / "equities_panel.parquet", columns=["date", "ticker", "close", "volume"],
                            filters=[("date", ">=", common_start.date().isoformat()), ("date", "<=", common_end.date().isoformat())])
    cal = pd.DatetimeIndex(pd.to_datetime(panel["date"]).unique()).sort_values()
    a, b = asof_membership_sets(h1, cal), asof_membership_sets(h2, cal)
    if hashes != {"current": sha256_file(current), "archived": sha256_file(archive)}:
        raise ValueError("membership source changed during comparison")
    report = {"status": "conditional_membership_vintage_sensitivity_only", "source_metadata_sha256": digest,
              "source_files_verified": len(meta["inputs"]),
              "vintages": {"current": {"path": source["path"], "sha256": hashes["current"], "snapshots": len(h1),
                                       "first_effective": str(h1["date"].min().date()), "last_effective": str(h1["date"].max().date()),
                                       "reconstruction_pinned": True},
                           "archived": {"path": archive.relative_to(source_root).as_posix(), "sha256": hashes["archived"], "snapshots": len(h2),
                                        "first_effective": str(h2["date"].min().date()), "last_effective": str(h2["date"].max().date()),
                                        "reconstruction_pinned": False}},
              "common_effective_window": {"start": common_start.date().isoformat(), "end": common_end.date().isoformat(),
                                          "first_observed_session": cal[0].date().isoformat(), "last_observed_session": cal[-1].date().isoformat(),
                                          "calendar_sessions": len(cal)},
              "agreement": agreement_summary(a, b, cal), "transitions": transition_summary(a, b, cal),
              "coverage": conditional_price_coverage(a, b, cal, panel),
              "independent_membership_truth_verified": False, "historical_publication_vintage_verified": False,
              "real_training_or_trading_run": False,
              "interpretation": "Both named files are retrospective source scenarios, not independent truth; intersection/union are conditional scenario sets, not certified bounds. Same existing panel was collected for current membership, so archive-only missing prices may reflect source-driven fetch scope. No source winner or prospective label."}
    report["aggregate_sha256"] = lineage_digest(report)
    return report


def daily_member_weight_coverage(history: pd.DataFrame, calendar, panel: pd.DataFrame, *,
                                 calendar_source: str, weight_basis: str | None = None,
                                 weights: pd.DataFrame | None = None) -> dict:
    """Private daily priced-count and benchmark-weight support, never renormalized.

    Caller supplies independent explicit session labels and the full candidate
    history, not a universe restricted to surviving priced securities. Daily
    weights are optional *exact-date* declared fractions of a whole benchmark
    or clearly labeled proxy. No inference from annual fund snapshots, prior
    weights, share count, actual execution or publication time.
    """
    if type(calendar_source) is not str or not calendar_source.strip():
        raise ValueError("explicit calendar source description required")
    cal = pd.DatetimeIndex(calendar)
    members = asof_membership_sets(history, cal)
    observed, liquid = _coverage_price_sets(cal, panel)
    if (weights is None) != (weight_basis is None):
        raise ValueError("weight data and declared benchmark/proxy basis must be supplied together")
    if weight_basis not in {None, "declared_daily_index_weight", "declared_daily_replication_proxy"}:
        raise ValueError("daily benchmark or separately labeled daily proxy weight basis required")
    weight_map = {}
    members_by_day = dict(zip(cal, members, strict=True))
    if weights is not None:
        if not {"date","ticker","weight"}.issubset(weights.columns):
            raise ValueError("weights require exact date, ticker and normalized fraction")
        w = weights[["date","ticker","weight"]].copy()
        w["date"] = pd.to_datetime(w["date"], errors="raise")
        if w.duplicated(["date","ticker"]).any() or not w["date"].isin(cal).all():
            raise ValueError("duplicate or off-calendar weight row")
        for row in w.itertuples(index=False):
            if row.ticker not in members_by_day[row.date]:
                raise ValueError("weight row is not a declared member on that date")
            try:
                mass = Decimal(str(row.weight))
            except InvalidOperation as exc:
                raise ValueError("weight must be a normalized finite fraction") from exc
            if not mass.is_finite() or not 0 <= mass <= 1 or mass.as_tuple().exponent < -18:
                raise ValueError("weight must be a normalized finite fraction with at most 18 decimal places")
            weight_map.setdefault(row.date, {})[row.ticker] = mass
    days = []
    for d, wanted in zip(cal, members, strict=True):
        priced = wanted & observed.get(d,set())
        positive = wanted & liquid.get(d,set())
        known = weight_map.get(d,{})
        total = sum(known.values(),Decimal(0))
        if total > 1:
            raise ValueError("supplied daily benchmark weight mass exceeds one")
        priced_mass = sum((known[t] for t in priced & known.keys()),Decimal(0))
        pos_mass = sum((known[t] for t in positive & known.keys()),Decimal(0))
        complete = len(known) == len(wanted) and total == 1
        if weights is None:
            status = "not_supplied"
        elif not known:
            status = "no_same_date_weights"
        elif len(known) != len(wanted):
            status = "incomplete_member_weights"
        elif not complete:
            status = "weight_mass_not_one"
        else:
            status = "declared_complete_daily_weights"
        days.append({"date":d.date().isoformat(),"expected_members":len(wanted),
                     "priced_members":len(priced),"positive_reported_volume_members":len(positive),
                     "missing_members": len(wanted)-len(priced),
                     "priced_member_fraction":len(priced)/len(wanted),
                     "positive_reported_volume_fraction":len(positive)/len(wanted),
                     "weights_status":status,"declared_weight_members":len(known),
                     "supplied_weight_mass":str(total) if weights is not None else None,
                     "priced_supplied_weight_mass":str(priced_mass) if weights is not None else None,
                     "benchmark_weight_coverage":float(priced_mass) if complete else None,
                     "positive_volume_weight_coverage":float(pos_mass) if complete else None,
                     "weight_coverage_is_proxy":weight_basis=="declared_daily_replication_proxy"})
    return {"schema":"quantai-daily-equity-coverage-v1","calendar_source":calendar_source,
            "declared_weight_basis":weight_basis,"days":days,
            "sessions_with_complete_price_count":sum(r["missing_members"]==0 for r in days),
            "sessions_with_complete_weight_contract":sum(r["benchmark_weight_coverage"] is not None for r in days),
            "scope":"Retrospective exact-label observation support only; no independently verified weights, market clocks, rights, liquidity or tradability."}
