"""Conditional same-base source identity audit; a filename is not an issuer or fungibility proof."""

from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.data.coinmetrics import monthly_selection, read_asset
from quantai.data.crypto_peg_proxy import _calendar_date, _validate_daily
from quantai.data.equity_provenance import lineage_digest
from quantai.data.manifest import sha256_file

POLICIES = ("fixed_global_source", "cutoff_qualified_source")


def source_groups(symbols) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    seen = set()
    for s in sorted(symbols):
        if not isinstance(s, str) or not s or "_" == s[0] or s != s.strip() or s.upper() in seen:
            raise ValueError("invalid or colliding source identity")
        seen.add(s.upper())
        groups.setdefault(s.split("_", 1)[0].upper(), []).append(s)
    for names in groups.values():
        if len({s.split("_", 1)[0] for s in names}) != 1:
            raise ValueError("colliding normalized base identity")
        names.sort(key=lambda s: ("_" in s, s))
    if not groups:
        raise ValueError("no source groups")
    return groups


def load_sources(directory: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    raw, inventory = {}, {}
    for path in sorted(Path(directory).glob("*.csv")):
        key = path.stem.upper()
        if key in inventory:
            raise ValueError("colliding source filenames")
        before = sha256_file(path)
        data = read_asset(path)
        if sha256_file(path) != before:
            raise ValueError("source changed during read")
        inventory[key] = {"name": path.name, "sha256": before, "bytes": path.stat().st_size,
                          "usable_rows": 0 if data is None else len(data)}
        if data is not None:
            raw[path.stem] = data.set_index("date")
    groups = source_groups(raw)
    p = pd.DataFrame({s: f["close"] for s, f in raw.items()})
    v = pd.DataFrame({s: f["volume_usd"] for s, f in raw.items()})
    return p, v, {"inventory_sha256": lineage_digest(inventory), "files_examined": len(inventory),
                  "usable_source_files": len(raw), "base_groups": len(groups)}


def conditional_selections(prices, volume, *, start, end, top_n=40) -> dict:
    prices, volume = _validate_daily(prices, prices=True), _validate_daily(volume, prices=False)
    if set(prices.columns) != set(volume.columns):
        raise ValueError("price and volume source identity mismatch")
    start, end = _calendar_date(start), _calendar_date(end)
    if type(top_n) is not int or top_n < 1:
        raise ValueError("positive integer top_n required")
    groups = source_groups(prices.columns)
    volume = volume.where(prices.reindex(index=volume.index, columns=volume.columns).notna())
    ranking = monthly_selection(volume, top_n=len(volume.columns), start=start, end=end)
    months = pd.date_range(start.to_period("M").to_timestamp(), end, freq="MS")
    rows = {p: [] for p in POLICIES}
    qualified = {p: [] for p in POLICIES}
    for month in months:
        cutoff = month - pd.Timedelta(days=1)
        r = ranking[ranking["decision_date"] == cutoff].set_index("ticker")
        for policy in POLICIES:
            candidates = []
            for base, sources in sorted(groups.items()):
                choices = sources[:1] if policy == POLICIES[0] else sources
                chosen = next((s for s in choices if s in r.index), None)
                if chosen is not None:
                    candidates.append({"base": base, "source": chosen, "score": float(r.loc[chosen, "score_usd"]),
                                       "decision_date": cutoff, "start": max(start, month),
                                       "end": min(end, month+pd.offsets.MonthEnd(0))})
            candidates.sort(key=lambda row: (-row["score"], row["base"]))
            qualified[policy].extend(candidates)
            rows[policy].extend(candidates[:top_n])
    return {"groups": groups, "months": months, "start": start, "end": end, "top_n": top_n,
            "selections": rows, "qualified": qualified}


def matched_sources(a: pd.Series, b: pd.Series, va: pd.Series, vb: pd.Series, dates) -> dict:
    x, y = a.reindex(dates), b.reindex(dates)
    vx, vy = va.reindex(dates), vb.reindex(dates)
    both = x.notna() & y.notna() & vx.notna() & vy.notna()
    valid = both & both.shift(fill_value=False)
    with np.errstate(divide="ignore", invalid="ignore"):
        gaps = (np.log(x).diff() - np.log(y).diff()).abs()[valid]
        ratio = (np.log(x) - np.log(y)).abs()[both]
        positive = both & vx.gt(0) & vy.gt(0)
        volume_ratio = (np.log(vx.where(positive)) - np.log(vy.where(positive))).abs()[positive]
    def quantiles(series):
        return {str(q): float(series.quantile(q)) if len(series) else None for q in (.5, .95, 1.)}
    return {"calendar_days": len(dates), "both_complete_days": int(both.sum()),
            "both_adjacent_intervals": int(valid.sum()), "both_positive_volume_days": int(positive.sum()),
            "absolute_log_return_gap": quantiles(gaps), "absolute_log_price_ratio": quantiles(ratio),
            "absolute_log_positive_volume_ratio": quantiles(volume_ratio)}


def aggregate_identity_sensitivity(study: dict, prices, volume) -> dict:
    dates = pd.date_range(study["start"], study["end"])
    p = prices.reindex(dates)
    v = volume.reindex(dates)
    report = {}
    for policy in POLICIES:
        selected = study["selections"][policy]
        states = pd.DataFrame(None, index=dates, columns=sorted(study["groups"]), dtype=object)
        observed = pd.DataFrame(False, index=dates, columns=states.columns)
        liquid = observed.copy()
        for row in selected:
            sl = slice(row["start"], row["end"])
            base, source = row["base"], row["source"]
            states.loc[sl, base] = source
            available = p.loc[sl, source].notna() & v.loc[sl, source].notna()
            observed.loc[sl, base] = available
            liquid.loc[sl, base] = available & v.loc[sl, source].gt(0)
        planned = states.notna()
        common = planned & planned.shift(fill_value=False)
        same_source = states.eq(states.shift()) & common
        valid_returns = same_source & observed & observed.shift(fill_value=False)
        report[policy] = {"selected_base_months": len(selected), "qualified_base_months": len(study["qualified"][policy]),
                          "unique_selected_bases": len({r["base"] for r in selected}),
                          "planned_member_days": int(planned.to_numpy().sum()),
                          "observed_member_days": int(observed.to_numpy().sum()),
                          "positive_volume_member_days": int(liquid.to_numpy().sum()),
                          "adjacent_selected_day_intervals": int(common.to_numpy().sum()),
                          "source_switch_intervals_excluded": int((common & ~same_source).to_numpy().sum()),
                          "same_source_complete_adjacent_intervals": int(valid_returns.to_numpy().sum())}
    def keys(rows):
        return {(r["decision_date"], r["base"]): r["source"] for r in rows}
    a, b = (keys(study["selections"][policy]) for policy in POLICIES)
    qa, qb = (keys(study["qualified"][policy]) for policy in POLICIES)
    pairs = []
    for base, sources in study["groups"].items():
        for x, y in combinations(sources, 2):
            pairs.append({"base": base, "source_a": x, "source_b": y,
                          **matched_sources(p[x], p[y], v[x], v[y], dates)})
    return {"policy_results": report, "months": len(study["months"]), "base_groups": len(study["groups"]),
            "multi_source_groups": sum(len(s)>1 for s in study["groups"].values()),
            "selected_shared_base_months": len(a.keys() & b.keys()),
            "selected_fixed_only": len(a.keys()-b.keys()), "selected_cutoff_only": len(b.keys()-a.keys()),
            "selected_shared_source_disagreements": sum(a[k]!=b[k] for k in a.keys() & b.keys()),
            "qualified_cutoff_only_base_months": len(qb.keys()-qa.keys()),
            "qualified_shared_source_disagreements": sum(qa[k]!=qb[k] for k in qa.keys() & qb.keys()),
            "multi_source_pair_diagnostics": pairs,
            "scope": "same-base filename convention, no verified issuer identity, fungibility, publication vintage or trade fill",
            "registered_defaults_changed": False}


def audit_source_identity(directory: Path, *, start, end, top_n=40) -> dict:
    prices, volume, inventory = load_sources(directory)
    study = conditional_selections(prices, volume, start=start, end=end, top_n=top_n)
    result = {"inventory": inventory, "start": str(study["start"].date()), "end": str(study["end"].date()),
              "top_n": top_n, **aggregate_identity_sensitivity(study, prices, volume)}
    result["aggregate_sha256"] = lineage_digest(result)
    return result
