"""Conditional post-cost allocation distance bounds for synthetic execution.

The objective is half-L1 dollar distance to desired post-cost asset/cash
weights, divided by pretrade NAV. It is not maximizing gross fill, market
tracking performance, or a recommendation to execute any candidate.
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
from quantai.portfolio.fillability_bounds import (
    FILLABILITY_PROTOCOL,
    _check_fill,
    _inputs,
)

TARGET_DISTANCE_PROTOCOL={
    **FILLABILITY_PROTOCOL,
    "gross_floor_fractions_of_actual":[0.,.5,1.],
    "objective":"half-L1 post-cost target-dollar distance divided by pretrade NAV",
}
_TOL=1e-6


def _target(weights,n):
    w=np.asarray(weights,dtype=float)
    if w.shape!=(n,) or not np.isfinite(w).all() or (w<0).any() or w.sum()>1+1e-12:
        raise ValueError("target must be valid long-only asset weights with optional cash")
    if w.sum()>1:
        w=w/w.sum()
    return np.r_[w,max(0.,1-w.sum())]


def target_distance(positions,post_cash:float,target,*,pre_nav:float) -> dict:
    """Measure post-cost holdings against desired proportions of post-cost NAV."""
    h=np.asarray(positions,dtype=float)
    t=_target(target,len(h))
    if (h.ndim!=1 or not len(h) or not np.isfinite(h).all() or (h<-_TOL).any()
            or not np.isfinite([post_cash,pre_nav]).all() or post_cash<-_TOL or pre_nav<=0):
        raise ValueError("invalid post-trade holdings or NAV")
    hcash=np.r_[h,post_cash]
    post_nav=float(hcash.sum())
    if post_nav<=0:
        raise ValueError("post-cost NAV must be positive")
    gap=hcash-t*post_nav
    dollars=float(np.abs(gap).sum()/2)
    return {"distance_dollars":dollars,"distance_over_pre_nav":dollars/pre_nav,
            "post_nav":post_nav,"cash_gap_dollars":float(gap[-1]),
            "max_abs_asset_gap_dollars":float(np.abs(gap[:-1]).max())}


def _distance_lp(h,sign,cap,cash,nav,target,linear,upper,turnover_cap,gross_floor,*,conservative):
    """Linear relaxation or conservative equality-cost candidate.

    q: fill magnitudes, c: expense, u: abs target-dollar deviation including
    cash. Asset gap = h_i + sign_i q_i - t_i (NAV-c).
    Cash gap = cash - sign'q - c - t_cash (NAV-c).
    """
    n=len(h)
    dim=2*n+2
    cost_idx=n
    u_idx=n+1
    A=[]
    b=[]
    def add(qcoef,costcoef,limit,ui=None,uc=0.):
        row=np.zeros(dim)
        row[:n]=qcoef
        row[cost_idx]=costcoef
        if ui is not None:
            row[u_idx+ui]=uc
        A.append(row)
        b.append(limit)
    ones=np.ones(n)
    add(ones,0.,turnover_cap)
    add(-ones,0.,-gross_floor)
    add(sign,1.,cash)
    add(linear,-1.,0.)
    add(-upper,1.,0.)
    if conservative:
        add(upper,-1.,0.)
    for i in range(n):
        qcoef=np.zeros(n)
        qcoef[i]=sign[i]
        const=h[i]-target[i]*nav
        add(qcoef,target[i],-const,i,-1.)
        add(-qcoef,-target[i],const,i,-1.)
    const=cash-target[-1]*nav
    add(-sign,target[-1]-1.,-const,n,-1.)
    add(sign,1.-target[-1],const,n,-1.)
    A=np.array(A)
    b=np.array(b)
    objective=np.r_[np.zeros(n+1),np.full(n+1,.5)]
    result=linprog(objective,A_ub=A,b_ub=b,
                   bounds=[(0.,float(v)) for v in cap]+[(0.,nav)]+[(0.,None)]*(n+1),
                   method="highs")
    if not result.success:
        if result.status==2 and conservative:
            return None,{"status":"conservative_infeasible"}
        raise ValueError(f"target-distance LP failed: {result.message}")
    if result.x is None or not np.isfinite(result.x).all():
        raise ArithmeticError("nonfinite target-distance LP solution")
    residual=max(0.,float((A@result.x-b).max()),float((-result.x).max()))
    if residual>_TOL or abs(result.fun-objective@result.x)>_TOL:
        raise ArithmeticError("target-distance LP primal witness mismatch")
    return result.x[:n],{"status":"optimal","lp_distance_dollars":float(result.fun),
                         "lp_assumed_cost":float(result.x[cost_idx]),"max_primal_residual":residual}


def conditional_target_distance_bounds(request,positions,adv,sigma,eligible,*,cash:float,nav:float,
                                       target,policy:ExecutionPolicy,actual_fill,
                                       gross_floor_fraction:float) -> dict:
    """Actual fill is feasible upper witness, relaxed LP is rigorous lower.

    Conservative LP sets cost equal to a linear upper envelope. Its candidate
    remains cash-feasible with true lower nonlinear cost, and is evaluated at
    actual cost rather than its conservative assumed cost. Infeasible
    conservative gross-floor candidates are classified, never relaxed.
    """
    q,h,a,s,sign,cap,cash=_inputs(request,positions,adv,sigma,eligible,cash,nav,policy)
    target_vec=_target(target,len(h))
    if not np.allclose(q,target_vec[:-1]*nav-h,atol=_TOL,rtol=0):
        raise ValueError("fixed request must correspond to desired pretrade target")
    if not np.isfinite(gross_floor_fraction) or not 0<=gross_floor_fraction<=1:
        raise ValueError("gross floor fraction must lie in [0,1]")
    actual=np.asarray(actual_fill,dtype=float)
    if (actual.shape!=q.shape or not np.isfinite(actual).all()
            or (actual*sign<-_TOL).any() or (np.abs(actual[sign==0])>_TOL).any()):
        raise ValueError("actual fill direction must match request")
    tc=policy.turnover_limit*nav
    actual_check=_check_fill(np.abs(actual),sign,cap,h,a,s,cash,tc,policy)
    actual_distance=target_distance(h+actual,actual_check["post_cash"],target_vec[:-1],pre_nav=nav)
    floor=gross_floor_fraction*actual_check["gross_fill"]
    linear=np.full(len(h),(policy.fee_bps+policy.half_spread_bps)/1e4)
    upper=linear.copy()
    active=cap>0
    upper[active]+=policy.impact_kappa*s[active]*np.sqrt(cap[active]/a[active])
    lower_q,lower=_distance_lp(h,sign,cap,cash,nav,target_vec,linear,upper,tc,floor,conservative=False)
    del lower_q
    q_candidate,conservative=_distance_lp(h,sign,cap,cash,nav,target_vec,linear,upper,tc,floor,conservative=True)
    if q_candidate is not None:
        certified=_check_fill(q_candidate,sign,cap,h,a,s,cash,tc,policy)
        if certified["gross_fill"]<floor-_TOL:
            raise ArithmeticError("conservative candidate missed gross floor")
        distance=target_distance(h+sign*q_candidate,certified["post_cash"],target_vec[:-1],pre_nav=nav)
        conservative.update(true_feasibility=certified,true_distance=distance)
    upper_distance=min(actual_distance["distance_dollars"],
                       conservative["true_distance"]["distance_dollars"] if q_candidate is not None else float("inf"))
    lower_distance=lower["lp_distance_dollars"]
    if lower_distance>upper_distance+_TOL:
        raise ArithmeticError("relaxed lower exceeds feasible upper target-distance witness")
    return {"gross_floor_fraction":gross_floor_fraction,"gross_floor_dollars":floor,
            "actual_fill_check":actual_check,"actual_distance":actual_distance,
            "relaxed_lower_lp":lower,"conservative_candidate":conservative,
            "lower_distance_dollars":lower_distance,"best_feasible_upper_distance_dollars":upper_distance,
            "lower_distance_over_pre_nav":lower_distance/nav,
            "upper_distance_over_pre_nav":upper_distance/nav,
            "bracket_width_dollars":max(0.,upper_distance-lower_distance),
            "actual_minus_best_feasible_distance_dollars":actual_distance["distance_dollars"]-upper_distance,
            "zero_impact_exact_lp":policy.impact_kappa==0,
            "scope":"conditional post-cost target-dollar alignment on fixed signed request"}


def run_target_distance_study(panel_root:Path) -> dict:
    """Actual fixed synthetic execution paths and conditional tracking brackets."""
    p=TARGET_DISTANCE_PROTOCOL
    policy=ExecutionPolicy(initial_cash=p["initial_cash"],participation_limit=p["participation_limit"],
                           turnover_limit=p["turnover_limit"],fee_bps=p["fee_bps"],
                           half_spread_bps=p["half_spread_bps"],impact_kappa=p["impact_kappa"],missing_mark="raise")
    panels=[]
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
                summary=aggregate_execution(result,a,policy)
                if not summary["reconciliation"]["passes"]:
                    raise ArithmeticError("actual engine ledger reconciliation failed")
                orders=[]
                for execution in plan.targets.index:
                    i=int(t.index.get_loc(execution))
                    if i<1 or t.index[i-1]!=plan.audit.at[execution,"train_end"]:
                        raise ArithmeticError("target-distance audit requires causal lag")
                    floors=[]
                    for fraction in p["gross_floor_fractions_of_actual"]:
                        q=conditional_target_distance_bounds(
                            result.requested_dollars.iloc[i],result.ending_positions.iloc[i-1],
                            a.iloc[i-1],s.iloc[i-1],e.iloc[i-1],cash=float(result.ledger.cash.iloc[i-1]),
                            nav=float(result.ledger.start_nav.iloc[i]),target=t.iloc[i-1],
                            policy=policy,actual_fill=result.filled_dollars.iloc[i],gross_floor_fraction=fraction)
                        actual=q["actual_fill_check"]
                        if (abs(actual["true_cost"]-result.ledger.total_cost.iloc[i])>_TOL
                                or abs(actual["post_cash"]-result.ledger.cash.iloc[i])>_TOL):
                            raise ArithmeticError("actual fill cost/cash differs from engine")
                        floors.append(q)
                    lower=[q["lower_distance_dollars"] for q in floors]
                    if any(b<a-_TOL for a,b in zip(lower,lower[1:])):
                        raise ArithmeticError("relaxed target optimum improved after raising gross floor")
                    orders.append({"execution":execution.isoformat(),"prior_decision":t.index[i-1].isoformat(),
                                   "floor_brackets":floors,"monotone_relaxed_lower":True})
                aggregate=[]
                for j,fraction in enumerate(p["gross_floor_fractions_of_actual"]):
                    q=[order["floor_brackets"][j] for order in orders]
                    aggregate.append({"gross_floor_fraction":fraction,
                        "conditional_lower_distance_sum":sum(z["lower_distance_dollars"] for z in q),
                        "conditional_upper_distance_sum":sum(z["best_feasible_upper_distance_dollars"] for z in q),
                        "actual_distance_sum":sum(z["actual_distance"]["distance_dollars"] for z in q),
                        "candidate_improvement_orders":sum(z["actual_minus_best_feasible_distance_dollars"]>_TOL for z in q),
                        "conservative_infeasible_orders":sum(z["conservative_candidate"]["status"]=="conservative_infeasible" for z in q)})
                cases.append({"method":method,"volume_multiplier":volume,"oos_observations":len(r)-1,
                              "scheduled_orders":len(orders),"actual_execution_summary":summary,
                              "orders":orders,"conditional_floor_aggregate":aggregate})
        panels.append({"source":source,"cases":cases})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic returns, hypothetical causal liquidity, conditional target-distance brackets; no live trading, market capacity, financial advice or policy selection",
            "limitations":"Each gross floor is relative to the actual feasible fill of that fixed order, not a deployable target. Candidate fills are never substituted or replayed. Lower LP relaxes true nonlinear impact to an expense interval, upper candidate evaluated under actual nonlinear expense. Sums condition on each scenario's own pretrade ledger path and not on a feasible alternative trajectory. Target-dollar distance is not profitability or market tracking performance."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
