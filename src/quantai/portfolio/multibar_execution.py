"""Static conditional multi-bar funding brackets and causal target refresh.

Static-dollar horizon bounds use predeclared hypothetical capacities without
marks; they are not implementable forecasts of future market liquidity.
Repeated weight targets are fresh causal requests, not a carried fixed order.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog

from quantai.backtest.execution import ExecutionPolicy, simulate_execution
from quantai.backtest.execution_study import aggregate_execution
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import allocation_plan
from quantai.portfolio.allocator_execution import bridge_execution_inputs
from quantai.portfolio.fillability_bounds import _inputs, _true_cost
from quantai.portfolio.target_distance_bounds import target_distance

MULTIBAR_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "bounds":[0.,.4],"policies":["equal_weight","inverse_volatility"],
    "refresh_bars":[1,3,5],"tracking_threshold_over_pre_nav":.02,
    "initial_cash":1_000_000.,"hypothetical_adv":250_000.,
    "participation_limit":.10,"turnover_limit":1.,"fee_bps":1.,
    "half_spread_bps":2.,"impact_kappa":.10,"sigma_floor":.001,
    "static_volume_multipliers":[1.,.5,1.,.5,1.],"static_report_horizons":[1,3,5],
}
_TOL=1e-6


def _static_lp(cap,total_cap,sign,cost,cash,turnover_caps):
    """LP with same-direction fills and cumulative prefix cash constraints."""
    bars,n=cap.shape
    rows=[]
    rhs=[]
    for j in range(n):
        coeff=np.zeros((bars,n))
        coeff[:,j]=1.
        rows.append(coeff.ravel())
        rhs.append(total_cap[j])
    for i in range(bars):
        coeff=np.zeros((bars,n))
        coeff[i]=1.
        rows.append(coeff.ravel())
        rhs.append(turnover_caps[i])
        funding=np.zeros((bars,n))
        funding[:i+1]=sign+cost[:i+1]
        rows.append(funding.ravel())
        rhs.append(cash)
    A=np.asarray(rows)
    b=np.asarray(rhs)
    res=linprog(-np.ones(bars*n),A_ub=A,b_ub=b,bounds=[(0.,float(v)) for v in cap.ravel()],method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError("static horizon fill LP failed")
    magnitude=res.x.reshape(bars,n)
    error=max(0.,float((A@res.x-b).max()),float((-magnitude).max()),float((magnitude-cap).max()),
              abs(float(res.fun+magnitude.sum())))
    if error>_TOL:
        raise ArithmeticError("static horizon LP witness failed")
    return magnitude,error


def static_horizon_bounds(request,positions,adv_schedule,sigma_schedule,eligible_schedule,*,
                          cash:float,nav:float,turnover_caps,policy:ExecutionPolicy) -> dict:
    """Gross-fill bounds for each prefix of fixed no-mark-change dollar order.

    True nonlinear impact >=0; dropping it yields relaxed upper. For each
    bar and asset, q<=cap implies impact <= k*sigma*sqrt(cap/ADV)*q, giving
    conservative linear cash constraints and independently verified true
    feasible candidate. Cash prefixes prevent spending future sale proceeds.
    """
    request=np.asarray(request,dtype=float)
    a=np.asarray(adv_schedule,dtype=float)
    s=np.asarray(sigma_schedule,dtype=float)
    e=np.asarray(eligible_schedule)
    turnover=np.asarray(turnover_caps,dtype=float)
    if (a.ndim!=2 or not len(a) or s.shape!=a.shape or e.shape!=a.shape or
            a.shape[1:]!=request.shape or len(a)>30 or turnover.shape!=(len(a),)
            or not np.isfinite(turnover).all() or (turnover<0).any()):
        raise ValueError("bounded aligned static liquidity schedules and turnover caps required")
    caps=[]
    for i in range(len(a)):
        q,h,_,_,sign,cap,cash0=_inputs(request,positions,a[i],s[i],e[i],cash,nav,policy)
        caps.append(cap)
    cap=np.asarray(caps)
    total_cap=np.where(sign<0,np.minimum(np.abs(q),h),np.abs(q))
    linear=np.full(cap.shape,(policy.fee_bps+policy.half_spread_bps)/1e4)
    conservative=linear.copy()
    positive=cap>0
    conservative[positive]+=policy.impact_kappa*s[positive]*np.sqrt(cap[positive]/a[positive])
    requested=float(np.abs(q).sum())
    rows=[]
    for horizon in range(1,len(a)+1):
        upper,upper_error=_static_lp(cap[:horizon],total_cap,sign,linear[:horizon],cash0,turnover[:horizon])
        lower,lower_error=_static_lp(cap[:horizon],total_cap,sign,conservative[:horizon],cash0,turnover[:horizon])
        true_cash=cash0
        true_pos=h.copy()
        prefix_cash=[]
        prefix_gross=[]
        errors=[]
        total_cost=0.
        for i,magnitude in enumerate(lower):
            c=_true_cost(magnitude,a[i],s[i],policy)
            true_cash-=float(sign@magnitude)+c
            true_pos+=sign*magnitude
            total_cost+=c
            errors.append(max(0.,-true_cash,float((-true_pos).max()),
                              float(magnitude.sum()-turnover[i]),float((magnitude-cap[i]).max())))
            prefix_cash.append(float(true_cash))
            prefix_gross.append(float(magnitude.sum()))
        error=max(errors+[max(0.,float((lower.sum(axis=0)-total_cap).max()))])
        lower_sum=float(lower.sum())
        upper_sum=float(upper.sum())
        if error>_TOL or lower_sum>upper_sum+_TOL or upper_sum>requested+_TOL:
            raise ArithmeticError("static nonlinear feasibility or bracket failed")
        rows.append({"horizon_bars":horizon,"relaxed_upper_gross":upper_sum,
                     "conservative_true_feasible_gross":lower_sum,"bound_width":max(0.,upper_sum-lower_sum),
                     "upper_completion_not_ruled_out":upper_sum>=requested-_TOL,
                     "lower_complete_witness":lower_sum>=requested-_TOL,
                     "lower_prefix_cash":prefix_cash,"lower_per_bar_gross":prefix_gross,
                     "lower_total_true_cost":total_cost,
                     "max_nonlinear_feasibility_residual":error,
                     "upper_lp_primal_residual":upper_error,"lower_lp_primal_residual":lower_error})
    if any(v["relaxed_upper_gross"]<u["relaxed_upper_gross"]-_TOL
           or v["conservative_true_feasible_gross"]<u["conservative_true_feasible_gross"]-_TOL
           for u,v in zip(rows,rows[1:])):
        raise ArithmeticError("longer static horizon decreased attainable gross")
    possible=next((r["horizon_bars"] for r in rows if r["upper_completion_not_ruled_out"]),None)
    proven=next((r["horizon_bars"] for r in rows if r["lower_complete_witness"]),None)
    return {"requested_gross":requested,"horizons":rows,
            "earliest_completion_not_ruled_out":possible,"earliest_feasible_complete_witness":proven,
            "completion_not_ruled_out_censored":possible is None,"complete_witness_censored":proven is None,
            "scope":"fixed static no-return dollar order; capacity schedule hypothetical, upper not evidence of attainability"}


def repeated_targets(targets:pd.DataFrame,refresh_bars:int) -> pd.DataFrame:
    """Repeat weight targets for fixed next decisions; no reoptimization.

    Repeated rows generate fresh target-vs-current-position requests. The
    execution engine still applies one-observation lag. Do not overlap a
    subsequent original target or extend beyond the last possible fill.
    """
    if type(refresh_bars) is not int or refresh_bars<1:
        raise ValueError("positive fixed refresh cadence required")
    if not targets.index.is_unique or not targets.index.is_monotonic_increasing:
        raise ValueError("ordered unique target clock required")
    active=targets.notna().any(axis=1).to_numpy()
    if targets[active].isna().any().any():
        raise ValueError("original targets must be fully specified")
    ids=np.flatnonzero(active)
    out=targets.copy()
    for j,i in enumerate(ids):
        stop=min(i+refresh_bars,ids[j+1] if j+1<len(ids) else len(out)-1)
        for k in range(i+1,stop):
            out.iloc[k]=targets.iloc[i]
    return out


def refresh_episode_tracking(result,plan,targets:pd.DataFrame,*,refresh_bars:int,threshold:float) -> list[dict]:
    """Track immediate post-fill target distance and final closing drift."""
    out=[]
    ledger=result.ledger
    starts=[int(targets.index.get_loc(d)) for d in plan.targets.index]
    for j,i in enumerate(starts):
        target=plan.targets.iloc[j].to_numpy()
        next_i=starts[j+1] if j+1<len(starts) else len(ledger)
        attempts=[]
        for k in range(i,min(i+refresh_bars,next_i,len(ledger))):
            holdings=result.ending_positions.iloc[k-1].to_numpy()+result.filled_dollars.iloc[k].to_numpy()
            cash=float(ledger.cash.iloc[k])
            distance=target_distance(holdings,cash,target,pre_nav=float(ledger.start_nav.iloc[k]))
            attempts.append({"observation":ledger.index[k].isoformat(),"decision":targets.index[k-1].isoformat(),
                             "distance_over_pre_nav":distance["distance_over_pre_nav"],
                             "gross_fill":float(ledger.filled_notional.iloc[k]),
                             "transaction_cost":float(ledger.total_cost.iloc[k])})
        first=next((k+1 for k,a in enumerate(attempts) if a["distance_over_pre_nav"]<=threshold),None)
        last=next_i-1
        drift=target_distance(result.ending_positions.iloc[last].to_numpy(),float(ledger.cash.iloc[last]),
                              target,pre_nav=float(ledger.end_nav.iloc[last]))
        out.append({"target_execution":ledger.index[i].isoformat(),"attempts":attempts,
                    "first_attempt_within_threshold":first,"threshold_not_reached_censored":first is None,
                    "last_refresh_distance":attempts[-1]["distance_over_pre_nav"],
                    "closing_drift_date":ledger.index[last].isoformat(),"closing_distance_over_closing_nav":drift["distance_over_pre_nav"]})
    return out


def run_multibar_study(panel_root:Path) -> dict:
    """Causal refresh grid plus independent static initial-order horizons."""
    p=MULTIBAR_PROTOCOL
    policy=ExecutionPolicy(initial_cash=p["initial_cash"],participation_limit=p["participation_limit"],
                           turnover_limit=p["turnover_limit"],fee_bps=p["fee_bps"],
                           half_spread_bps=p["half_spread_bps"],impact_kappa=p["impact_kappa"],missing_mark="raise")
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        cases=[]
        static=[]
        for method in p["policies"]:
            plan=allocation_plan(x,lookback=p["lookback"],rebalance_every=p["rebalance_every"],
                                 method=method,bounds=tuple(p["bounds"]))
            base,r,a,s,e=bridge_execution_inputs(x,plan,adv_notional=p["hypothetical_adv"],
                                                sigma_lookback=p["lookback"],sigma_floor=p["sigma_floor"])
            for refresh in p["refresh_bars"]:
                t=repeated_targets(base,refresh)
                result=simulate_execution(t,r,a,s,e,policy)
                aggregate=aggregate_execution(result,a,policy)
                if not aggregate["reconciliation"]["passes"]:
                    raise ArithmeticError("actual repeated-target ledger failed reconciliation")
                episodes=refresh_episode_tracking(result,plan,t,refresh_bars=refresh,threshold=p["tracking_threshold_over_pre_nav"])
                cases.append({"method":method,"refresh_bars":refresh,"oos_observations":len(r)-1,
                              "scheduled_targets":len(plan.targets),"actual_attempts":sum(len(q["attempts"]) for q in episodes),
                              "threshold_reached_episodes":sum(not q["threshold_not_reached_censored"] for q in episodes),
                              "engine_summary":aggregate,"episodes":episodes})
                if refresh==1:
                    for execution in plan.targets.index:
                        i=int(t.index.get_loc(execution))
                        # Fixed hypothetical future schedule derived only from original prior ADV/sigma.
                        multipliers=np.array(p["static_volume_multipliers"])
                        adv=multipliers[:,None]*a.iloc[i-1].to_numpy()[None,:]
                        sigma=np.tile(s.iloc[i-1].to_numpy(),(len(multipliers),1))
                        eligible=np.tile(e.iloc[i-1].to_numpy(),(len(multipliers),1))
                        pre_nav=float(result.ledger.start_nav.iloc[i])
                        b=static_horizon_bounds(result.requested_dollars.iloc[i],result.ending_positions.iloc[i-1],
                                                adv,sigma,eligible,cash=float(result.ledger.cash.iloc[i-1]),nav=pre_nav,
                                                turnover_caps=np.full(len(multipliers),policy.turnover_limit*pre_nav),policy=policy)
                        # Static first bar is the actual one-bar request/caps, so actual gross must be below upper.
                        actual=float(result.ledger.filled_notional.iloc[i])
                        if actual>b["horizons"][0]["relaxed_upper_gross"]+_TOL:
                            raise ArithmeticError("one-bar actual gross exceeds static relaxed upper")
                        static.append({"method":method,"original_execution":execution.isoformat(),
                                       "prior_liquidity_date":t.index[i-1].isoformat(),"one_bar_actual_gross":actual,
                                       "static_order":b})
        panels.append({"source":source,"refresh_cases":cases,"static_order_witnesses":static})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic observations and stipulated liquidity/fees only; no real trading, recommendation, or optimal refresh cadence selected",
            "limitations":"Static fixed-dollar brackets assume no mark changes, fixed initial reference turnover dollars and stated future hypothetical capacity; future sale proceeds cannot fund earlier buys. Static candidates are not executed. Dynamic repeated weight targets recalculate orders from actual marked holdings, so not a carry of original dollar order. Threshold is illustrative target tracking, not order completion or market performance."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
