"""Reported-volume concentration and fixed rank sensitivity, not a market-quality assessment."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.crypto_peg_proxy import _calendar_date, _validate_daily
from quantai.data.crypto_source_identity_sensitivity import load_sources, source_groups
from quantai.data.equity_provenance import lineage_digest

POLICIES = ("mean", "median", "trimmed_mean")


def _rank(scores: pd.Series, n: int) -> list[str]:
    return sorted((s for s in scores.index if scores[s] > 0), key=lambda s: (-scores[s], s))[:n]


def cutoff_rank(volume: pd.DataFrame, cutoff, top_n: int = 40) -> dict:
    if type(top_n) is not int or top_n < 1:
        raise ValueError("positive integer top_n required")
    volume = _validate_daily(volume, prices=False)
    cutoff = _calendar_date(cutoff)
    dates = pd.date_range(cutoff-pd.Timedelta(days=29), cutoff)
    window = volume.reindex(dates)
    complete = window.notna().all()
    history = volume.loc[:cutoff].notna().sum().ge(60)
    support = complete & history
    w = window.loc[:, support]
    joined = w.sum()
    positive = joined.gt(0)
    w = w.loc[:, positive]
    sorted_values = np.sort(w.to_numpy(), axis=0)
    scores = {"mean": w.mean(), "median": w.median(),
              "trimmed_mean": pd.Series(sorted_values[3:-3].mean(axis=0), index=w.columns)}
    picks = {policy: _rank(score, top_n) for policy, score in scores.items()}
    all_rank = [_rank(w.drop(index=date).mean(), len(w.columns)) for date in dates]
    present = [set(row[:top_n]) for row in all_rank]
    baseline = set(picks["mean"])
    # Full ranks (rank 0 means zero-score/unranked under omission).

    ranks = {symbol: [r.index(symbol)+1 if symbol in r else 0 for r in all_rank] for symbol in w}
    return {"picks": picks, "eligible_candidates": len(w.columns), "complete_window_candidates": int(complete.sum()),
            "supported_candidates": int(support.sum()), "zero_total_supported": int((~positive).sum()),
            "zero_volume_observations": int(w.eq(0).to_numpy().sum()),
            "max_day_shares": (w.max()/w.sum()).to_dict(),
            "rank_ranges": {s: {"best": min((r for r in values if r), default=None),
                                "worst": max(values) or None, "unranked_omissions": values.count(0)} for s, values in ranks.items()},
            "common_day_omission": {"guaranteed": sorted(set.intersection(*present)),
                                    "possible": sorted(set.union(*present)),
                                    "changed_days": sum(row != baseline for row in present),
                                    "min_overlap_with_mean": min(len(row & baseline) for row in present),
                                    "omissions": len(present)}}


def rank_robustness(prices: pd.DataFrame, volume: pd.DataFrame, *, start, end, top_n=40) -> dict:
    prices = _validate_daily(prices, prices=True)
    volume = _validate_daily(volume, prices=False)
    if set(prices.columns) != set(volume.columns):
        raise ValueError("price and volume identities differ")
    start, end = _calendar_date(start), _calendar_date(end)
    if start > end or type(top_n) is not int or top_n < 1:
        raise ValueError("invalid study settings")
    paired = volume.where(prices.reindex(index=volume.index, columns=volume.columns).notna())
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    totals = {p: {"selected_asset_months": 0, "empty_months": 0, "shared_with_mean": 0, "union_with_mean": 0,
                  "planned_member_days": 0, "observed_member_days": 0, "positive_volume_member_days": 0,
                  "entries": 0, "exits": 0} for p in POLICIES}
    previous = {p: set() for p in POLICIES}
    unique = {p: set() for p in POLICIES}
    support = {key: 0 for key in ("eligible_candidates", "complete_window_candidates", "supported_candidates",
                                      "zero_total_supported", "zero_volume_observations")}
    concentration, rows = [], []
    for i, month in enumerate(months):
        cutoff = month-pd.Timedelta(days=1)
        r = cutoff_rank(paired, cutoff, top_n)
        for k in support:
            support[k] += r[k]
        concentration.extend(r["max_day_shares"].values())
        picks = r["picks"]
        baseline = set(picks["mean"])
        days = pd.date_range(max(month, start), min(end, month+pd.offsets.MonthEnd(0)))
        for policy in POLICIES:
            selected = set(picks[policy])
            unique[policy].update(selected)
            t = totals[policy]
            t["selected_asset_months"] += len(selected)
            t["empty_months"] += int(not selected)
            t["shared_with_mean"] += len(selected & baseline)
            t["union_with_mean"] += len(selected | baseline)
            t["planned_member_days"] += len(selected)*len(days)
            observed = paired.reindex(index=days, columns=sorted(selected))
            t["observed_member_days"] += int(observed.notna().to_numpy().sum())
            t["positive_volume_member_days"] += int(observed.gt(0).to_numpy().sum())
            if i:
                t["entries"] += len(selected-previous[policy])
                t["exits"] += len(previous[policy]-selected)
            previous[policy] = selected
        o = r["common_day_omission"]
        rows.append({"cutoff": str(cutoff.date()), "mean_size": len(baseline),
                     "guaranteed_size": len(o["guaranteed"]), "possible_size": len(o["possible"]),
                     "changed_days": o["changed_days"], "min_overlap_with_mean": o["min_overlap_with_mean"],
                     "max_rank_span": max((q["worst"]-q["best"] for q in r["rank_ranges"].values() if q["best"] is not None), default=0),
                     "candidate_unranked_under_any_omission": sum(q["unranked_omissions"]>0 for q in r["rank_ranges"].values())})
    for p in POLICIES:
        totals[p]["unique_assets"] = len(unique[p])
        union = totals[p]["union_with_mean"]
        totals[p]["pooled_jaccard_with_mean"] = totals[p]["shared_with_mean"]/union if union else None
    return {"months": len(months), "candidate_month_support": support,
            "max_day_share_quantiles": {str(q): float(np.quantile(concentration, q)) if concentration else None for q in (.5,.9,.95,.99,1.)},
            "candidate_months_max_day_share_above_half": sum(c>.5 for c in concentration),
            "policy_results": totals, "common_day_omission_summary": {
                "omission_trials": len(months)*30, "trials_changing_mean_selection": sum(r["changed_days"] for r in rows),
                "months_with_any_change": sum(r["changed_days"]>0 for r in rows),
                "guaranteed_asset_months": sum(r["guaranteed_size"] for r in rows),
                "possible_asset_months": sum(r["possible_size"] for r in rows),
                "max_rank_span": max((r["max_rank_span"] for r in rows), default=0)},
            "monthly_omission_diagnostics": rows,
            "scope": "fixed reported-volume rank perturbations; complete-window eligibility held fixed on omission; no market quality or historical publication proof",
            "registered_defaults_changed": False}


def audit_volume_rank(directory: Path, *, start, end, top_n=40) -> dict:
    p, v, inventory = load_sources(directory)
    canonical = {base: sources[0] for base, sources in source_groups(p.columns).items()}
    rename = {source: base for base, source in canonical.items()}
    p, v = p[list(rename)].rename(columns=rename), v[list(rename)].rename(columns=rename)
    result = {"inventory": inventory, "start": str(_calendar_date(start).date()), "end": str(_calendar_date(end).date()),
              "top_n": top_n, **rank_robustness(p, v, start=start, end=end, top_n=top_n)}
    result["aggregate_sha256"] = lineage_digest(result)
    return result
