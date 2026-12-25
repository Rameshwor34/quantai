"""Finite empirical marginal dependence bounds; hypothetical research only.

For nonnegative fixed weights, expected shortfall is subadditive and positively
homogeneous. With equally weighted empirical marginal samples, the
comonotonic rank coupling attains the sum of weighted individual loss ES.
This is a conditional worst-coupling identity for fixed marginals, not a
population distribution-free, prospective or trading guarantee.
"""
from __future__ import annotations

import hashlib
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import concentration_diagnostics
from quantai.portfolio.cvar import _validate, equal_weight_weights
from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.robust_allocation import minimax_es_weights

DEPENDENCE_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,
    "alpha":.95,"bounds":[0.,.4],"permutation_replicates":4,"seed":42,
    "lower_tail_probability":.10,
    "policies":["equal_weight","historical_min_es","marginal_worst_coupling_min_es"],
    "coupling_scenarios":["observed_joint","comonotonic","alternating_rank","seeded_random_permutations"],
}


def marginal_es(returns:pd.DataFrame,*,alpha:float) -> pd.Series:
    """Signed upper-loss ES for every empirical marginal (no return clipping)."""
    x=finite_returns(returns)
    return pd.Series({c:historical_loss_tail(x[c],alpha)[1] for c in x.columns},index=x.columns)


def worst_coupling_bound(weights:pd.Series,returns:pd.DataFrame,*,alpha:float) -> float:
    """Sum weighted marginal loss ES; exact attainable worst over couplings."""
    x=finite_returns(returns)
    w=aligned_weights(weights,x.columns)
    if (w<0).any():
        raise ValueError("comonotonic upper guarantee here requires nonnegative weights")
    return float(w@marginal_es(x,alpha=alpha).to_numpy())


def coupling_scenarios(returns:pd.DataFrame,*,replicates:int=4,seed:int=42) -> dict[str,pd.DataFrame]:
    """Rearrange rows only, preserve every empirical marginal occurrence exactly.

    Random permutations are dependence sensitivity controls, not estimated
    independence; alternating ranks are not a universal lower bound for
    three or more assets. The ascending comonotonic return rank coupling also
    aligns all worst losses.
    """
    x=finite_returns(returns)
    if type(replicates) is not int or not 1<=replicates<=100 or type(seed) is not int or seed<0:
        raise ValueError("fixed bounded replicate count and seed required")
    a=x.to_numpy()
    sorted_a=np.sort(a,axis=0)
    alternating=sorted_a.copy()
    alternating[:,1::2]=alternating[::-1,1::2]
    result={"observed_joint":x.reset_index(drop=True),
            "comonotonic":pd.DataFrame(sorted_a,columns=x.columns),
            "alternating_rank":pd.DataFrame(alternating,columns=x.columns)}
    rng=np.random.default_rng(seed)
    for i in range(replicates):
        p=np.column_stack([rng.permutation(a[:,j]) for j in range(a.shape[1])])
        result[f"random_permutation_{i+1}"]=pd.DataFrame(p,columns=x.columns)
    for name,s in result.items():
        if not np.array_equal(np.sort(s.to_numpy(),axis=0),sorted_a):
            raise ArithmeticError(f"coupling changed marginal multiset: {name}")
    return result


def dependence_diagnostics(returns:pd.DataFrame,*,tail_probability:float=.10) -> dict:
    """Pairwise correlation and lower-tail co-occurrence, inclusive ties.

    A constant marginal may have undefined Pearson correlation; report the
    count rather than replacing with zero. Marginal tail events use <= the
    inverse-ECDF lower quantile, so ties/finite sample mass can exceed target.
    """
    x=finite_returns(returns)
    if not 0<tail_probability<1 or len(x.columns)<2:
        raise ValueError("dependence diagnostics need >=2 assets and probability in (0,1)")
    a=x.to_numpy()
    k=max(1,int(np.ceil(tail_probability*len(x))))
    thresholds=np.sort(a,axis=0)[k-1]
    tail=a<=thresholds
    corr=x.corr().to_numpy()
    pairs=list(combinations(range(a.shape[1]),2))
    correlations=[corr[i,j] for i,j in pairs if np.isfinite(corr[i,j])]
    co=[float((tail[:,i]&tail[:,j]).mean()) for i,j in pairs]
    return {"n":len(x),"n_assets":a.shape[1],
            "mean_defined_pearson_correlation":float(np.mean(correlations)) if correlations else None,
            "undefined_correlation_pairs":len(pairs)-len(correlations),
            "mean_pair_lower_tail_cooccurrence":float(np.mean(co)),
            "all_assets_lower_tail_cooccurrence":float(tail.all(axis=1).mean()),
            "marginal_tail_event_rate_mean":float(tail.mean())}


def coupling_es_report(weights:pd.Series,couplings:dict[str,pd.DataFrame],*,alpha:float,tail_probability:float=.10) -> dict:
    """Verify equality for comonotonic scenario and inequality for all others."""
    if "observed_joint" not in couplings or "comonotonic" not in couplings:
        raise ValueError("observed and comonotonic couplings required")
    base=finite_returns(couplings["observed_joint"])
    original_sorted=np.sort(base.to_numpy(),axis=0)
    bound=worst_coupling_bound(weights,base,alpha=alpha)
    w=aligned_weights(weights,base.columns)
    rows={}
    for name,x in couplings.items():
        if (not x.columns.equals(base.columns) or x.shape!=base.shape
                or not np.array_equal(np.sort(x.to_numpy(),axis=0),original_sorted)):
            raise ValueError("couplings must have identical empirical marginal multisets")
        es=historical_loss_tail(x.to_numpy()@w,alpha)[1]
        if es>bound+1e-9 or (name=="comonotonic" and abs(es-bound)>1e-9):
            raise ArithmeticError("coupling ES violates subadditive bound or equality witness")
        rows[name]={"signed_es":es,"gap_to_worst":bound-es,
                    "dependence":dependence_diagnostics(x,tail_probability=tail_probability)}
    return {"worst_coupling_es":bound,"comonotonic_equality_error":rows["comonotonic"]["signed_es"]-bound,
            "observed_diversification_gap":rows["observed_joint"]["gap_to_worst"],"scenarios":rows}


def minimize_worst_marginal_es(returns:pd.DataFrame,*,alpha:float,bounds) -> tuple[pd.Series,dict]:
    """Bounded simplex linear optimum: allocate remaining mass in order of ES.

    Deterministic stable tie rule uses original asset order. Independent
    one-sided pairwise exchange check certifies there is no feasible move from
    a larger coefficient to a smaller coefficient with room.
    """
    x=finite_returns(returns)
    n=len(x.columns)
    lo,hi=_validate(alpha,bounds,n)
    if lo<0:
        raise ValueError("long-only bounds required")
    coefficients=marginal_es(x,alpha=alpha)
    c=coefficients.to_numpy()
    w=np.full(n,lo)
    remaining=1-w.sum()
    for i in np.argsort(c,kind="stable"):
        add=min(hi-lo,max(0.,remaining))
        w[i]+=add
        remaining-=add
    if (abs(remaining)>1e-8 or abs(w.sum()-1)>1e-8 or (w<lo-1e-9).any() or (w>hi+1e-9).any()):
        raise ArithmeticError("bounded-simplex marginal optimizer infeasible")
    possible=[c[i]-c[j] for i in range(n) for j in range(n)
              if w[i]>lo+1e-10 and w[j]<hi-1e-10]
    violation=max(0.,max(possible,default=0.))
    if violation>1e-9:
        raise ArithmeticError("marginal optimizer has improving feasible exchange")
    weights=pd.Series(w,index=x.columns,name="weight")
    return weights,{"objective_worst_coupling_es":float(w@c),"marginal_es":coefficients.to_dict(),
                    "max_improving_exchange":float(violation),"sum_error":abs(float(w.sum())-1.)}


def heldout_marginal_diagnostic(weights:pd.Series,train:pd.DataFrame,heldout:pd.DataFrame,*,alpha:float) -> dict:
    """Separate observed held-out losses and its hindsight empirical upper bound.

    The training worst-coupling ES is NOT a bound on individual future losses
    or future ES when marginals change. Exceedance count here is descriptive,
    not a VaR exceedance/calibration probability.
    """
    train=finite_returns(train)
    test=finite_returns(heldout)
    if not test.columns.equals(train.columns):
        raise ValueError("held-out assets must match training")
    w=aligned_weights(weights,train.columns)
    train_bound=worst_coupling_bound(weights,train,alpha=alpha)
    held_bound=worst_coupling_bound(weights,test,alpha=alpha)
    r=test.to_numpy()@w
    es=historical_loss_tail(r,alpha)[1]
    if es>held_bound+1e-9:
        raise ArithmeticError("held-out empirical ES exceeds hindsight same-marginal upper bound")
    return {"n":len(test),"observed_heldout_es":es,
            "training_empirical_marginal_bound":train_bound,
            "heldout_empirical_marginal_bound_hindsight":held_bound,
            "heldout_diversification_gap":held_bound-es,"bound_shift":held_bound-train_bound,
            "heldout_es_minus_training_bound":es-train_bound,
            "individual_losses_above_training_bound":int((-r>train_bound).sum()),
            "mean_fixed_target_loss":float((-r).mean()),
            "hindsight_bound_not_forecast":True}


def run_dependence_bound_study(panel_root:Path) -> dict:
    """Three pinned panels × four preceding windows × three fixed target policies."""
    p=DEPENDENCE_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        rows=[]
        for j,i in enumerate(range(p["lookback"],len(x),p["rebalance_every"])):
            train=x.iloc[i-p["lookback"]:i]
            heldout=x.iloc[i:i+p["rebalance_every"]]
            couplings=coupling_scenarios(train,replicates=p["permutation_replicates"],seed=p["seed"]+j)
            equal=equal_weight_weights(train,tuple(p["bounds"]))
            classical,c_cert=minimax_es_weights({"historical":train},alpha=p["alpha"],bounds=tuple(p["bounds"]))
            marginal,m_cert=minimize_worst_marginal_es(train,alpha=p["alpha"],bounds=tuple(p["bounds"]))
            weights={"equal_weight":equal,"historical_min_es":classical,"marginal_worst_coupling_min_es":marginal}
            records={}
            for name,w in weights.items():
                records[name]={"weights":w.to_dict(),"concentration":concentration_diagnostics(w),
                               "training_coupling":coupling_es_report(w,couplings,alpha=p["alpha"],
                                                                     tail_probability=p["lower_tail_probability"]),
                               "heldout":heldout_marginal_diagnostic(w,train,heldout,alpha=p["alpha"])}
            bound=records["marginal_worst_coupling_min_es"]["training_coupling"]["worst_coupling_es"]
            if any(bound>r["training_coupling"]["worst_coupling_es"]+1e-9 for r in records.values()):
                raise ArithmeticError("marginal optimum exceeds feasible comparator")
            rows.append({"train_start":train.index[0].isoformat(),"train_end":train.index[-1].isoformat(),
                         "heldout_start":heldout.index[0].isoformat(),"heldout_end":heldout.index[-1].isoformat(),
                         "classical_certificate":c_cert,"marginal_certificate":m_cert,"policies":records})
        paired=[]
        for reference in p["policies"][:2]:
            metrics=[]
            for row in rows:
                first=row["policies"]["marginal_worst_coupling_min_es"]
                other=row["policies"][reference]
                metrics.append([first["training_coupling"]["worst_coupling_es"]-other["training_coupling"]["worst_coupling_es"],
                                first["training_coupling"]["observed_diversification_gap"]-other["training_coupling"]["observed_diversification_gap"],
                                first["heldout"]["observed_heldout_es"]-other["heldout"]["observed_heldout_es"]])
            means=np.mean(metrics,axis=0)
            paired.append({"first":"marginal_worst_coupling_min_es","reference":reference,"n_paired_rebalances":len(rows),
                           "mean_training_worst_bound_difference":float(means[0]),
                           "mean_training_diversification_gap_difference":float(means[1]),
                           "mean_observed_heldout_es_difference":float(means[2])})
        panels.append({"source":source,"rebalances":rows,"paired_sensitivity":paired})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic observations and fixed empirical marginal recouplings; no live trading, performance or investment recommendation",
            "limitations":"Conditional exact ES bound over fixed equally weighted empirical marginals and nonnegative weights, not a population distribution-free guarantee. Changing future marginals invalidate the training bound as forecast. Random and alternating rank controls are not calibrated copulas or universal lower bounds. Held-out data never fit targets; scores and paired scenario contrasts descriptive only; no winner selected. Held-out block ES is a hindsight fixed-target diagnostic, not realized frictional portfolio performance."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
