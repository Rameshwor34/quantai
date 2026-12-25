"""Finite scenario-tree static and nested expected shortfall.

Nested conditional ES respects statewise risk ordering by monotonicity of root
ES. Static terminal ES need not respect that ordering. Synthetic empirical
trees use coarse observable first-period states, not estimated transitions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, confidence, finite_returns
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.cvar import equal_weight_weights
from quantai.portfolio.robust_allocation import minimax_es_weights
from quantai.validate.inputs import finite_vector

NESTED_TAIL_PROTOCOL={
    "bounded_last_observations":240,"training_observations":120,
    "target_training_alpha":.95,"bounds":[0.,.4],
    "policies":["equal_weight","historical_min_es"],
    "terminal_pair_length":2,"risk_alphas":[.8,.9],
    "observable_state_rules":["first_return_nonpositive","first_return_below_prior_median"],
    "root_probability_modes":["empirical","equal","tilt_lower_first_return"],
    "tilt_lower_state_probability":.75,
}


def weighted_loss_tail(losses,probabilities,*,alpha:float) -> dict:
    """Inverse discrete CDF VaR and exact fractional upper probability integral.

    Zero-mass atoms contribute neither quantile nor ES. Probabilities must be
    finite, nonnegative and sum to one; tiny normalization roundoff is handled.
    Signed losses and gains are retained.
    """
    confidence(alpha)
    loss=finite_vector(losses,"losses")
    prob=finite_vector(probabilities,"probabilities")
    if (not len(loss) or loss.shape!=prob.shape or (prob<0).any()
            or not np.isclose(prob.sum(),1.,rtol=0,atol=1e-10)):
        raise ValueError("finite matching nonnegative probabilities summing to one required")
    positive=prob>0
    loss_vector=loss[positive]
    p=prob[positive]/prob[positive].sum()
    order=np.argsort(loss_vector,kind="stable")
    loss_vector,p=loss_vector[order],p[order]
    cdf=np.cumsum(p)
    # Inverse empirical CDF in the supplied floating probability representation.
    rank=min(len(loss_vector)-1,int(np.searchsorted(cdf,alpha,side="left")))
    var=float(loss_vector[rank])
    remaining=1-alpha
    total=0.
    for value,mass in zip(loss_vector[::-1],p[::-1],strict=True):
        take=min(float(mass),max(remaining,0.))
        total+=take*value
        remaining-=take
        if remaining<=0:
            break
    if remaining>1e-10:
        raise ArithmeticError("upper-tail probability truncated")
    return {"signed_var":var,"signed_es":float(total/(1-alpha)),
            "positive_probability_atoms":len(loss_vector),"zero_probability_atoms":int((~positive).sum())}


def scenario_tree_risk(losses,states,*,alpha:float,root_probabilities:dict[str,float]|None=None) -> dict:
    """Nested conditional ES and static terminal ES under the SAME tree weights.

    Within each observed branch terminal scenarios are equally likely. Root
    weights are either empirical counts or explicitly stipulated; changing
    root weights does not change conditional branch outcome distributions.
    """
    confidence(alpha)
    loss_vector=finite_vector(losses,"terminal losses")
    state=np.asarray(states,dtype=object)
    if (state.ndim!=1 or state.shape!=loss_vector.shape or not len(loss_vector)
            or any(not isinstance(v,str) or not v for v in state)):
        raise ValueError("each terminal loss requires a nonempty observed state label")
    labels=list(dict.fromkeys(state))
    counts={name:int((state==name).sum()) for name in labels}
    if root_probabilities is None:
        root={name:count/len(loss_vector) for name,count in counts.items()}
    else:
        if set(root_probabilities)!=set(labels):
            raise ValueError("root probabilities must match observed positive-size branches exactly")
        root={name:float(root_probabilities[name]) for name in labels}
        if not np.isfinite(list(root.values())).all() or min(root.values())<0 or not np.isclose(sum(root.values()),1.,rtol=0,atol=1e-10):
            raise ValueError("root probabilities must be finite, nonnegative and sum to one")
    branch_losses=[]
    terminal_prob=np.zeros(len(loss_vector))
    branches=[]
    for name in labels:
        mask=state==name
        n=counts[name]
        risk=weighted_loss_tail(loss_vector[mask],np.full(n,1/n),alpha=alpha)
        terminal_prob[mask]=root[name]/n
        branch_losses.append(risk["signed_es"])
        branches.append({"state":name,"n_terminal_atoms":n,"root_probability":root[name],
                         "conditional_signed_var":risk["signed_var"],
                         "conditional_signed_es":risk["signed_es"],
                         "conditional_tail_expected_atom_mass":n*(1-alpha)})
    nested=weighted_loss_tail(branch_losses,list(root.values()),alpha=alpha)
    static=weighted_loss_tail(loss_vector,terminal_prob,alpha=alpha)
    # Independent root expectation and weighted tail decomposition checks.
    root_mean=float(np.dot(branch_losses,list(root.values())))
    if nested["signed_es"]<root_mean-1e-10 or nested["signed_es"]>max(branch_losses)+1e-10:
        raise ArithmeticError("root tail ES outside mean/max branch-risk bounds")
    return {"n_terminal_atoms":len(loss_vector),"alpha":alpha,"branches":branches,
            "root_expected_conditional_es":root_mean,
            "nested_root_var":nested["signed_var"],"nested_root_es":nested["signed_es"],
            "static_terminal_var":static["signed_var"],"static_terminal_es":static["signed_es"],
            "nested_minus_static_es":nested["signed_es"]-static["signed_es"],
            "terminal_probability_sum":float(terminal_prob.sum()),
            "scope":"same finite root and within-branch measure; no general nested/static ordering claim"}


def time_consistency_counterexample() -> dict:
    """Constructed statewise ordering reversal of static, not nested, ES."""
    state=["first","first","second","second"]
    a=scenario_tree_risk([10.,10.,0.,0.],state,alpha=.5)
    b=scenario_tree_risk([11.,0.,1.,0.],state,alpha=.5)
    condwise=all(x["conditional_signed_es"]<=y["conditional_signed_es"]
                 for x,y in zip(a["branches"],b["branches"],strict=True))
    if not (condwise and a["static_terminal_es"]>b["static_terminal_es"]
            and a["nested_root_es"]<=b["nested_root_es"]):
        raise ArithmeticError("analytic time-consistency witness failed")
    return {"alpha":.5,"a":a,"b":b,"statewise_a_no_riskier":condwise,
            "static_reverses_statewise_order":True,"nested_respects_statewise_order":True,
            "scope":"constructed loss-unit counterexample, not a market strategy or general performance ranking"}


def paired_terminal_losses(heldout:pd.DataFrame,weights:pd.Series,*,state_threshold:float) -> tuple[np.ndarray,np.ndarray]:
    """Nonoverlapping pairs, hypothetical fixed-weight daily return stream.

    Terminal loss = 1-(1+r1)*(1+r2). This is a fixed-target arithmetic
    illustration rather than drifted buy-and-hold/transactional replay.
    State label is available after the first observation only.
    """
    x=finite_returns(heldout,min_rows=2)
    w=aligned_weights(weights,x.columns)
    if len(x)%2 or (w<0).any() or (x.to_numpy()<-1).any() or not np.isfinite(state_threshold):
        raise ValueError("even complete heldout length, valid long-only simple returns and finite threshold required")
    r=(x.to_numpy()@w).reshape(-1,2)
    state=np.where(r[:,0]<=state_threshold,"lower_first","upper_first")
    loss=1-(1+r[:,0])*(1+r[:,1])
    if not np.isfinite(loss).all():
        raise ValueError("nonfinite compounded pair losses")
    return loss,state


def probability_sensitivity(loss,state,*,alpha:float,tilt:float=.75) -> list[dict]:
    """Same terminal branch outcomes under empirical/equal/lower-first tilt."""
    if not np.isfinite(tilt) or not 0<tilt<1:
        raise ValueError("fixed tilt must be in (0,1)")
    labels=set(state)
    rows=[{"mode":"empirical","status":"computed","risk":scenario_tree_risk(loss,state,alpha=alpha)}]
    if labels!={"lower_first","upper_first"}:
        for name in ("equal","tilt_lower_first_return"):
            rows.append({"mode":name,"status":"unsupported_empty_branch","risk":None})
        return rows
    for name,prob in (("equal",.5),("tilt_lower_first_return",tilt)):
        risk=scenario_tree_risk(loss,state,alpha=alpha,root_probabilities={"lower_first":prob,"upper_first":1-prob})
        rows.append({"mode":name,"status":"computed","risk":risk})
    return rows


def run_nested_tail_study(panel_root:Path) -> dict:
    """Fixed retrospective synthetic terminal-loss and coarse-filtration study."""
    p=NESTED_TAIL_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        train=x.iloc[:p["training_observations"]]
        held=x.iloc[p["training_observations"]:]
        equal=equal_weight_weights(train,tuple(p["bounds"]))
        classical,_=minimax_es_weights({"historical":train},alpha=p["target_training_alpha"],bounds=tuple(p["bounds"]))
        rows=[]
        for policy,w in (("equal_weight",equal),("historical_min_es",classical)):
            prior=train.to_numpy()@w.to_numpy()
            for rule,threshold in (("first_return_nonpositive",0.),("first_return_below_prior_median",float(np.median(prior)))):
                loss,state=paired_terminal_losses(held,w,state_threshold=threshold)
                for alpha in p["risk_alphas"]:
                    risks=probability_sensitivity(loss,state,alpha=alpha,tilt=p["tilt_lower_state_probability"])
                    rows.append({"policy":policy,"alpha":alpha,"state_rule":rule,
                                 "state_threshold":threshold,"n_nonoverlapping_pairs":len(loss),"weights":w.to_dict(),
                                 "root_probability_sensitivity":risks})
        panels.append({"source":source,"train_start":train.index[0].isoformat(),"train_end":train.index[-1].isoformat(),
                       "heldout_start":held.index[0].isoformat(),"heldout_end":held.index[-1].isoformat(),"rows":rows})
    report={"version":"1.0.0","protocol":p,"counterexample":time_consistency_counterexample(),"panels":panels,
            "scope":"pinned synthetic retrospective fixed-target pairs and stipulated root probability sensitivity; no adaptive trading, investment advice, or market forecast",
            "limitations":"Nested ES here is conditional terminal-loss ES in a finite COARSE first-observation filtration, then root ES of branch risks. Empirical branch frequencies are observed hindsight, not transition probabilities. Reweighted roots keep original conditional outcomes and are hypothetical, not estimated; empty branches unsupported. Small conditional tail mass, nonoverlapping pairs still dependent, no inference claim. No universal static/nested ordering or winner selection."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
