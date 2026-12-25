"""Independent conditional fillability bounds for the synthetic execution ledger.

Maximum gross fill is an accounting objective given a fixed requested order,
pretrade holdings/cash and hypothetical participation/ADV/sigma. This is not
target-quality optimization, a market-capacity estimate, or trade advice.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from quantai.backtest.execution import ExecutionPolicy, simulate_execution
from quantai.backtest.execution_study import aggregate_execution
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import allocation_plan
from quantai.portfolio.allocator_execution import bridge_execution_inputs

FILLABILITY_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "bounds":[0.,.4],"policies":["equal_weight","inverse_volatility"],
    "adv_volume_multipliers":[.25,.5,1.],"hypothetical_adv":1_000_000.,
    "initial_cash":1_000_000.,"participation_limit":.10,"turnover_limit":1.,
    "fee_bps":1.,"half_spread_bps":2.,"impact_kappa":.10,"sigma_floor":.001,
}
_TOL=1e-6


def _inputs(request,positions,adv,sigma,eligible,cash,nav,policy):
    q=np.asarray(request,dtype=float)
    h=np.asarray(positions,dtype=float)
    a=np.asarray(adv,dtype=float)
    s=np.asarray(sigma,dtype=float)
    e=np.asarray(eligible)
    if (q.ndim!=1 or not len(q) or any(x.shape!=q.shape for x in (h,a,s,e))
            or not np.isfinite(q).all() or not np.isfinite(h).all() or (h<0).any()
            or not np.isfinite([cash,nav]).all() or cash < -_TOL or nav<=0
            or not np.isclose(cash+h.sum(),nav,rtol=0,atol=_TOL)
            or not np.isin(e,[True,False]).all() or np.isinf(a).any() or np.isinf(s).any()
            or (a<0).any() or (s<0).any()):
        raise ValueError("invalid matched pretrade positions, cash/NAV, order or liquidity inputs")
    # Floating accumulation can leave a negligible negative cash residual.
    cash=max(0.,float(cash))
    can=e.astype(bool)&np.isfinite(a)&(a>0)&np.isfinite(s)
    sign=np.sign(q)
    cap=np.minimum(np.abs(q),np.where(can,np.nan_to_num(a,nan=0.)*policy.participation_limit,0.))
    cap=np.where(sign<0,np.minimum(cap,h),cap)
    return q,h,a,s,sign,cap,cash


def _true_cost(magnitude:np.ndarray,adv:np.ndarray,sigma:np.ndarray,policy:ExecutionPolicy) -> float:
    active=magnitude>0
    if ((adv[active]<=0)|~np.isfinite(adv[active])|~np.isfinite(sigma[active])).any():
        raise ValueError("positive fills require finite causal ADV and sigma")
    linear=(policy.fee_bps+policy.half_spread_bps)/1e4
    impact=(policy.impact_kappa*sigma[active]*magnitude[active]*np.sqrt(magnitude[active]/adv[active])).sum()
    return float(linear*magnitude.sum()+impact)


def _lp_fill(cap,sign,cost_per_dollar,cash,turnover_cap):
    """Maximize sum(q), linear cash consumption includes signed trade and cost."""
    A=np.vstack([np.ones(len(cap)),sign+cost_per_dollar])
    upper=np.array([turnover_cap,cash])
    res=linprog(-np.ones(len(cap)),A_ub=A,b_ub=upper,
                bounds=[(0.,float(v)) for v in cap],method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError("conditional linear fillability solve failed")
    q=res.x
    residual=max(0.,float((A@q-upper).max()),float((-q).max()),float((q-cap).max()))
    if residual>_TOL or abs(-res.fun-q.sum())>_TOL:
        raise ArithmeticError("linear fill witness infeasible or objective mismatch")
    return q,residual


def _check_fill(magnitude,sign,cap,h,adv,sigma,cash,turnover_cap,policy):
    """Independent nonlinear cash/holdings/participation/turnover verification."""
    cost=_true_cost(magnitude,adv,sigma,policy)
    post_cash=cash-float(sign@magnitude)-cost
    post=h+sign*magnitude
    errors={"negative_magnitude":max(0.,float((-magnitude).max())),
            "capacity_violation":max(0.,float((magnitude-cap).max())),
            "turnover_violation":max(0.,float(magnitude.sum()-turnover_cap)),
            "cash_shortfall":max(0.,-post_cash),
            "short_position":max(0.,float((-post).max()))}
    if max(errors.values())>_TOL:
        raise ArithmeticError("nonlinear conditional fill witness is infeasible")
    return {"true_cost":cost,"post_cash":post_cash,"gross_fill":float(magnitude.sum()),"max_residuals":errors}


def conditional_fill_bounds(request,positions,adv,sigma,eligible,*,cash:float,nav:float,
                            policy:ExecutionPolicy,actual_fill=None) -> dict:
    """Return feasible lower witness and relaxed upper bound on max gross fill.

    For 0<=q<=cap, k*sigma*q*sqrt(q/ADV) <=
    k*sigma*sqrt(cap/ADV)*q. The conservative LP therefore yields a genuinely
    feasible nonlinear candidate. Dropping nonnegative impact gives a
    relaxation. No claim either solution improves the multi-period target.
    """
    q,h,a,s,sign,cap,cash=_inputs(request,positions,adv,sigma,eligible,cash,nav,policy)
    tc=policy.turnover_limit*nav
    linear=np.full(len(q),(policy.fee_bps+policy.half_spread_bps)/1e4)
    impact_upper=np.zeros(len(q))
    active=cap>0
    impact_upper[active]=policy.impact_kappa*s[active]*np.sqrt(cap[active]/a[active])
    upper,upper_err=_lp_fill(cap,sign,linear,cash,tc)
    lower,lower_err=_lp_fill(cap,sign,linear+impact_upper,cash,tc)
    lower_true=_check_fill(lower,sign,cap,h,a,s,cash,tc,policy)
    upper_gross=float(upper.sum())
    lower_gross=float(lower.sum())
    if lower_gross>upper_gross+_TOL:
        raise ArithmeticError("conservative lower exceeds relaxed upper")
    actual=None
    if actual_fill is not None:
        f=np.asarray(actual_fill,dtype=float)
        if f.shape!=q.shape or not np.isfinite(f).all() or (f*sign < -_TOL).any() or (np.abs(f[sign==0])>_TOL).any():
            raise ValueError("actual fill direction does not match fixed request")
        actual=_check_fill(np.abs(f),sign,cap,h,a,s,cash,tc,policy)
        if actual["gross_fill"]>upper_gross+_TOL:
            raise ArithmeticError("actual feasible fill exceeds relaxed upper")
    witnessed=max(lower_gross,actual["gross_fill"] if actual else 0.)
    if witnessed>upper_gross+_TOL:
        raise ArithmeticError("feasible witness exceeds upper bound")
    return {"requested_gross":float(np.abs(q).sum()),"capacity_sum":float(cap.sum()),
            "gross_turnover_cap":float(tc),"upper_relaxed_max_gross":upper_gross,
            "lower_conservative_max_gross":lower_gross,"best_witnessed_feasible_gross":witnessed,
            "bound_width":max(0.,upper_gross-witnessed),
            "conservative_lp_residual":lower_err,"relaxed_lp_residual":upper_err,
            "conservative_true_feasibility":lower_true,
            "actual_true_feasibility":actual,
            "actual_upper_headroom":max(0.,upper_gross-actual["gross_fill"]) if actual else None,
            "conservative_candidate_minus_actual":lower_gross-actual["gross_fill"] if actual else None,
            "zero_impact_exact_lp":policy.impact_kappa==0,
            "conditional_objective":"maximum gross absolute fill of fixed signed request"}


def run_fillability_study(panel_root:Path) -> dict:
    """Causal engine paths at fixed volume factors, audited orders only."""
    p=FILLABILITY_PROTOCOL
    panels=[]
    policy=ExecutionPolicy(initial_cash=p["initial_cash"],participation_limit=p["participation_limit"],
                           turnover_limit=p["turnover_limit"],fee_bps=p["fee_bps"],
                           half_spread_bps=p["half_spread_bps"],impact_kappa=p["impact_kappa"],missing_mark="raise")
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        cases=[]
        for method in p["policies"]:
            plan=allocation_plan(x,lookback=p["lookback"],rebalance_every=p["rebalance_every"],
                                 method=method,bounds=tuple(p["bounds"]))
            for volume in p["adv_volume_multipliers"]:
                t,r,a,s,e=bridge_execution_inputs(x,plan,adv_notional=p["hypothetical_adv"]*volume,
                                                 sigma_lookback=p["lookback"],sigma_floor=p["sigma_floor"])
                result=simulate_execution(t,r,a,s,e,policy)
                aggregate=aggregate_execution(result,a,policy)
                if not aggregate["reconciliation"]["passes"]:
                    raise ArithmeticError("execution ledger failed reconciliation")
                audits=[]
                for execution in plan.targets.index:
                    i=int(t.index.get_loc(execution))
                    if i<1 or t.index[i-1]!=plan.audit.at[execution,"train_end"]:
                        raise ArithmeticError("lagged liquidity/order chronology mismatch")
                    check=conditional_fill_bounds(result.requested_dollars.iloc[i],result.ending_positions.iloc[i-1],
                                  a.iloc[i-1],s.iloc[i-1],e.iloc[i-1],cash=float(result.ledger.cash.iloc[i-1]),
                                  nav=float(result.ledger.start_nav.iloc[i]),policy=policy,
                                  actual_fill=result.filled_dollars.iloc[i])
                    actual=check["actual_true_feasibility"]
                    if (abs(actual["true_cost"]-result.ledger.total_cost.iloc[i])>_TOL
                            or abs(actual["gross_fill"]-result.ledger.filled_notional.iloc[i])>_TOL
                            or abs(actual["post_cash"]-result.ledger.cash.iloc[i])>_TOL):
                        raise ArithmeticError("actual fill cost/cash reconciliation mismatch")
                    audits.append({"execution":execution.isoformat(),"decision_and_liquidity_date":t.index[i-1].isoformat(),
                                   **check})
                totals={"upper_gross_sum":sum(z["upper_relaxed_max_gross"] for z in audits),
                        "true_feasible_gross_sum":sum(z["best_witnessed_feasible_gross"] for z in audits),
                        "actual_gross_sum":sum(z["actual_true_feasibility"]["gross_fill"] for z in audits),
                        "bound_width_sum":sum(z["bound_width"] for z in audits),
                        "candidate_improvement_orders":sum(z["conservative_candidate_minus_actual"]>_TOL for z in audits)}
                cases.append({"method":method,"volume_multiplier":volume,"n_oos":len(r)-1,
                              "scheduled_orders":len(plan.targets),"engine":aggregate,
                              "conditional_order_bounds":audits,"conditional_aggregate":totals})
        comparisons=[]
        for method in p["policies"]:
            ref=next(r for r in cases if r["method"]==method and r["volume_multiplier"]==1.)
            for case in cases:
                if case["method"]!=method or case["volume_multiplier"]==1.:
                    continue
                comparisons.append({"method":method,"volume_multiplier":case["volume_multiplier"],"reference_volume_multiplier":1.,
                                    "actual_gross_fill_difference":case["engine"]["filled_notional"]-ref["engine"]["filled_notional"],
                                    "market_pnl_difference":case["engine"]["market_pnl"]-ref["engine"]["market_pnl"],
                                    "cost_difference":case["engine"]["total_cost"]-ref["engine"]["total_cost"],
                                    "terminal_nav_difference":case["engine"]["terminal_nav"]-ref["engine"]["terminal_nav"]})
        panels.append({"source":source,"cases":cases,"paired_volume_descriptives":comparisons})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic returns and hypothetical causal dollar ADV, sigma and cost settings; no market capacity, trade advice or live execution",
            "limitations":"Per-order LP brackets condition on each realized engine path's own pretrade request, cash, NAV, holdings and prior liquidity; sums are descriptive bounds on those fixed orders, not a feasible alternative portfolio path. Max gross fill may sacrifice target tracking or economics. Lower uses conservative linear impact envelope, upper omits nonnegative impact; candidate never replayed. Volume scenarios use same fixed target schedules, but later requests depend on each path; no OOS winner selected."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
