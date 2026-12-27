"""Compare fitted Risk Studio summaries with a distinct prior-only synthetic allocation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from quantai.paper.journal import read_bounded
from quantai.portfolio.allocation import allocation_oos_summary, allocation_plan, replay_allocation
from quantai.portfolio.cvar import optimise_portfolio
from quantai.quote_stream.model import strict_json

LOOKBACK = 120
EVAL_OBSERVATIONS = 252
REBALANCE = 20
METHODS = ("equal_weight", "hrp", "min_variance")


def audit(panel):
    required = {"id", "title", "assets", "dates", "returns", "periods_per_year", "start", "end", "n_obs", "note"}
    if type(panel) is not dict or set(panel) != required or panel["id"] not in {"equity_sectors", "crypto_majors"}:
        raise ValueError("fixed published synthetic return panels only")
    if "synthetic" not in panel["title"].lower() or type(panel["note"]) is not str:
        raise ValueError("synthetic panel label required")
    assets = panel["assets"]
    dates = panel["dates"]
    if (type(assets) is not list or type(dates) is not list or len(set(assets)) != len(assets)
            or not 2 <= len(assets) <= 16 or set(panel["returns"]) != set(assets)
            or len(dates) != panel["n_obs"] or not LOOKBACK + EVAL_OBSERVATIONS <= len(dates) <= 10000
            or dates[0] != panel["start"] or dates[-1] != panel["end"]
            or panel["periods_per_year"] not in {252, 365}):
        raise ValueError("published panel dimensions or support mismatch")
    idx = pd.DatetimeIndex(pd.to_datetime(dates, errors="raise"))
    if idx.hasnans or not idx.is_unique or not idx.is_monotonic_increasing:
        raise ValueError("complete chronological unique dates required")
    if not all(type(panel["returns"][a]) is list and len(panel["returns"][a]) == len(dates)
               and all(type(x) in {int, float} for x in panel["returns"][a]) for a in assets):
        raise ValueError("complete numeric common support required")
    x = pd.DataFrame({a: panel["returns"][a] for a in assets}, index=idx, dtype=float)
    start = x.index[-EVAL_OBSERVATIONS]
    rows = []
    for method in METHODS:
        fit = optimise_portfolio(x, method, periods_per_year=panel["periods_per_year"])
        fit_metrics = fit["metrics"]
        plan = allocation_plan(x, lookback=LOOKBACK, rebalance_every=REBALANCE, evaluation_start=start, method=method)
        if not all(t < issue for t, issue in zip(plan.audit["train_end"], plan.targets.index, strict=True)):
            raise ValueError("noncausal allocation training window")
        for cost in (0.0, 10.0):
            result = replay_allocation(x, plan, cost_bps=cost)
            summary = allocation_oos_summary(result)
            if not summary["evaluation_complete"] or summary["n_observations"] != EVAL_OBSERVATIONS:
                raise ValueError("incomplete posed evaluation support")
            rows.append({"method": method, "cost_bps": cost,
                         "fit_sample": {"observations": len(x), "annualized_sample_return": fit_metrics["ann_return"],
                                        "annualized_sample_volatility": fit_metrics["ann_vol"], "sample_sharpe": fit_metrics["sharpe"],
                                        "sample_max_drawdown": fit_metrics["max_drawdown"]},
                         "prior_only_replay": {k: v.isoformat() if isinstance(v, pd.Timestamp) else v
                                               for k, v in summary.items()},
                         "first_training_end": plan.audit["train_end"].iloc[0].isoformat(),
                         "first_execution": plan.targets.index[0].isoformat(), "rebalance_count": len(plan.targets)})
    return {"schema": "quantai-fit-versus-prior-allocation-v1", "panel_id": panel["id"],
            "data_scope": "already examined public synthetic panel", "rows": rows,
            "methodology": {"lookback_observations": LOOKBACK, "evaluation_observations": EVAL_OBSERVATIONS,
                            "rebalance_observations": REBALANCE, "fixed_friction_bps": [0, 10]},
            "limitations": ["Fit rows use full-panel mean/covariance and are not out-of-sample results.",
                            "Prior-only replay uses separately fitted chronological weights and explicit proportional friction.",
                            "The two summaries have different time support and estimands; no numeric fit-versus-replay effect size or universal ranking.",
                            "No actual executable quotes, financing, taxes, capacity or prospective strategy selection.",
                            "Existing public panels are synthetic and previously examined; no independent holdout or model performance claim."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-input-sha256", required=True)
    args = parser.parse_args()
    try:
        raw = read_bounded(args.input, 2 * 1024 * 1024)
        pin = hashlib.sha256(raw).hexdigest()
        if pin != args.expected_input_sha256:
            raise ValueError("return panel pin mismatch")
        result = audit(strict_json(raw, maximum=2 * 1024 * 1024))
        result["input_sha256"] = pin
        print(json.dumps(result, allow_nan=False, indent=2))
    except (TypeError, ValueError, ArithmeticError, KeyError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
