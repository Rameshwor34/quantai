"""Date-matched descriptive campaign comparison, without treating refits as independent trials."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.metrics import cagr, max_drawdown, sharpe
from quantai.research.campaign_audit import BASELINES, _load, require
from quantai.research.replay import RECEIPT, verify_replay
from quantai.validate.inputs import finite_matrix


def compare_campaign_market(before: Path, after: Path, market: str) -> dict:
    if market not in {"equities", "crypto"}:
        raise ValueError("unsupported market")
    sources = []
    for folder in (before, after):
        receipted = (folder / RECEIPT).is_file()
        receipt = verify_replay(folder) if receipted else None
        require(not receipt or receipt["status"] == "complete", "incomplete replay cannot be compared")
        summary = _load(folder, "campaign_summary.json")
        require(market in summary["markets"], "requested market not in campaign")
        info = summary["markets"][market]
        net = pd.read_parquet(folder / f"trial_net_{market}.parquet").astype(float)
        finite_matrix(net, "campaign net returns")
        require(isinstance(net.index, pd.DatetimeIndex) and len(net) == info["eval_days"],
                "campaign calendar/count mismatch")
        require(net.index[0].date().isoformat() == info["eval_start"]
                and net.index[-1].date().isoformat() == info["eval_end"], "campaign calendar mismatch")
        sources.append((summary, info, net, receipt))
    (a, ai, x, ar), (b, bi, y, br) = sources
    require(a["data"] == b["data"], "different data sources cannot be compared as matched trials")
    ppy = ai["periods_per_year"]
    require(np.isfinite(ppy) and ppy > 0 and ppy == bi["periods_per_year"], "annualization differs")
    common = x.index.intersection(y.index)
    require(len(common) >= 3, "insufficient common dates")
    keys = sorted(set(x.columns) & set(y.columns))
    require(bool(keys), "no common configurations")
    rows = []
    alias_count = 0
    for key in keys:
        parts = key.split("|")
        require(len(parts) == 5, "malformed configuration")
        if parts[0] in BASELINES and parts[2] == "kfold":
            alias_count += 1
            continue
        old, new = x.loc[common, key], y.loc[common, key]
        old_sr, new_sr = sharpe(old, ppy), sharpe(new, ppy)
        rows.append({
            "config": key, "old_sharpe": old_sr, "new_sharpe": new_sr, "delta_sharpe": new_sr - old_sr,
            "old_cagr": cagr(old, ppy), "new_cagr": cagr(new, ppy),
            "old_drawdown": max_drawdown(old), "new_drawdown": max_drawdown(new),
            "mean_absolute_daily_return_delta": float((new-old).abs().mean()),
        })
    require(bool(rows), "no distinct logged configurations")
    rows.sort(key=lambda r: (-abs(r["delta_sharpe"]), r["config"]))
    return {"scope": "matched-calendar descriptive comparison of fitted strategies, not a causal or significance test",
            "data": a["data"], "market": market,
            "before_revision": a["git_commit"], "after_revision": b["git_commit"],
            "before_receipted": ar is not None, "after_receipted": br is not None,
            "before_observations": len(x), "after_observations": len(y),
            "common_observations": len(common), "common_start": common[0].date().isoformat(),
            "common_end": common[-1].date().isoformat(), "baseline_aliases_excluded": alias_count,
            "before_only_configs": len(set(x.columns)-set(y.columns)),
            "after_only_configs": len(set(y.columns)-set(x.columns)),
            "matched_distinct_configs": len(rows), "comparisons": rows}
