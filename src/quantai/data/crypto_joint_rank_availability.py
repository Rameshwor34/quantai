"""Fixed joint rank-window, completion-clock and volume-score sensitivity."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.crypto_completion_sensitivity import _candidate_table, _dates, load_local_completion_archive
from quantai.data.crypto_peg_proxy import _validate_daily
from quantai.data.equity_provenance import lineage_digest

LAGS = (0, 1, 2)
GATES = (False, True)
SCORES = ("mean", "median", "trimmed_mean")


def cell(lag: int, gate: bool, score: str) -> str:
    return f"lag_{lag}__gate_{int(gate)}__{score}"


def matrices(data: dict) -> tuple:
    if not data:
        raise ValueError("no source data")
    sources = {}
    for ticker, frame in sorted(data.items()):
        if not isinstance(ticker, str) or not ticker or ticker != ticker.strip():
            raise ValueError("invalid source identity")
        f = frame.copy()
        f["date"] = pd.to_datetime(f["date"])
        d = pd.DatetimeIndex(f["date"])
        if d.hasnans or d.tz is not None or not d.is_unique or not d.equals(d.normalize()):
            raise ValueError("invalid daily source labels")
        if not isinstance(f["eod_completion"].dtype, pd.DatetimeTZDtype) or str(f["eod_completion"].dt.tz) != "UTC":
            raise ValueError("completion must be timezone-aware UTC")
        valid = f["eod_state"].eq("valid_completion")
        if not valid.equals(f["eod_completion"].notna()):
            raise ValueError("completion state and timestamp disagree")
        if (valid & f["eod_completion"].lt(f["date"].dt.tz_localize("UTC") + pd.Timedelta(days=1))).any():
            raise ValueError("completion precedes assumed day end")
        if not set(f["eod_state"]).issubset({"valid_completion", "missing_completion", "invalid_completion", "before_assumed_day_end"}):
            raise ValueError("unknown completion state")
        if f[["price", "volume_usd"]].isna().any().any():
            raise ValueError("source rows must contain observed price and volume")
        sources[ticker] = f.set_index("date").sort_index()
    volume = _validate_daily(pd.DataFrame({t: f["volume_usd"] for t, f in sources.items()}), prices=False)
    prices = _validate_daily(pd.DataFrame({t: f["price"] for t, f in sources.items()}), prices=True)
    stamp = pd.DataFrame({t: f["eod_completion"] for t, f in sources.items()}).reindex(volume.index)
    state = pd.DataFrame({t: f["eod_state"] for t, f in sources.items()}).reindex(volume.index)
    return prices, volume, stamp, state


def month_cells(volume, completion, state, month, top_n=40) -> dict:
    month = _dates(month)
    if month.day != 1 or type(top_n) is not int or top_n < 1:
        raise ValueError("invalid month or top_n")
    result = {}
    for lag in LAGS:
        rank_end = month-pd.Timedelta(days=1+lag)
        dates = pd.date_range(rank_end-pd.Timedelta(days=29), rank_end)
        for gate in GATES:
            table = _candidate_table(volume, completion, state, month, rank_end, gate, 30, 60)
            eligible = table.index[table["eligibility_status"].eq("eligible")].tolist()
            w = volume.reindex(index=dates, columns=eligible)
            values = np.sort(w.to_numpy(), axis=0)
            scores = {"mean": w.mean(), "median": w.median(),
                      "trimmed_mean": pd.Series(values[3:-3].mean(axis=0), index=w.columns)}
            if not all(np.isfinite(score).all() for score in scores.values()):
                raise ValueError("nonfinite rank score")
            for score, values in scores.items():
                ids = sorted((t for t in eligible if values[t] > 0), key=lambda t: (-values[t], t))[:top_n]
                result[cell(lag, gate, score)] = {"eligible": set(eligible), "selected": set(ids),
                    "zero_robust_score": int(values.eq(0).sum()), "rank_end": rank_end,
                    "support_reasons": {str(k): int(v) for k, v in table["eligibility_status"].value_counts().items()}}
    return result


def _contrast(a: list[set], b: list[set]) -> dict:
    shared = sum(len(x & y) for x, y in zip(a, b, strict=True))
    union = sum(len(x | y) for x, y in zip(a, b, strict=True))
    return {"shared_asset_months": shared, "union_asset_months": union,
            "left_only": sum(len(x-y) for x,y in zip(a,b,strict=True)),
            "right_only": sum(len(y-x) for x,y in zip(a,b,strict=True)),
            "changed_months": sum(x != y for x,y in zip(a,b,strict=True)),
            "pooled_jaccard": shared/union if union else None}


def joint_study(data, *, start, end, top_n=40) -> dict:
    start, end = _dates(start), _dates(end)
    if start > end or type(top_n) is not int or top_n < 1:
        raise ValueError("invalid study window or top_n")
    prices, volume, completion, state = matrices(data)
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    choices = {cell(lag,g,s): [] for lag in LAGS for g in GATES for s in SCORES}
    elig = {k: [] for k in choices}
    counts = {k: {"empty_months": 0, "planned_member_days": 0, "observed_member_days": 0,
                  "positive_volume_member_days": 0, "zero_robust_score": 0, "support_reasons": {}} for k in choices}
    for month in months:
        rows = month_cells(volume, completion, state, month, top_n)
        days = pd.date_range(max(start,month), min(end,month+pd.offsets.MonthEnd(0)))
        for k, row in rows.items():
            selected = row["selected"]
            choices[k].append(selected)
            elig[k].append(row["eligible"])
            t = counts[k]
            t["empty_months"] += int(not selected)
            t["planned_member_days"] += len(selected)*len(days)
            observed = volume.reindex(index=days, columns=sorted(selected)).where(prices.reindex(index=days, columns=sorted(selected)).notna())
            t["observed_member_days"] += int(observed.notna().to_numpy().sum())
            t["positive_volume_member_days"] += int(observed.gt(0).to_numpy().sum())
            t["zero_robust_score"] += row["zero_robust_score"]
            for reason, n in row["support_reasons"].items():
                t["support_reasons"][reason] = t["support_reasons"].get(reason,0)+n
    for k, sets in choices.items():
        counts[k].update({"selected_asset_months": sum(map(len, sets)), "eligible_asset_months": sum(map(len,elig[k])),
                          "unique_assets": len(set.union(*sets)),
                          "entries": sum(len(b-a) for a,b in zip(sets[:-1],sets[1:],strict=True)),
                          "exits": sum(len(a-b) for a,b in zip(sets[:-1],sets[1:],strict=True))})
    contrasts = {}
    interactions = {}
    for lag in LAGS:
        for s in SCORES:
            a,b = cell(lag,False,s),cell(lag,True,s)
            contrasts[f"{a}__vs__{b}"] = _contrast(choices[a],choices[b])
        for g in GATES:
            for s in SCORES[1:]:
                a,b = cell(lag,g,"mean"),cell(lag,g,s)
                contrasts[f"{a}__vs__{b}"] = _contrast(choices[a],choices[b])
        for s in SCORES[1:]:
            off = _contrast(choices[cell(lag,False,"mean")],choices[cell(lag,False,s)])
            on = _contrast(choices[cell(lag,True,"mean")],choices[cell(lag,True,s)])
            interactions[f"lag_{lag}__{s}"] = on["changed_months"]-off["changed_months"]
    for g in GATES:
        for s in SCORES:
            for lag in LAGS[1:]:
                a,b = cell(0,g,s),cell(lag,g,s)
                contrasts[f"{a}__vs__{b}"] = _contrast(choices[a],choices[b])
    return {"months":len(months),"candidate_count":len(data),"cells":counts,"paired_selection_contrasts":contrasts,
            "descriptive_gate_by_score_interaction_changed_months":interactions,
            "scope":"retrospective fixed-window rank contrasts; last full EOD completion is not first publication or exact historical vintage",
            "registered_defaults_changed":False,"historical_performance_revalidated":False}


def audit_joint(directory: Path, *, start, end, top_n=40) -> dict:
    data, inventory = load_local_completion_archive(directory)
    result = {"inventory": inventory,"start":str(_dates(start).date()),"end":str(_dates(end).date()),"top_n":top_n,
              **joint_study(data,start=start,end=end,top_n=top_n)}
    result["aggregate_sha256"] = lineage_digest(result)
    return result
