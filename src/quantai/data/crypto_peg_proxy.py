"""Monthly cutoff-only USD price-peg proxy sensitivity, not issuer classification."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import monthly_selection, read_asset
from quantai.data.manifest import sha256_file

PROXY_DAYS = 90
PEG_BAND = 0.05
PEG_SHARE = 0.90
NONPEG_SHARE = 0.10
POLICIES = {
    "include_unknown": frozenset({"peg_proxy", "nonpeg_proxy", "ambiguous", "unknown"}),
    "exclude_peg_proxy": frozenset({"nonpeg_proxy", "ambiguous", "unknown"}),
    "conservative_supported_nonpeg": frozenset({"nonpeg_proxy"}),
}
STATES = ("peg_proxy", "nonpeg_proxy", "ambiguous", "unknown")


def _calendar_date(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    if pd.isna(ts) or ts.tz is not None or ts != ts.normalize():
        raise ValueError("expected UTC-labelled daily calendar date")
    return ts


def _validate_daily(data: pd.DataFrame, *, prices: bool) -> pd.DataFrame:
    idx = data.index
    if not isinstance(idx, pd.DatetimeIndex) or idx.hasnans or idx.tz is not None or not idx.is_unique or not idx.equals(idx.normalize()):
        raise ValueError("daily input labels must be unique timezone-naive calendar days")
    if not data.columns.is_unique or not all(isinstance(t, str) and t and t == t.strip() for t in data.columns):
        raise ValueError("candidate labels must be unique nonempty strings")
    arr = data.to_numpy(dtype=float, na_value=np.nan)
    if np.isinf(arr).any() or ((arr <= 0) if prices else (arr < 0)).any():
        raise ValueError("invalid daily price or reported volume")
    return data.astype(float).sort_index()


def peg_proxy_evidence(prices: pd.DataFrame, cutoff) -> pd.DataFrame:
    """90 complete prior calendar days; USD $1 proximity is a proxy, never an issuer label."""
    prices = _validate_daily(prices, prices=True)
    return _peg_proxy_evidence(prices, _calendar_date(cutoff))


def _peg_proxy_evidence(prices: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    days = pd.date_range(cutoff - pd.Timedelta(days=PROXY_DAYS - 1), cutoff)
    window = prices.reindex(days)
    count = window.notna().sum()
    # Compare on the closed price interval (rather than floating subtraction at 0.95/1.05).
    near = (window.ge(1. - PEG_BAND) & window.le(1. + PEG_BAND)).sum()
    state = pd.Series("unknown", index=window.columns, dtype="object")
    share = (near / PROXY_DAYS).where(count == PROXY_DAYS)
    state.loc[share >= PEG_SHARE] = "peg_proxy"
    state.loc[share <= NONPEG_SHARE] = "nonpeg_proxy"
    state.loc[(share > NONPEG_SHARE) & (share < PEG_SHARE)] = "ambiguous"
    return pd.DataFrame({"ticker": window.columns, "cutoff": cutoff,
                         "window_start": days[0], "observations": count.to_numpy(),
                         "near_one_days": near.to_numpy(), "near_one_share": share.to_numpy(),
                         "state": state.to_numpy()})


def monthly_peg_sensitivity(prices: pd.DataFrame, volume: pd.DataFrame, *, start, end, top_n: int = 40) -> dict:
    """Same monthly ranking, separate fixed price-proxy policies, no performance claim."""
    prices = _validate_daily(prices, prices=True)
    volume = _validate_daily(volume, prices=False)
    if set(prices.columns) != set(volume.columns):
        raise ValueError("price and volume candidate identities must match")
    start, end = _calendar_date(start), _calendar_date(end)
    if start > end or type(top_n) is not int or top_n < 1:
        raise ValueError("invalid sensitivity settings")
    if prices.shape[1] == 0:
        raise ValueError("no candidates")
    # Rank all volume-eligible assets once; each policy selects a prefix of that same ranking.
    ranked = monthly_selection(volume, top_n=len(volume.columns), start=start, end=end)
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    ledger = []
    selections = {policy: [] for policy in POLICIES}
    for month in months:
        cutoff = month - pd.Timedelta(days=1)
        evidence = _peg_proxy_evidence(prices, cutoff)
        ledger.append(evidence)
        r = ranked[ranked["decision_date"] == cutoff].merge(
            evidence[["ticker", "state"]], on="ticker", how="left", validate="one_to_one"
        )
        for policy, allowed in POLICIES.items():
            chosen = r[r["state"].isin(allowed)].sort_values("rank").head(top_n).copy()
            chosen["rank"] = range(1, len(chosen) + 1)
            selections[policy].append(chosen)
    return {"evidence": pd.concat(ledger, ignore_index=True),
            "ranked": ranked, "selections": {p: pd.concat(s, ignore_index=True) for p, s in selections.items()},
            "months": months, "start": start, "end": end, "top_n": top_n}


def aggregate_sensitivity(study: dict, prices: pd.DataFrame, volume: pd.DataFrame) -> dict:
    """Report policy overlap, turnover in membership, and observed member-days."""
    prices = _validate_daily(prices, prices=True)
    volume = _validate_daily(volume, prices=False)
    dates = pd.date_range(study["start"], study["end"])
    cols = sorted(prices.columns)
    volume = volume.reindex(index=dates, columns=cols)
    bars = prices.reindex(index=dates, columns=cols).notna() & volume.notna()
    liquid = bars & volume.gt(0)
    decisions = [d - pd.Timedelta(days=1) for d in study["months"]]
    evidence = study["evidence"]
    states = {state: int(evidence["state"].eq(state).sum()) for state in STATES}
    metrics, daily_masks = {}, {}
    base_sets = {d: set(study["selections"]["include_unknown"].loc[
        study["selections"]["include_unknown"]["decision_date"] == d, "ticker"]) for d in decisions}
    eligible_counts = study["ranked"].merge(evidence[["ticker", "cutoff", "state"]],
                                           left_on=["ticker", "decision_date"], right_on=["ticker", "cutoff"],
                                           validate="one_to_one")
    for policy, chosen in study["selections"].items():
        planned = pd.DataFrame(False, index=dates, columns=cols)
        for r in chosen.itertuples(index=False):
            planned.loc[r.start:r.end, r.ticker] = True
        daily_masks[policy] = planned
        selected = {d: set(chosen.loc[chosen["decision_date"] == d, "ticker"]) for d in decisions}
        intersections, unions, adds, removes = [], [], 0, 0
        for i, d in enumerate(decisions):
            intersections.append(len(selected[d] & base_sets[d]))
            unions.append(len(selected[d] | base_sets[d]))
            if i:
                adds += len(selected[d] - selected[decisions[i - 1]])
                removes += len(selected[decisions[i - 1]] - selected[d])
        js = [i / u for i, u in zip(intersections, unions) if u]
        total = int(planned.to_numpy().sum())
        available = int((planned & bars).to_numpy().sum())
        positive = int((planned & liquid).to_numpy().sum())
        metrics[policy] = {
            "selected_asset_months": len(chosen), "ever_selected": int(chosen["ticker"].nunique()),
            "empty_months": sum(not v for v in selected.values()),
            "months_below_top_n": sum(len(v) < study["top_n"] for v in selected.values()),
            "mean_monthly_jaccard_vs_include_unknown": float(np.mean(js)) if js else None,
            "months_exact_match_vs_include_unknown": sum(selected[d] == base_sets[d] for d in decisions),
            "membership_additions_after_first_month": adds, "membership_removals_after_first_month": removes,
            "planned_member_days": total, "observed_member_days": available,
            "positive_liquidity_member_days": positive, "missing_member_days": total - available,
            "zero_reported_volume_days": available - positive,
            "observed_coverage": available / total if total else None,
            "selected_state_asset_months": {s: int(chosen["state"].eq(s).sum()) for s in STATES},
        }
    for policy, mask in daily_masks.items():
        base = daily_masks["include_unknown"]
        intersection = int((base & mask).to_numpy().sum())
        union = int((base | mask).to_numpy().sum())
        metrics[policy]["member_day_jaccard_vs_include_unknown"] = intersection / union if union else None
    return {
        "settings": {"start": study["start"].date().isoformat(), "end": study["end"].date().isoformat(),
                     "top_n": study["top_n"], "proxy_days": PROXY_DAYS, "band": PEG_BAND,
                     "peg_share": PEG_SHARE, "nonpeg_share": NONPEG_SHARE, "decision_months": len(decisions),
                     "policy_allowed_states": {k: sorted(v) for k, v in POLICIES.items()}},
        "candidate_state_asset_months": states,
        "volume_rank_eligible_state_asset_months": {s: int(eligible_counts["state"].eq(s).sum()) for s in STATES},
        "policies": metrics,
        "source_vintage": "retrospective local archive; historical publication delays, revisions and unavailable past source files not verified",
        "interpretation": "USD price behavior proxy only; not issuer taxonomy, true peg status, trading returns or causal financial performance",
    }


def load_local_candidates(csv_dir: Path, *, assets: set[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Read local archive with fixed base-file selection and a deterministic source inventory digest."""
    raw = {}
    inventory = {}
    for path in sorted(Path(csv_dir).glob("*.csv")):
        if assets is not None and path.stem not in assets:
            continue
        key = path.stem.lower()
        if key in inventory:
            raise ValueError("ambiguous source asset identifier")
        before = sha256_file(path)
        frame = read_asset(path)
        if sha256_file(path) != before:
            raise ValueError("source changed during read")
        inventory[key] = {"file": path.name, "sha256": before, "bytes": path.stat().st_size,
                          "admitted_observations": 0 if frame is None else len(frame)}
        if frame is not None:
            raw[path.stem] = frame
    canonical = {}
    for symbol in sorted(raw):
        base = symbol.split("_", 1)[0]
        if base not in canonical or symbol == base:
            canonical[base] = symbol
    if not canonical or len({base.upper() for base in canonical}) != len(canonical):
        raise ValueError("empty or colliding canonical source IDs")
    prices = pd.DataFrame({base.upper(): raw[s].set_index("date")["close"] for base, s in canonical.items()})
    volumes = pd.DataFrame({base.upper(): raw[s].set_index("date")["volume_usd"] for base, s in canonical.items()})
    digest = hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return prices, volumes, {"files_examined": len(inventory), "files_with_complete_bars": len(raw),
                             "canonical_candidates": len(canonical), "inventory_sha256": digest,
                             "scope": "caller subset" if assets is not None else "all local CSV files",
                             "identity_rule": "canonical base file then lexical chain fallback; static local inventory, issuer identity unverified",
                             "price_support": "complete source price and reported volume bars only; a missing volume row can yield unknown price proxy"}
