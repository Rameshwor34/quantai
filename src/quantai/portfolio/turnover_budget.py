"""Causal drift-aware target turnover budget and self-financing research replay.

Turnover cap is half-L1 between fully invested *pre-cost target weights*.
It is not an actual trade-notional constraint or market execution guarantee.
First cash entry is disclosed separately. Synthetic research only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

from quantai.portfolio._inputs import aligned_weights, finite_returns, positive_integer
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import _execute, concentration_diagnostics
from quantai.portfolio.cvar import _validate
from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.robust_allocation import minimax_es_weights, scenario_es, training_scenarios

TURNOVER_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"bounds":[0.,.4],"target_turnover_budgets":[.10,.25,1.],
    "cost_bps":10.,"scenario_block_len":10,"scenario_seed":42,
    "stress_fraction":.20,"bootstrap_replicates":2,
}


def minimum_restoration_turnover(weights:pd.Series,*,bounds) -> dict:
    """Exact minimum half-L1 distance to a feasible long-only box simplex.

    All deficient lower-bound weights must be bought; all excess upper-bound
    weights must be sold. The greater of those aggregate requirements is the
    unavoidable one-way turnover. Clipping then distributing the remaining
    mass yields a feasible attaining witness.
    """
    w=aligned_weights(weights,weights.index)
    lo,hi=_validate(.95,bounds,len(w))
    if lo<0 or (w<0).any():
        raise ValueError("long-only full-investment weights and bounds required")
    deficits=float(np.maximum(lo-w,0).sum())
    excess=float(np.maximum(w-hi,0).sum())
    answer=max(deficits,excess)
    fixed=np.clip(w,lo,hi)
    delta=1-fixed.sum()
    if delta>0:
        for i in range(len(w)):
            add=min(hi-fixed[i],max(0.,delta))
            fixed[i]+=add
            delta-=add
    else:
        for i in range(len(w)):
            remove=min(fixed[i]-lo,max(0.,-delta))
            fixed[i]-=remove
            delta+=remove
    achieved=float(np.abs(fixed-w).sum()/2)
    if (abs(delta)>1e-8 or abs(achieved-answer)>1e-8
            or not np.isclose(fixed.sum(),1.,atol=1e-8,rtol=0)):
        raise ArithmeticError("restoration-turnover construction failed")
    return {"lower_deficits":deficits,"upper_excess":excess,"minimum_one_way_turnover":answer,
            "attaining_weights":pd.Series(fixed,index=weights.index),"attainment_error":achieved-answer}


def constrained_minimax_es(scenarios:dict[str,pd.DataFrame],previous:pd.Series,*,alpha:float=.95,
                            bounds=(0.,1.),budget:float) -> tuple[pd.Series|None,dict]:
    """Minimax signed empirical ES with explicit half-L1 target turnover cap.

    Separate nonnegative auxiliaries dominate |w_i - previous_i| and their
    sum <=2*budget. If minimum box restoration exceeds budget, return a
    declared infeasible classification rather than silently relaxing bounds.
    """
    if not scenarios or not np.isfinite(budget) or not 0<=budget<=1:
        raise ValueError("nonempty scenarios and turnover budget in [0,1] required")
    x=finite_returns(next(iter(scenarios.values())))
    assets=x.columns
    n=len(assets)
    lo,hi=_validate(alpha,bounds,n)
    prev=aligned_weights(previous,assets)
    restore=minimum_restoration_turnover(pd.Series(prev,index=assets),bounds=(lo,hi))
    required=restore["minimum_one_way_turnover"]
    if required>budget+1e-9:
        return None,{"status":"infeasible_restoration","minimum_required_turnover":required,"budget":budget}
    arrays=[]
    for frame in scenarios.values():
        a=finite_returns(frame)
        if not a.columns.equals(assets) or (a.to_numpy()<-1).any():
            raise ValueError("invalid aligned scenario assets/simple returns")
        arrays.append(a.to_numpy())
    # w[0:n], turnover deviation v[n:2n], epigraph t[2n], per-scenario z/u.
    t=2*n
    dim=t+1+sum(len(a)+1 for a in arrays)
    count=2*n+1+sum(len(a)+1 for a in arrays)
    A=lil_matrix((count,dim),dtype=float)
    rhs=np.zeros(count)
    objective=np.zeros(dim)
    objective[t]=1.
    for i in range(n):
        A[i,i]=1.
        A[i,n+i]=-1.
        rhs[i]=prev[i]
        A[n+i,i]=-1.
        A[n+i,n+i]=-1.
        rhs[n+i]=-prev[i]
    A[2*n,n:2*n]=1.
    rhs[2*n]=2*budget
    row=2*n+1
    cursor=t+1
    limits=[(lo,hi)]*n+[(0.,None)]*n+[(None,None)]
    for a in arrays:
        k=len(a)
        z=cursor
        u=cursor+1
        A[row,t]=-1.
        A[row,z]=1.
        A[row,u:u+k]=1/((1-alpha)*k)
        row+=1
        A[row:row+k,:n]=-a
        A[row:row+k,z]=-1.
        for j in range(k):
            A[row+j,u+j]=-1.
        row+=k
        cursor+=k+1
        limits += [(None,None)]+[(0.,None)]*k
    eq=np.zeros((1,dim))
    eq[0,:n]=1.
    A=A.tocsr()
    res=linprog(objective,A_ub=A,b_ub=rhs,A_eq=eq,b_eq=[1.],bounds=limits,method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError(f"turnover-constrained ES solver failure: {res.message}")
    w=pd.Series(res.x[:n],index=assets,name="weight")
    turnover=float(np.abs(w.to_numpy()-prev).sum()/2)
    risk=scenario_es(w,scenarios,alpha=alpha)
    errors={"weight_sum":abs(float(w.sum())-1.),
            "box_violation":max(0.,float(lo-w.min()),float(w.max()-hi)),
            "turnover_violation":max(0.,turnover-budget),
            "primal_inequality":max(0.,float((A@res.x-rhs).max())),
            "independent_es_error":abs(float(res.fun)-max(risk.values()))}
    if max(errors.values())>1e-6:
        raise ArithmeticError("turnover constrained solver objective or feasibility mismatch")
    return w,{"status":"optimal","budget":budget,"minimum_required_turnover":required,
              "target_one_way_turnover":turnover,"worst_scenario_signed_es":max(risk.values()),
              "max_residuals":errors}


def replay_budgeted_policy(returns:pd.DataFrame,*,budget:float,lookback:int=120,rebalance_every:int=30,
                           alpha:float=.95,bounds=(0.,.4),cost_bps:float=10.,
                           block_len:int=10,seed:int=42,stress_fraction:float=.20,
                           bootstrap_replicates:int=2) -> dict:
    """Rebalance against drifted pretrade weights using only preceding returns.

    First entry from cash uses unbudgeted finite-scenario ES target. Later
    infeasible restoration skips the order and continues actual drift;
    explicit bound-violation witness. Exact proportional full-investment
    self-financing execution computes post-cost target NAV. Dollar traded
    gross/pre-NAV is distinct from 2× target half-L1 when costs consume cash.
    """
    x=finite_returns(returns,min_rows=4)
    lookback=positive_integer(lookback,"lookback",minimum=3)
    cadence=positive_integer(rebalance_every,"rebalance cadence")
    if (len(x)<=lookback or (x.to_numpy()<-1).any() or not np.isfinite([budget,cost_bps]).all()
            or not 0<=budget<=1 or not 0<=cost_bps<10000):
        raise ValueError("invalid causal replay settings")
    lo,hi=_validate(alpha,bounds,len(x.columns))
    if lo<0:
        raise ValueError("long-only replay required")
    assets=np.zeros(len(x.columns))
    nav=1.
    costs=0.
    cost_rate=cost_bps/10000
    rows=[]
    daily=[]
    for i in range(lookback,len(x)):
        prior_nav=nav
        gross=0.
        cost=0.
        row=None
        if (i-lookback)%cadence==0:
            train=x.iloc[i-lookback:i]
            k=(i-lookback)//cadence
            sc=training_scenarios(train,block_len=block_len,seed=seed+k,
                                  stress_fraction=stress_fraction,bootstrap_replicates=bootstrap_replicates)
            if i==lookback:
                w,initial=minimax_es_weights(sc,alpha=alpha,bounds=(lo,hi))
                decision={"status":"initial_cash_entry_unbudgeted","target_one_way_turnover":None,
                          "worst_scenario_signed_es":initial["independent_worst_es"]}
                pre=None
            else:
                pre=pd.Series(assets/prior_nav,index=x.columns)
                w,decision=constrained_minimax_es(sc,pre,alpha=alpha,bounds=(lo,hi),budget=budget)
            row={"execution":x.index[i].isoformat(),"training_end":train.index[-1].isoformat(),
                 "decision":decision,
                 "pretrade_weights":pre.to_dict() if pre is not None else None,
                 "target_weights":w.to_dict() if w is not None else None}
            if w is not None:
                target=aligned_weights(w,x.columns)
                post,gross=_execute(assets,prior_nav,target,cost_rate)
                cost=gross*cost_rate
                if abs(post+cost-prior_nav)>1e-10:
                    raise ArithmeticError("cash-funded post-cost execution did not reconcile")
                assets=post*target
                row["post_cost_nav"]=post
                row["posttrade_target_weight_max_error"]=float(np.max(np.abs(assets/post-target)))
                row["target_concentration"]=concentration_diagnostics(w)
            else:
                row["post_cost_nav"]=prior_nav
                row["posttrade_target_weight_max_error"]=None
                row["target_concentration"]=None
            row["pretrade_nav"]=prior_nav
            row["gross_traded_notional"]=gross
            row["gross_traded_over_pre_nav"]=gross/prior_nav
            row["actual_half_gross_minus_target_turnover"]=(gross/(2*prior_nav)-decision["target_one_way_turnover"]
                     if decision.get("target_one_way_turnover") is not None else None)
            row["transaction_cost"]=cost
            rows.append(row)
        costs+=cost
        pnl=float(assets@x.iloc[i].to_numpy())
        assets*=1+x.iloc[i].to_numpy()
        nav=float(assets.sum())
        if not np.isfinite(nav) or nav<=0:
            raise ArithmeticError("bounded replay insolvent or nonfinite")
        identity_error=nav-prior_nav+cost-pnl
        if abs(identity_error)>1e-10:
            raise ArithmeticError("wealth ledger did not reconcile")
        closing=assets/nav
        bound_violation=max(0.,float(lo-closing.min()),float(closing.max()-hi))
        daily.append((nav,nav/prior_nav-1,gross/prior_nav,cost,bound_violation,abs(identity_error)))
    data=np.asarray(daily)
    depth=1-data[:,0]/np.maximum.accumulate(np.r_[1.,data[:,0]])[1:]
    var,es=historical_loss_tail(data[:,1],alpha)
    return {"budget":budget,"n_heldout":len(data),"evaluation_start":x.index[lookback].isoformat(),
            "evaluation_end":x.index[-1].isoformat(),"scheduled_rebalances":len(rows),
            "infeasible_skips":sum(r["decision"]["status"]=="infeasible_restoration" for r in rows),
            "executed_rebalances":sum(r["target_weights"] is not None for r in rows),
            "closing_bound_violation_bars":int((data[:,4]>1e-8).sum()),
            "max_closing_bound_violation":float(data[:,4].max()),
            "terminal_nav":nav,"total_cost":costs,"gross_turnover_sum":float(data[:,2].sum()),
            "max_drawdown_depth":float(depth.max()),"signed_net_var":var,"signed_net_es":es,
            "max_daily_wealth_identity_error":float(data[:,5].max()),"rebalances":rows}


def run_turnover_budget_study(panel_root:Path) -> dict:
    """Bounded three-panel fixed target budget grid; no winner selected."""
    p=TURNOVER_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        outcomes=[replay_budgeted_policy(x,budget=budget,lookback=p["lookback"],
                    rebalance_every=p["rebalance_every"],alpha=p["alpha"],bounds=tuple(p["bounds"]),
                    cost_bps=p["cost_bps"],block_len=p["scenario_block_len"],seed=p["scenario_seed"],
                    stress_fraction=p["stress_fraction"],bootstrap_replicates=p["bootstrap_replicates"])
                  for budget in p["target_turnover_budgets"]]
        if len({(r["evaluation_start"],r["evaluation_end"]) for r in outcomes})!=1:
            raise ArithmeticError("comparison paths differ in held-out dates")
        reference=outcomes[-1]
        comparisons=[{"budget":r["budget"],"reference_budget":reference["budget"],
                      "terminal_nav_difference":r["terminal_nav"]-reference["terminal_nav"],
                      "gross_turnover_difference":r["gross_turnover_sum"]-reference["gross_turnover_sum"],
                      "net_es_difference":r["signed_net_es"]-reference["signed_net_es"],
                      "skip_difference":r["infeasible_skips"]-reference["infeasible_skips"]}
                     for r in outcomes[:-1]]
        panels.append({"source":source,"outcomes":outcomes,"paired_descriptives":comparisons})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic evidence only; no market execution, live trading, or investment recommendation",
            "limitations":"Target turnover is half-L1 of fully invested pre-cost weights, not a dollar trade cap. Initial cash entry excluded from target budget but included in costs/gross turnover. Infeasible restoration skips rather than relaxes bounds; drift can violate boxes between executions. Finite training scenario ES is not a general robustness guarantee. Costs are hypothetical proportional friction, no market impact; no held-out winner selection."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
