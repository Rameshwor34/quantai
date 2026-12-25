"""Integrate causal allocation plans with the cash-funded execution ledger.

Synthetic returns, guessed ADV and trailing sigma are hypothetical. Results
illustrate model sensitivity; they do not estimate investable market capacity,
predict realized performance, or provide investment recommendations.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.execution import ExecutionPolicy, ExecutionResult, simulate_execution
from quantai.backtest.execution_study import aggregate_execution
from quantai.portfolio._inputs import finite_returns, positive_integer
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import AllocationPlan, allocation_plan, replay_allocation
from quantai.portfolio.tail_benchmarks import stress_pnl_attribution

EXECUTION_PROTOCOL = {
    "bounded_last_observations":240, "lookback":120, "rebalance_every":30,
    "methods":["equal_weight","inverse_volatility","hrp"],
    "bounds":[0.,.4], "initial_cash":1_000_000., "hypothetical_adv":1_000_000.,
    "sigma_lookback":120, "sigma_floor":.001, "turnover_limit":1.,
    "fee_bps":1., "half_spread_bps":2., "impact_kappa":.1,
    "scenarios":[
        {"id":"low_participation","participation_limit":.02,"friction_scale":1.},
        {"id":"baseline","participation_limit":.10,"friction_scale":1.},
        {"id":"high_participation","participation_limit":.25,"friction_scale":1.},
        {"id":"double_friction","participation_limit":.10,"friction_scale":2.},
    ],
}


def bridge_execution_inputs(
    returns: pd.DataFrame, plan: AllocationPlan, *, adv_notional: float,
    sigma_lookback: int, sigma_floor: float,
) -> tuple[pd.DataFrame,pd.DataFrame,pd.DataFrame,pd.DataFrame,pd.DataFrame]:
    """Translate pre-return execution dates to prior end-of-bar decisions.

    One lead-in decision bar is retained with cash only. Target rows in the
    allocator denote the return bar where holdings are sought; the execution
    engine already lags decisions by one bar, so place each target at train_end
    (one observed bar earlier). No double lag or decision on same-bar returns.
    """
    x=finite_returns(returns,min_rows=3)
    if not isinstance(x.index,pd.DatetimeIndex) or x.index.hasnans or (x.to_numpy()<-1).any():
        raise ValueError("execution bridge needs complete dated simple returns")
    sigma_lookback=positive_integer(sigma_lookback,"sigma lookback",minimum=2)
    if not np.isfinite([adv_notional,sigma_floor]).all() or min(adv_notional,sigma_floor)<=0:
        raise ValueError("positive finite hypothetical ADV and sigma floor required")
    # Replay ideal reference once as a rigorous plan-clock/target integrity gate.
    replay_allocation(x,plan,cost_bps=0)
    if sigma_lookback>plan.lookback:
        raise ValueError("sigma lookback must fit in the available training history")
    sigma=x.rolling(sigma_lookback,min_periods=sigma_lookback).std(ddof=1).clip(lower=sigma_floor)
    targets=pd.DataFrame(np.nan,index=x.index,columns=x.columns)
    for execution,row in plan.targets.iterrows():
        i=int(x.index.get_loc(execution))
        decision=x.index[i-1]
        if plan.audit.at[execution,"train_end"]!=decision:
            raise ValueError("target train end does not match preceding decision bar")
        targets.loc[decision]=row.reindex(x.columns)
    first=int(x.index.get_loc(plan.evaluation_start))-1
    targets=targets.iloc[first:]
    sigma=sigma.iloc[first:]
    eligible=sigma.notna() & np.isfinite(sigma)
    if not eligible.loc[targets.notna().any(axis=1)].all().all():
        raise ValueError("scheduled target lacks causal liquidity input")
    adv=pd.DataFrame(adv_notional,index=targets.index,columns=x.columns)
    return targets,x.iloc[first:],adv,sigma,eligible


def reference_bridge(result: ExecutionResult, ideal: dict, *, initial_cash: float) -> dict:
    """Exact additive terminal-NAV bridge using equal starting wealth and clock.

    Ideal allocation uses instantaneous unconstrained fully invested targets
    and no friction. Actual cash-funded execution uses lagged target decisions,
    participation/turnover/cash constraints and costs. The market P&L gap
    includes exposure/timing differences; it is not a unique constraint effect.
    """
    ledger=result.ledger
    actual=ledger.iloc[1:]
    ideal_path=ideal["path"]
    if not actual.index.equals(ideal_path.index):
        raise ValueError("execution and ideal comparison clocks differ")
    if not np.isclose(ledger.end_nav.iloc[0],initial_cash) or ledger.filled_notional.iloc[0]!=0:
        raise ValueError("lead-in bar must remain cash only")
    end_actual=float(actual.end_nav.iloc[-1])
    end_ideal=float(ideal_path.nav.iloc[-1]*initial_cash)
    market_actual=float(actual.market_pnl.sum())
    market_ideal=float((ideal_path.nav.iloc[-1]-1)*initial_cash)
    cost=float(actual.total_cost.sum())
    gap=end_actual-end_ideal
    err=gap-(market_actual-market_ideal)+cost
    if abs(err)>1e-6:
        raise ArithmeticError("reference bridge does not reconcile")
    return {"actual_terminal_nav":end_actual,"ideal_terminal_nav":end_ideal,
            "actual_minus_ideal_nav":gap,"actual_market_pnl":market_actual,"ideal_market_pnl":market_ideal,
            "market_pnl_difference":market_actual-market_ideal,"actual_cost":cost,
            "bridge_error":err,"n_observations":len(actual)}


def realized_exposure(result: ExecutionResult, plan: AllocationPlan) -> dict:
    """Actual post-fill allocation tracking and end-bar exposure including cash.

    Tracking distance is measured immediately after the fill, before realized
    asset returns. Cash-inclusive concentration uses closing marked positions;
    it is a weight statistic, not a prediction of variance.
    """
    ledger=result.ledger
    pos=result.ending_positions
    previous=pos.shift(1).fillna(0.)
    post=previous+result.filled_dollars
    post_nav=ledger.start_nav-ledger.total_cost
    post_weights=post.div(post_nav,axis=0)
    # Execution dates are scheduled, even if no dollar order is emitted.
    w=post_weights.loc[plan.targets.index]
    if not w.columns.equals(plan.targets.columns):
        raise ValueError("target and realized weight assets differ")
    cash_after=1-w.sum(axis=1)
    distance=.5*((w-plan.targets).abs().sum(axis=1)+cash_after.abs())
    closing=pos.div(ledger.end_nav,axis=0)
    cash=ledger.cash/ledger.end_nav
    if not np.allclose(closing.sum(axis=1)+cash,1.,atol=1e-8,rtol=0):
        raise ArithmeticError("closing weights do not reconcile including cash")
    hhi=closing.pow(2).sum(axis=1)+cash.pow(2)
    # Exclude the lead-in decision bar; retain all OOS holding bars.
    return {"mean_post_fill_target_distance":float(distance.mean()),
            "max_post_fill_target_distance":float(distance.max()),
            "mean_post_fill_cash_weight":float(cash_after.mean()),
            "mean_closing_cash_weight":float(cash.iloc[1:].mean()),
            "mean_cash_inclusive_effective_assets":float((1/hhi.iloc[1:]).mean()),
            "max_closing_risky_asset_weight":float(closing.iloc[1:].max().max()),
            "final_cash_weight":float(cash.iloc[-1]),
            "final_risky_asset_weights":closing.iloc[-1].to_dict()}


def realized_stress(result: ExecutionResult) -> dict:
    """Same hypothetical terminal holding shocks for every execution scenario."""
    pos=result.ending_positions.iloc[-1]
    nav=float(result.ledger.end_nav.iloc[-1])
    if "__cash__" in pos.index:
        raise ValueError("reserved stress cash label conflicts with asset")
    weights=pd.concat([pos/nav,pd.Series({"__cash__":float(result.ledger.cash.iloc[-1]/nav)})])
    shocks=pd.DataFrame([[-.1]*len(pos)+[0.],[-.2]+[.02]*(len(pos)-1)+[0.]],
                        index=["uniform_risky_drop","first_asset_drop"],columns=weights.index)
    components,summary=stress_pnl_attribution(weights,shocks,notional=nav,unit="hypothetical currency units")
    return {"notional":nav,"cash_shock":0.,"shock_fractions":shocks.to_dict(orient="index"),
            "pnl_components":components.to_dict(orient="index"),"totals":summary.to_dict(orient="index")}


def run_allocator_execution_study(panel_root: Path) -> dict:
    """Frozen 3 panels x 3 allocator policies x 4 execution scenarios."""
    p=EXECUTION_PROTOCOL
    base=ExecutionPolicy(initial_cash=p["initial_cash"],turnover_limit=p["turnover_limit"],
                         fee_bps=p["fee_bps"],half_spread_bps=p["half_spread_bps"],
                         impact_kappa=p["impact_kappa"],missing_mark="raise")
    runs=[]
    for panel_id in PANEL_HASHES:
        x, provenance=load_pinned_panel(panel_root,panel_id)
        x=x.tail(p["bounded_last_observations"])
        for method in p["methods"]:
            plan=allocation_plan(x,lookback=p["lookback"],rebalance_every=p["rebalance_every"],
                                 method=method,bounds=tuple(p["bounds"]))
            targets,returns,adv,sigma,eligible=bridge_execution_inputs(
                x,plan,adv_notional=p["hypothetical_adv"],sigma_lookback=p["sigma_lookback"],
                sigma_floor=p["sigma_floor"])
            ideal=replay_allocation(x,plan,cost_bps=0.)
            if not ideal["evaluation_complete"]:
                raise ArithmeticError("ideal reference ended before common clock")
            for case in p["scenarios"]:
                scale=case["friction_scale"]
                policy=replace(base,participation_limit=case["participation_limit"],
                               fee_bps=base.fee_bps*scale,half_spread_bps=base.half_spread_bps*scale,
                               impact_kappa=base.impact_kappa*scale)
                result=simulate_execution(targets,returns,adv,sigma,eligible,policy)
                execution=aggregate_execution(result,adv,policy)
                if not execution["reconciliation"]["passes"]:
                    raise ArithmeticError("cash-funded execution reconciliation failed")
                runs.append({"panel_id":panel_id,"panel_sha256":provenance["sha256"],"method":method,
                             "scenario":case,"train_first":x.index[0].isoformat(),
                             "first_decision":targets.index[0].isoformat(),"first_execution":plan.evaluation_start.isoformat(),
                             "last_execution_observation":returns.index[-1].isoformat(),
                             "scheduled_orders":len(plan.targets),"execution":execution,
                             "reference":reference_bridge(result,ideal,initial_cash=base.initial_cash),
                             "exposure":realized_exposure(result,plan),"stress":realized_stress(result)})
    receipt={"version":"1.0.0","evidence":"pinned synthetic returns and hypothetical liquidity/costs; exploratory only",
             "protocol":p,"scope":"no winner selection, no live trading, no market capacity or investment claims",
             "clock":"allocator target uses strictly past observed returns; engine receives the target one observed bar earlier; fills before target-bar returns; initial cash-only decision bar excluded from ideal-reference comparison",
             "attribution_limit":"overlapping constraint-hit counts are witnesses, not exclusive causal decomposition; market-P&L gap includes allocation and path effects",
             "runs":runs}
    digest=hashlib.sha256(json.dumps(receipt,allow_nan=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {**receipt,"receipt_sha256":digest}
