"""Read-only equity price-basis and unresolved vendor-conflict sensitivity.

Provider declarations and matched-return similarity are different evidence. Neither establishes
historical adjusted-price or corporate-action authenticity of legacy cached values.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equities import RENAMES, SYMBOL_PERIODS, panel_coverage, spans_by_ticker
from quantai.data.equity_provenance import lineage_digest
from quantai.data.equity_reconstruction_audit import audit_reconstruction
from quantai.data.loaders import read_table
from quantai.data.manifest import sha256_file

BASIS_POLICIES = {
    "all_declared_and_unverified": frozenset({"provider_adjusted_close", "legacy_cache_basis_unverified", "archive_adjustment_claim_unverified"}),
    "strict_provider_declared_adjusted": frozenset({"provider_adjusted_close"}),
}
CONFLICT_POLICIES = ("neutralize", "retain_source", "omit_interval")


def _spell_ids(dates: pd.DatetimeIndex, spans) -> np.ndarray:
    spell = np.full(len(dates), -1, dtype=np.int32)
    for i, (start, end) in enumerate(spans):
        mask = (dates >= start) & ((dates <= end) if end is not None else True)
        if np.any(spell[mask] >= 0):
            raise ValueError("overlapping historical membership spells")
        spell[mask] = i
    return spell


def _calendar(dates) -> pd.DatetimeIndex:
    idx = pd.DatetimeIndex(dates)
    if idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.is_monotonic_increasing or not idx.equals(idx.normalize()):
        raise ValueError("invalid fixed observed-session calendar")
    return idx


def basis_coverage(lineage: pd.DataFrame, membership: pd.DataFrame, calendar) -> dict:
    """Coverage denominator includes every historical candidate for every fixed observed session."""
    calendar = _calendar(calendar)
    f = lineage.copy()
    f["date"] = pd.to_datetime(f["date"])
    if f.duplicated(["date", "ticker"]).any() or not f["date"].isin(calendar).all():
        raise ValueError("invalid or off-calendar provenance row")
    if f["price_basis"].isna().any() or not set(f["price_basis"]).issubset(BASIS_POLICIES["all_declared_and_unverified"]):
        raise ValueError("unknown price-basis label: explicit evidence category required")
    spans = spans_by_ticker(membership)
    out = {}
    for policy, allowed in BASIS_POLICIES.items():
        selected = f[f["price_basis"].isin(allowed)]
        close_dates = {t: pd.DatetimeIndex(group["date"]) for t, group in selected.groupby("ticker")}
        years = panel_coverage(close_dates, spans, calendar)
        slot_count = sum(y["member_slots"] for y in years)
        present = sum(y["priced_slots"] for y in years)
        out[policy] = {"eligible_rows": len(selected), "priced_assets": int(selected["ticker"].nunique()),
                       "sessions_with_any_eligible_bar": int(selected["date"].nunique()),
                       "candidate_assets": len(spans), "session_count": len(calendar),
                       "member_slots": slot_count, "priced_member_slots": present, "missing_member_slots": slot_count - present,
                       "member_coverage": present / slot_count if slot_count else None, "coverage_by_year": years}
    return {"price_basis_row_counts": {str(k): int(v) for k, v in f["price_basis"].value_counts().sort_index().items()},
            "policies": out, "independent_adjustment_authenticity_verified": False,
            "strict_basis_meaning": "provider explicitly declared adjusted close in parsed response; not independently verified"}


def _same_spell_returns(frame: pd.DataFrame, spans, calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Only adjacent fixed-calendar sessions, same membership spell and same source instrument."""
    f = frame.copy().sort_values("date")
    dates = pd.DatetimeIndex(f["date"])
    if not dates.is_unique or not dates.isin(calendar).all():
        raise ValueError("invalid ticker session positions")
    position = calendar.get_indexer(dates)
    spell = _spell_ids(dates, spans)
    eligible = np.zeros(len(f), dtype=bool)
    eligible[1:] = ((np.diff(position) == 1) & (spell[1:] == spell[:-1]) & (spell[1:] >= 0)
                    & (f["source_id"].to_numpy()[1:] == f["source_id"].to_numpy()[:-1]))
    eligible &= ~f["identity_seam"].to_numpy(dtype=bool)
    flags = f["vendor_conflict_assumed"].to_numpy(dtype=bool)
    canonical = f["close"].pct_change(fill_method=None).where(eligible)
    source = f["source_close"].pct_change(fill_method=None).where(eligible)
    return pd.DataFrame({"date": dates, "eligible_interval": eligible, "flagged_conflict": flags,
                         "neutralize": canonical.to_numpy(), "retain_source": canonical.where(~flags, source).to_numpy(),
                         "omit_interval": canonical.where(~flags).to_numpy()})


def conflict_sensitivity(lineage: pd.DataFrame, membership: pd.DataFrame, calendar) -> dict:
    calendar = _calendar(calendar)
    spans = spans_by_ticker(membership)
    fields = ["date", "ticker", "close", "source_close", "source_id", "identity_seam", "vendor_conflict_assumed"]
    f = lineage.loc[:, fields].copy()
    f["date"] = pd.to_datetime(f["date"])
    counts = {p: 0 for p in CONFLICT_POLICIES}
    affected = {p: [] for p in CONFLICT_POLICIES}
    flags = eligible_flags = valid_intervals = seams = 0
    for ticker, group in f.groupby("ticker", sort=True):
        seams += int(group["identity_seam"].sum())
        returns = _same_spell_returns(group, spans.get(ticker, []), calendar)
        valid = returns["eligible_interval"]
        active = returns["flagged_conflict"] & valid
        valid_intervals += int(valid.sum())
        flags += int(returns["flagged_conflict"].sum())
        eligible_flags += int(active.sum())
        for policy in CONFLICT_POLICIES:
            counts[policy] += int(returns[policy].notna().sum())
            affected[policy].extend(returns.loc[active, policy].dropna().tolist())
    return {"fixed_calendar_same_spell_source_intervals": valid_intervals,
            "flagged_conflict_endpoints": flags, "eligible_flagged_conflicts": eligible_flags,
            "excluded_flagged_conflicts": flags - eligible_flags, "identity_seams_never_bridged": seams,
            "policies": {p: {"return_intervals": counts[p], "omitted_intervals": valid_intervals - counts[p],
                            "affected_returns": len(affected[p]),
                            "affected_return_mean": float(np.mean(affected[p])) if affected[p] else None,
                            "affected_return_abs_max": float(np.max(np.abs(affected[p]))) if affected[p] else None}
                         for p in CONFLICT_POLICIES},
            "interpretation": "fixed observed-session return sensitivity; retain uses unrounded source closes, neither is realized verified corporate-action return"}


def matched_vendor_gap(a: pd.Series, b: pd.Series, calendar, spans, *, source_identity: pd.Series | None = None) -> dict:
    """No compression of gaps or cross-spell transitions; count all eligible return intervals."""
    calendar = _calendar(calendar)
    for series in (a, b):
        if not isinstance(series.index, pd.DatetimeIndex) or not series.index.is_unique or series.index.hasnans or series.index.tz is not None or not series.index.equals(series.index.normalize()):
            raise ValueError("invalid vendor observation labels")
        if np.isinf(series.to_numpy(dtype=float)).any() or (series <= 0).any():
            raise ValueError("invalid vendor price")
    spell = _spell_ids(calendar, spans)
    eligible = np.zeros(len(calendar), dtype=bool)
    eligible[1:] = (spell[1:] >= 0) & (spell[1:] == spell[:-1])
    membership_intervals = int(eligible.sum())
    if source_identity is not None:
        identity = source_identity.reindex(calendar)
        eligible &= (identity.notna() & identity.eq(identity.shift())).to_numpy()
    ra = a.reindex(calendar).pct_change(fill_method=None)
    rb = b.reindex(calendar).pct_change(fill_method=None)
    available_a = ra.notna().to_numpy() & eligible
    available_b = rb.notna().to_numpy() & eligible
    both = available_a & available_b
    gaps = (ra[both] - rb[both]).abs().to_numpy()
    return {"membership_intervals": membership_intervals,
            "excluded_source_identity_intervals": membership_intervals - int(eligible.sum()),
            "eligible_intervals": int(eligible.sum()), "primary_only": int((available_a & ~available_b).sum()),
            "secondary_only": int((available_b & ~available_a).sum()), "neither": int((eligible & ~available_a & ~available_b).sum()),
            "matched_intervals": int(both.sum()), "absolute_gaps": gaps}


def _cached_primary(ticker, source_root, inventory, calendar):
    segments = SYMBOL_PERIODS.get(ticker, [(None, None, RENAMES.get(ticker, ticker).replace(".", "-"))])
    series = []
    identity = pd.Series(None, index=calendar, dtype=object)
    for start, end, symbol in segments:
        lo, hi = pd.Timestamp(start) if start else calendar[0], pd.Timestamp(end) if end else calendar[-1]
        if symbol is None:
            continue
        identity.loc[lo:hi] = symbol
        item = inventory.get("yahoo:" + symbol)
        if item is None:
            continue
        f = read_table(source_root / item["path"])
        if len(f):
            f["date"] = pd.to_datetime(f["date"])
            f = f[f["date"].between(lo, hi)]
            series.append(f.set_index("date")["close"].astype(float))
    return (pd.concat(series).sort_index() if series else pd.Series(dtype=float, index=pd.DatetimeIndex([]))), identity


def _cached_secondary(ticker, source_root, inventory):
    item = inventory.get("kaggle:" + ticker.lower().replace(".", "-"))
    if item is None:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    f = pd.read_csv(source_root / item["path"], usecols=["Date", "Close"], parse_dates=["Date"])
    return f.set_index("Date")["Close"].astype(float)


def fixed_vendor_sample(membership: pd.DataFrame, calendar, source_root: Path, inventory: dict, *, size: int = 40) -> dict:
    """Deterministic sample from all historical candidates, not just those with known comparisons."""
    calendar = _calendar(calendar)
    spans = spans_by_ticker(membership)
    sampled = sorted(spans, key=lambda t: lineage_digest({"seed": 42, "ticker": t}))[:size]
    counts = {k: 0 for k in ("membership_intervals", "excluded_source_identity_intervals", "eligible_intervals", "primary_only", "secondary_only", "neither", "matched_intervals")}
    gaps, with_matches = [], 0
    for ticker in sampled:
        a, identity = _cached_primary(ticker, source_root, inventory, calendar)
        b = _cached_secondary(ticker, source_root, inventory)
        result = matched_vendor_gap(a, b, calendar, spans[ticker], source_identity=identity)
        for key in counts:
            counts[key] += result[key]
        if len(result["absolute_gaps"]):
            with_matches += 1
            gaps.extend(result["absolute_gaps"].tolist())
    quantiles = {str(q): float(np.quantile(gaps, q)) if gaps else None for q in (0.5, 0.9, 0.95, 0.99, 1.)}
    return {"sample_seed": 42, "sample_assets": sampled, "assets_with_matches": with_matches, **counts,
            "absolute_return_disagreement_quantiles": quantiles,
            "matched_gaps_over_5pp": int(np.sum(np.asarray(gaps) > .05)),
            "missingness_denominator": "all fixed observed-session within-spell, known source-identity intervals; absent archive data retained in denominator",
            "vendor_agreement_not_identity_or_adjustment_certification": True}


def audit_basis_sensitivity(bundle: Path, source_root: Path) -> dict:
    """Admit prior reconstruction bytes first, then report read-only policy diagnostics."""
    admission = audit_reconstruction(bundle, source_root)
    root = Path(bundle) / "raw/real"
    lineage = read_table(root / "equities_provenance.parquet")
    membership = read_table(root / "equities_candidate_membership.parquet")
    calendar = pd.DatetimeIndex(pd.to_datetime(lineage["date"]).unique()).sort_values()
    metadata = json.loads((root / "equities_provenance.json").read_text(encoding="utf-8"))
    report = {"status": "local_sensitivity_only", "admission_metadata_sha256": admission["metadata_sha256"],
              "input_hashes": {n: sha256_file(root / n) for n in (
                  "equities_provenance.parquet", "equities_candidate_membership.parquet", "equities_provenance.json")},
              "basis_coverage": basis_coverage(lineage, membership, calendar),
              "conflict_sensitivity": conflict_sensitivity(lineage, membership, calendar),
              "strict_declared_basis_conflict_sensitivity": conflict_sensitivity(
                  lineage[lineage["price_basis"].isin(BASIS_POLICIES["strict_provider_declared_adjusted"])], membership, calendar),
              "fixed_vendor_sample": fixed_vendor_sample(membership, calendar, Path(source_root), metadata["inputs"]),
              "historical_results_revalidated": False}
    report["aggregate_sha256"] = lineage_digest(report)
    return report
