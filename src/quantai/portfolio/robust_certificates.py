"""Independent finite-scenario ES certificates and deliberate outside-support shocks.

All panels and shocks are hypothetical synthetic experiments. A certified
finite ambiguity-set optimum gives no robustness guarantee outside that set.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

from quantai.portfolio._inputs import aligned_weights, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.cvar import _validate
from quantai.portfolio.robust_allocation import (
    minimax_es_weights,
    scenario_es,
    training_scenarios,
)

CERTIFICATE_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"bounds":[0.,.4],"block_len":10,"scenario_seed":42,
    "stress_fraction":.20,"bootstrap_replicates":2,"certificate_tolerance":1e-6,
    "shock_regimes":{
        "uniform": {"first":-.60,"others":-.60},
        "first_asset_crash":{"first":-.90,"others":-.10},
        "remaining_assets_crash":{"first":-.10,"others":-.90},
    },
}


def _greedy_box_min(loss_vector:np.ndarray,lo:float,hi:float) -> float:
    """Independent exact linear minimization over long-only bounded simplex."""
    w=np.full(len(loss_vector),lo)
    remaining=1-w.sum()
    for i in np.argsort(loss_vector,kind="stable"):
        add=min(hi-lo,max(0.,remaining))
        w[i]+=add
        remaining-=add
    if abs(remaining)>1e-8 or abs(w.sum()-1)>1e-8:
        raise ArithmeticError("greedy bounded-simplex witness infeasible")
    return float(w@loss_vector)


def independent_tail_dual(scenarios:dict[str,pd.DataFrame],*,alpha:float,bounds) -> dict:
    """Solve a distinct explicit tail-mixture LP for a lower-bound certificate.

    For each scenario j, mixture mass p_j >=0, sum p_j=1; tail density
    z_ji >=0, sum_i z_ji=p_j, z_ji <= p_j/((1-alpha)*n_j). Then
    g=-sum_ji z_ji r_ji is a valid expected loss vector under the ambiguity set.
    For every feasible portfolio the worst scenario ES >= g'w; minimizing
    g'w over the box simplex yields a lower bound on the minimax optimum.
    The LP chooses p,z maximizing that lower bound via the exact box-simplex
    dual with free lambda and nonnegative upper-bound slacks.
    """
    if not scenarios:
        raise ValueError("nonempty scenario family required")
    first=finite_returns(next(iter(scenarios.values())))
    n=len(first.columns)
    lo,hi=_validate(alpha,bounds,n)
    if lo<0:
        raise ValueError("long-only bounds required")
    arrays=[]
    for frame in scenarios.values():
        x=finite_returns(frame)
        if not x.columns.equals(first.columns) or (x.to_numpy()<-1).any():
            raise ValueError("invalid aligned scenario returns")
        arrays.append(x.to_numpy())
    jn=len(arrays)
    counts=[len(a) for a in arrays]
    total=sum(counts)
    # Variables: p_j, z_ji, free lambda, nonnegative upper slacks s_i.
    lam=jn+total
    sl=lam+1
    dim=sl+n
    A=lil_matrix((total+n,dim),dtype=float)
    E=lil_matrix((jn+1,dim),dtype=float)
    E[0,:jn]=1.
    rhs=np.r_[1.,np.zeros(jn)]
    c=np.zeros(dim)
    c[lam]=-(1-n*lo)
    c[sl:]=hi-lo
    names=list(scenarios)
    rays=[]
    cursor=jn
    row=0
    for j,a in enumerate(arrays):
        k=len(a)
        z=slice(cursor,cursor+k)
        rays.append(z)
        E[j+1,j]=-1.
        E[j+1,z]=1.
        A[row:row+k,j]=-1./((1-alpha)*k)
        for i in range(k):
            A[row+i,cursor+i]=1.
        # lambda - s_i <= g_i = -sum z*r
        A[total:,z]=a.T
        c[z]=lo*a.sum(axis=1)
        cursor+=k
        row+=k
    for i in range(n):
        A[total+i,lam]=1.
        A[total+i,sl+i]=-1.
    A=A.tocsr()
    E=E.tocsr()
    limits=[(0.,None)]*(jn+total)+[(None,None)]+[(0.,None)]*n
    res=linprog(c,A_ub=A,b_ub=np.zeros(total+n),A_eq=E,b_eq=rhs,bounds=limits,method="highs")
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise ValueError("independent tail dual solve failed")
    mix=res.x[:jn]
    g=np.zeros(n)
    mass_error=0.
    cap_error=0.
    for j,(a,z) in enumerate(zip(arrays,rays,strict=True)):
        q=res.x[z]
        g-=q@a
        mass_error=max(mass_error,abs(float(q.sum()-mix[j])))
        cap_error=max(cap_error,max(0.,float((q-mix[j]/((1-alpha)*len(a))).max())))
    lower_bound=_greedy_box_min(g,lo,hi)
    algebraic_bound=float(-res.fun)
    errors={"mixture_sum_error":abs(float(mix.sum())-1),"tail_mass_error":mass_error,
            "tail_cap_violation":cap_error,"min_nonnegative_violation":max(0.,float(-res.x[:lam].min()),float(-res.x[sl:].min())),
            "linear_inequality_violation":max(0.,float((A@res.x).max())),
            "linear_equality_error":float(np.abs(E@res.x-rhs).max()),
            "greedy_dual_objective_error":abs(lower_bound-algebraic_bound)}
    if max(errors.values())>CERTIFICATE_PROTOCOL["certificate_tolerance"]:
        raise ArithmeticError("independent tail dual certificate infeasible")
    return {"solver":"independently assembled scipy HiGHS tail-mixture LP",
            "mixture_mass":dict(zip(names,map(float,mix),strict=True)),
            "loss_vector":dict(zip(first.columns,map(float,g),strict=True)),
            "dual_lower_bound":lower_bound,"lp_objective":algebraic_bound,"max_residuals":errors}


def certified_minimax(scenarios:dict[str,pd.DataFrame],*,alpha:float,bounds) -> tuple[pd.Series,dict]:
    """Existing primal independent empirical ES and separately assembled dual bound."""
    w,primal=minimax_es_weights(scenarios,alpha=alpha,bounds=bounds)
    dual=independent_tail_dual(scenarios,alpha=alpha,bounds=bounds)
    gap=primal["independent_worst_es"]-dual["dual_lower_bound"]
    if abs(gap)>CERTIFICATE_PROTOCOL["certificate_tolerance"]:
        raise ArithmeticError("finite ambiguity set primal-dual gap exceeds tolerance")
    return w,{"primal":primal,"dual":dual,"primal_dual_gap":gap,
              "scope":"optimal only over the specified finite scenario family and box simplex"}


def fixed_shocks(assets:pd.Index) -> pd.DataFrame:
    """Predeclared simple return shock vectors; not learned from training or OOS."""
    if len(assets)<2 or not assets.is_unique:
        raise ValueError("stress shocks require distinct multiple assets")
    return pd.DataFrame([[s["first"]]+[s["others"]]*(len(assets)-1)
                         for s in CERTIFICATE_PROTOCOL["shock_regimes"].values()],
                        index=list(CERTIFICATE_PROTOCOL["shock_regimes"]),columns=assets)


def outside_support_diagnostics(training:pd.DataFrame,shocks:pd.DataFrame) -> dict:
    """Coordinate-envelope violation proves an observation is outside convex hull.

    Passing coordinate bounds does NOT prove convex-hull membership. Shock
    vectors are separate from realized OOS observations and probabilities.
    """
    x=finite_returns(training)
    if not shocks.columns.equals(x.columns) or not shocks.index.is_unique:
        raise ValueError("shock assets and scenario names must align")
    a=shocks.to_numpy(dtype=float)
    if not np.isfinite(a).all() or (a<-1).any():
        raise ValueError("invalid hypothetical simple-return shocks")
    lo=x.min().to_numpy()
    hi=x.max().to_numpy()
    rows=[]
    for label,row in zip(shocks.index,a,strict=True):
        below=row<lo
        above=row>hi
        rows.append({"shock":str(label),"outside_convex_hull_proven":bool((below|above).any()),
                     "below_training_min_assets":int(below.sum()),"above_training_max_assets":int(above.sum()),
                     "max_coordinate_violation":float(np.maximum(np.maximum(lo-row,row-hi),0).max())})
    return {"coordinate_witnesses":rows,"note":"sufficient outside-hull witness, not a membership test for points inside coordinate envelope"}


def stress_loss_comparison(classical:pd.Series,robust:pd.Series,training:pd.DataFrame,
                           shocks:pd.DataFrame,*,alpha:float) -> list[dict]:
    """Fixed-target hypothetical shock losses vs observed training loss/support.

    Signed loss fraction = -w'r. Neither the envelope nor the empirical tail
    objective bounds arbitrary external shocks.
    """
    x=finite_returns(training)
    a=aligned_weights(classical,x.columns)
    b=aligned_weights(robust,x.columns)
    if not shocks.columns.equals(x.columns):
        raise ValueError("shock assets differ")
    historical={"classical":float((-x.to_numpy()@a).max()),
                "robust":float((-x.to_numpy()@b).max())}
    history_es={k:scenario_es(w,{"history":x},alpha=alpha)["history"]
                for k,w in (("classical",classical),("robust",robust))}
    rows=[]
    for name,s in shocks.iterrows():
        la=float(-s.to_numpy()@a)
        lb=float(-s.to_numpy()@b)
        rows.append({"shock":str(name),"classical_loss":la,"robust_loss":lb,
                     "robust_minus_classical_loss":lb-la,
                     "classical_excess_over_training_max":la-historical["classical"],
                     "robust_excess_over_training_max":lb-historical["robust"],
                     "classical_historical_es":history_es["classical"],"robust_historical_es":history_es["robust"]})
    return rows


def run_outside_support_study(panel_root:Path) -> dict:
    """Same 3 pinned panels and four prior windows, no OOS policy selection."""
    p=CERTIFICATE_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        shocks=fixed_shocks(x.columns)
        rows=[]
        realized_oos={"classical":[],"robust":[]}
        stress_deltas={s:[] for s in shocks.index}
        for j,i in enumerate(range(p["lookback"],len(x),p["rebalance_every"])):
            train=x.iloc[i-p["lookback"]:i]
            heldout=x.iloc[i:i+p["rebalance_every"]]
            sc=training_scenarios(train,block_len=p["block_len"],seed=p["scenario_seed"]+j,
                                  stress_fraction=p["stress_fraction"],bootstrap_replicates=p["bootstrap_replicates"])
            classical,c_cert=certified_minimax({"historical":sc["historical"]},alpha=p["alpha"],bounds=tuple(p["bounds"]))
            robust,r_cert=certified_minimax(sc,alpha=p["alpha"],bounds=tuple(p["bounds"]))
            worst_classical=max(scenario_es(classical,sc,alpha=p["alpha"]).values())
            worst_robust=max(scenario_es(robust,sc,alpha=p["alpha"]).values())
            if worst_classical-worst_robust<-p["certificate_tolerance"]:
                raise ArithmeticError("robust primal objective failed comparable candidate witness")
            support=outside_support_diagnostics(train,shocks)
            stress=stress_loss_comparison(classical,robust,train,shocks,alpha=p["alpha"])
            for r in stress:
                stress_deltas[r["shock"]].append(r["robust_minus_classical_loss"])
                r["classical_shock_minus_worst_family_es"]=r["classical_loss"]-worst_classical
                r["robust_shock_minus_worst_family_es"]=r["robust_loss"]-worst_robust
            oos={}
            for label,w in (("classical",classical),("robust",robust)):
                ret=heldout.to_numpy()@w.to_numpy()
                loss=-ret
                prior_max=float((-train.to_numpy()@w.to_numpy()).max())
                realized_oos[label].extend(loss.tolist())
                oos[label]={"n":len(loss),"mean_fixed_target_loss":float(loss.mean()),"max_fixed_target_loss":float(loss.max()),
                            "loss_above_training_max_count":int((loss>prior_max).sum())}
            rows.append({"first_oos":heldout.index[0].isoformat(),"last_train":train.index[-1].isoformat(),
                         "classical_certificate":c_cert,"robust_certificate":r_cert,
                         "classical_worst_training_family_es":worst_classical,
                         "robust_worst_training_family_es":worst_robust,
                         "worst_training_family_es_improvement":worst_classical-worst_robust,
                         "hypothetical_shocks":stress,"shock_support":support,"realized_oos_fixed_target":oos})
        stress_paired=[{"shock":name,"n_rebalances":len(v),"mean_robust_minus_classical_loss":float(np.mean(v)),
                        "min_difference":float(np.min(v)),"max_difference":float(np.max(v)),
                        "robust_lower_loss_rebalances":int((np.asarray(v)<-1e-12).sum()),
                        "robust_higher_loss_rebalances":int((np.asarray(v)>1e-12).sum())}
                       for name,v in stress_deltas.items()]
        d=np.asarray(realized_oos["robust"])-realized_oos["classical"]
        panels.append({"source":source,"fixed_shock_vectors":shocks.to_dict(orient="index"),
                       "rebalance_witnesses":rows,"paired_hypothetical_sensitivity":stress_paired,
                       "paired_realized_oos":{"n":len(d),"mean_robust_minus_classical_loss":float(d.mean()),
                                              "mean_absolute_difference":float(np.abs(d).mean()),
                                              "estimand":"fixed target one-observation losses; not drifted/frictional holdings"}})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic observations and separately stipulated hypothetical shocks; no winner selection or investment advice",
            "limits":"Primal-dual certificates verify numerical finite training ambiguity-set optimality only. Deliberately external shocks are never fitted or added to training, carry no estimated probability, and are not realized OOS returns. Coordinate envelope violations establish outside hull, not market plausibility. Paired stress summaries across scheduled rebalances are descriptive, dependent and not significance tests."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
