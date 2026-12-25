"""Audit backward-adjustment footprints without treating reconstructed levels as as-issued prices."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.equity_provenance import lineage_digest
from quantai.data.equity_reconstruction_audit import audit_reconstruction
from quantai.data.loaders import read_table
from quantai.data.manifest import sha256_file

PRICE_THRESHOLDS = (5., 20., 100.)
LIQUIDITY_THRESHOLDS = (100_000., 1_000_000., 10_000_000.)
ATOL = 1e-9
FLAGS = ("identity_seam", "vendor_conflict_assumed", "member_on_date")


def validated_rows(frame: pd.DataFrame) -> pd.DataFrame:
    cols = ["date", "ticker", "close", "source_close", "volume", "source_id", *FLAGS]
    f = frame.loc[:, cols].copy()
    f["date"] = pd.to_datetime(f["date"])
    dates = pd.DatetimeIndex(f["date"])
    if dates.hasnans or dates.tz is not None or not dates.equals(dates.normalize()) or f.duplicated(["date", "ticker"]).any():
        raise ValueError("invalid date or duplicate lineage keys")
    for name in ("ticker", "source_id"):
        if not f[name].map(lambda x: isinstance(x, str) and bool(x.strip())).all():
            raise ValueError("missing lineage identity")
    for name in FLAGS:
        if not f[name].map(lambda x: isinstance(x, (bool, np.bool_))).all():
            raise ValueError("explicit boolean lineage flags required")
    for name in ("close", "source_close", "volume"):
        f[name] = pd.to_numeric(f[name], errors="raise").astype(float)
        if not np.isfinite(f[name]).all() or (f[name] < 0).any() or (name != "volume" and (f[name] == 0).any()):
            raise ValueError("invalid price or volume")
    if (f["identity_seam"] & f["vendor_conflict_assumed"]).any():
        raise ValueError("ambiguous adjustment event")
    return f.sort_values(["ticker", "date"]).reset_index(drop=True)


def reverse_factors(group: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Independent event-only log reconstruction anchored at the final native observation."""
    source = np.log(group["source_close"].to_numpy())
    seams = group["identity_seam"].to_numpy()
    conflicts = group["vendor_conflict_assumed"].to_numpy()
    event = seams | conflicts
    identity = group["source_id"].to_numpy()
    if event[0] or not np.array_equal(seams[1:], identity[1:] != identity[:-1]):
        raise ValueError("undocumented or invalid source transition")
    jumps = np.zeros(len(group))
    jumps[1:] = np.where(event[1:], np.diff(source), 0.)
    expected = np.cumsum(jumps[::-1])[::-1] - jumps
    return expected, jumps


def mechanical_cutoff_levels(group: pd.DataFrame, cutoff) -> pd.DataFrame:
    """Truncate the retrospective algorithm, not a historical provider snapshot."""
    f = validated_rows(group)
    if f["ticker"].nunique() != 1:
        raise ValueError("cutoff requires one asset")
    f = f[f["date"] <= pd.Timestamp(cutoff)].copy()
    if f.empty:
        return f.assign(cutoff_close=pd.Series(dtype=float))
    expected, _ = reverse_factors(f)
    f["cutoff_close"] = f["source_close"] * np.exp(expected)
    return f


def _counts(f: pd.DataFrame) -> dict:
    changed = f["changed"]
    return {"priced_rows": len(f), "changed_rows": int(changed.sum()),
            "changed_member_rows": int((changed & f["member_on_date"]).sum()),
            "changed_nonmember_rows": int((changed & ~f["member_on_date"]).sum()),
            "zero_volume_rows": int(f["volume"].eq(0).sum()),
            "changed_zero_volume_rows": int((changed & f["volume"].eq(0)).sum())}


def _crossings(native: np.ndarray, canonical: np.ndarray, thresholds, member: np.ndarray) -> dict:
    if not np.isfinite(native).all() or not np.isfinite(canonical).all():
        raise ValueError("nonfinite threshold inputs")
    result = {}
    for t in thresholds:
        before, after = native >= t, canonical >= t
        result[str(t)] = {"up": int((~before & after).sum()), "down": int((before & ~after).sum()),
                          "member_up": int((~before & after & member).sum()),
                          "member_down": int((before & ~after & member).sum())}
    return result


def footprint(frame: pd.DataFrame, *, expected_member_slots: int) -> dict:
    f = validated_rows(frame)
    if f.empty:
        raise ValueError("empty lineage")
    if expected_member_slots < int(f["member_on_date"].sum()):
        raise ValueError("invalid expected membership denominator")
    f["log_factor"] = np.log(f["close"]) - np.log(f["source_close"])
    f["changed"] = np.abs(f["log_factor"]) > ATOL
    events, spells = [], []
    max_residual = 0.
    for ticker, g in f.groupby("ticker", sort=True):
        expected, jumps = reverse_factors(g)
        observed = g["log_factor"].to_numpy()
        residual = float(np.max(np.abs(observed - expected)))
        max_residual = max(max_residual, residual)
        if residual > ATOL:
            raise ValueError(f"undocumented level rescaling: {ticker}")
        member = g["member_on_date"].to_numpy()
        for i in np.flatnonzero((g["identity_seam"] | g["vendor_conflict_assumed"]).to_numpy()):
            events.append({"ticker": ticker, "date": g["date"].iloc[i].date().isoformat(),
                           "kind": "identity_seam" if g["identity_seam"].iloc[i] else "vendor_conflict",
                           "source_before": g["source_id"].iloc[i-1], "source_at": g["source_id"].iloc[i],
                           "event_factor": float(np.exp(jumps[i])), "prior_rows_exposed": int(i),
                           "prior_member_rows_exposed": int(member[:i].sum()),
                           "boundary_row_changed_by_later_events": bool(g["changed"].iloc[i])})
        source_spell = g["source_id"].ne(g["source_id"].shift()).cumsum()
        for _, spell in g.groupby(source_spell):
            if spell["changed"].any():
                spells.append({"ticker": ticker, "source_id": spell["source_id"].iloc[0],
                               "start": spell["date"].iloc[0].date().isoformat(), "end": spell["date"].iloc[-1].date().isoformat(),
                               **_counts(spell)})
    native, canonical = f["source_close"].to_numpy(), f["close"].to_numpy()
    volume, member = f["volume"].to_numpy(), f["member_on_date"].to_numpy()
    factors = np.exp(f["log_factor"].to_numpy())
    return {"overall": _counts(f), "expected_member_slots": expected_member_slots,
            "priced_member_slots": int(member.sum()), "missing_member_slots": expected_member_slots-int(member.sum()),
            "changed_assets": int(f.loc[f["changed"], "ticker"].nunique()),
            "factor_min": float(factors.min()), "factor_max": float(factors.max()),
            "max_log_reconstruction_residual": max_residual, "events": events,
            "yearly": {str(year): _counts(g) for year, g in f.groupby(f["date"].dt.year)},
            "affected_source_spells": spells, "absolute_price_threshold_crossings": _crossings(native, canonical, PRICE_THRESHOLDS, member),
            "close_times_reported_volume_threshold_crossings": _crossings(native*volume, canonical*volume, LIQUIDITY_THRESHOLDS, member),
            "interpretation": "illustrative level and reported-volume product thresholds, neither executable prices nor verified dollar liquidity",
            "as_issued_prices_verified": False, "historical_returns_revalidated": False}


def audit_restatement_footprint(bundle: Path, source_root: Path) -> dict:
    admission = audit_reconstruction(bundle, source_root)
    root = Path(bundle) / "raw/real"
    names = ("equities_provenance.parquet", "equities_candidate_membership.parquet", "equities_provenance.json")
    result = {"status": "local_retrospective_mechanical_footprint", "window": admission["window"],
              "verified_source_files": admission["verified_source_files"], "metadata_sha256": admission["metadata_sha256"],
              "input_hashes": {name: sha256_file(root/name) for name in names},
              "footprint": footprint(read_table(root/names[0]), expected_member_slots=sum(x["member_slots"] for x in admission["coverage"]))}
    result["aggregate_sha256"] = lineage_digest(result)
    return result
