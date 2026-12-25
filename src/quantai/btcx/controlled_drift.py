"""Controlled synthetic AML masking and drift witnesses, with known latent truth."""

from __future__ import annotations

from dataclasses import asdict, replace

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from quantai.btcx.data import BtcxGraph, node_degrees, node_feature_matrix
from quantai.btcx.exploratory import graph_identity
from quantai.btcx.policy_audit import (
    _arrays,
    _integer,
    fit_development_calibration,
    review_weights,
    unknown_label_bounds,
)
from quantai.btcx.policy_campaign import select_budget_threshold, threshold_weights

VERSION="latent-mask-drift-witness-v1"
SIGNALS={"stable":1.5,"weak":.25,"inverted":-1.5}
MASKS=("mcar","label_dependent","score_dependent")
SEEDS=(0,1,2)


def generate_toy(*,seed=0,nodes_per_step=60,signal="stable",mechanism="mcar"):
    """Independent RNG streams preserve latent labels, feature draws, and mask uniforms across conditions.

    Latent positive prevalence increases from .18 to .28 at step 43.
    Feature f0 has a pre-shift class separation of 3 units; post-shift separation
    is 2*SIGNALS[signal]. f1 is independent noise. Score-dependent masking uses
    sigmoid(f0), a synthetic observed-feature score, not the fitted model.
    """
    seed=_integer("seed",seed,0,2**31-1)
    n=_integer("nodes_per_step",nodes_per_step,20,100)
    if signal not in SIGNALS or mechanism not in MASKS:
        raise ValueError("unknown predeclared signal or mask")
    sy,sx,sm=np.random.SeedSequence(seed).spawn(3)
    rng_y,rng_x,rng_m=map(np.random.default_rng,(sy,sx,sm))
    step=np.repeat(np.arange(1,50),n)
    latent=(rng_y.random(len(step))<np.where(step<43,.18,.28)).astype(int)
    strength=np.where(step<43,1.5,SIGNALS[signal])
    f0=(2*latent-1)*strength+rng_x.normal(0,1,len(step))
    f1=rng_x.normal(0,1,len(step))
    if mechanism=="mcar":
        probability=np.full(len(step),.55)
    elif mechanism=="label_dependent":
        probability=np.where(latent==1,.25,.70)
    else:
        probability=.2+.7*expit(f0)
    known=rng_m.random(len(step))<probability
    observed=np.where(known,latent,-1)
    ids=np.arange(len(step),dtype=np.int64)
    # Fixed toy chain supplies causal earlier/current neighbors, not label-driven edges.
    edges=np.column_stack([ids[:-1],ids[1:]])
    graph=BtcxGraph(ids,step,np.column_stack([f0,f1]).astype(np.float32),observed,edges,
                    name=f"controlled:{signal}:{mechanism}:seed{seed}")
    return graph,latent


def topology_leakage_witness():
    """Add future edges and perturb future features; earlier causal degree stays unchanged."""
    g=BtcxGraph(np.arange(4),np.array([1,2,3,4]),np.array([[1.],[2.],[3.],[4.]],dtype=np.float32),
                np.array([0,1,-1,-1]),np.array([[0,1],[1,2]],dtype=int),name="toy-topology")
    changed=replace(g,edges=np.array([[0,1],[1,2],[0,3],[1,3]],dtype=int),
                    features=np.array([[1.],[2.],[300.],[400.]],dtype=np.float32))
    mask=g.step<=2
    causal_before=node_feature_matrix(g)[mask]
    causal_after=node_feature_matrix(changed)[mask]
    naive_before=node_degrees(g)[mask]
    naive_after=node_degrees(changed)[mask]
    return {"earlier_nodes":int(mask.sum()),"future_edges_added":2,
            "earlier_causal_features_unchanged":bool(np.array_equal(causal_before,causal_after)),
            "earlier_naive_degree_changed":bool(np.any(naive_before!=naive_after)),
            "naive_degree_total_increase":float(np.sum(naive_after-naive_before)),
            "note":"Controlled toy witness of causal feature invariance, not raw real feature provenance."}


def latent_bound_witness(observed,latent,weights):
    """Compare actual latent expected metrics with sharp missing-label assignment bounds."""
    y,w=_arrays(observed,weights)
    truth=np.asarray(latent)
    if truth.shape!=y.shape or not np.isin(truth,[0,1]).all() or not np.array_equal(y[y!=-1],truth[y!=-1]):
        raise ValueError("observed labels must agree with binary latent truth")
    bounds=unknown_label_bounds(y,w)
    tp=float(w[truth==1].sum())
    k=float(w.sum())
    positive=int(np.sum(truth==1))
    precision=tp/k if k else None
    recall=tp/positive if positive else None

    def inside(value,low,high):
        return low is not None and high is not None and low-1e-10<=value<=high+1e-10 if value is not None else None

    known_tp=float(w[y==1].sum())
    known_fp=float(w[y==0].sum())
    known_positive=int(np.sum(y==1))
    return {"n":len(y),"known_positive":known_positive,"known_negative":int(np.sum(y==0)),
            "unknown":int(np.sum(y==-1)),"latent_positive":positive,
            "expected_reviewed":k,"actual_latent_expected_true_positive":tp,
            "actual_latent_expected_precision":precision,"actual_latent_expected_recall":recall,
            "observed_known_precision_ratio":known_tp/(known_tp+known_fp) if known_tp+known_fp else None,
            "observed_known_recall":known_tp/known_positive if known_positive else None,
            "bounds":bounds,
            "precision_contained":inside(precision,bounds["expected_precision_lower"],bounds["expected_precision_upper"]),
            "recall_contained":inside(recall,bounds["expected_recall_lower"],bounds["expected_recall_upper"])}


def _policy_weights(p,t,*,budget,threshold=None):
    w=np.zeros(len(p))
    for step in np.unique(t):
        m=t==step
        w[m]=review_weights(p[m],budget) if threshold is None else threshold_weights(p[m],threshold=threshold,budget=budget)
    return w


def controlled_trial(graph,latent,*,budget=10):
    """Fit/calibrate/choose gate only on observed labels before the held-out period."""
    budget=_integer("budget",budget,1,100)
    truth=np.asarray(latent)
    if truth.shape!=graph.labels.shape or not np.isin(truth,[0,1]).all() or not np.array_equal(truth[graph.labels!=-1],graph.labels[graph.labels!=-1]):
        raise ValueError("latent/observed truth inconsistency")
    y,t=graph.labels,graph.step
    fit=(t<=20)&(y!=-1)
    cal=(t>=21)&(t<=27)
    tune=(t>=28)&(t<=34)
    test=t>=35
    if set(y[fit])!={0,1}:
        raise ValueError("toy fit needs both observed classes")
    model=make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000,random_state=0))
    x=node_feature_matrix(graph)
    model.fit(x[fit],y[fit])
    score=model.predict_proba(x)[:,1]
    calibrator=fit_development_calibration(y[cal],score[cal],t[cal],fit_end=20)
    chosen=select_budget_threshold(y[tune],calibrator.apply(score[tune]),t[tune],budget=budget)
    p,q=score[test],calibrator.apply(score[test])
    yy,truth_test,tt=y[test],truth[test],t[test]
    policies={
        "raw_rank":_policy_weights(p,tt,budget=budget),
        "calibrated_rank":_policy_weights(q,tt,budget=budget),
        "calibrated_gate":_policy_weights(q,tt,budget=budget,threshold=chosen["threshold"])
    }
    checks={}
    for name,w in policies.items():
        rows=[]
        for step in range(35,50):
            m=tt==step
            rows.append({"step":step,**latent_bound_witness(yy[m],truth_test[m],w[m])})
        checks[name]={"per_step":rows,"pooled":latent_bound_witness(yy,truth_test,w)}
    windows={}
    for name,mask in (("pre",tt<43),("post",tt>=43)):
        known=mask&(yy!=-1)
        pos=int(np.sum(truth_test[mask]==1))
        def ap(y,p):
            return float(average_precision_score(y,p)) if set(y)=={0,1} else None
        r=latent_bound_witness(yy[mask],truth_test[mask],policies["calibrated_rank"][mask])
        g=latent_bound_witness(yy[mask],truth_test[mask],policies["calibrated_gate"][mask])
        windows[name]={"latent_positive":pos, "known_positive":int(np.sum(yy[mask]==1)),
                       "latent_positive_availability":float(np.sum(yy[mask]==1)/pos) if pos else None,
                       "latent_negative_availability":float(np.sum(yy[mask]==0)/np.sum(truth_test[mask]==0)) if np.sum(truth_test[mask]==0) else None,
                       "raw_latent_ap":ap(truth_test[mask],p[mask]),"raw_known_ap":ap(yy[known],p[known]),
                       "calibrated_rank":r,"calibrated_gate":g,
                       "latent_rank_budget_miss":pos-r["actual_latent_expected_true_positive"],
                       "latent_extra_gate_miss":r["actual_latent_expected_true_positive"]-g["actual_latent_expected_true_positive"]}
    eligible=[v for policy in checks.values() for row in [policy["pooled"],*policy["per_step"]]
              for v in (row["precision_contained"],row["recall_contained"]) if v is not None]
    return {"calibrator":asdict(calibrator),"selected_threshold":chosen,"fit_known_n":int(fit.sum()),
            "policies":checks,"regimes":windows,"defined_bound_checks":len(eligible),
            "bound_violations":sum(not v for v in eligible),"decision_valid":False}


def run_controlled_campaign(*,seeds=SEEDS,nodes_per_step=60,budget=10):
    """Run all declared combinations, never selecting a favorable seed."""
    nodes_per_step=_integer("nodes_per_step",nodes_per_step,20,100)
    budget=_integer("budget",budget,1,100)
    seeds=tuple(seeds)
    if not 2<=len(seeds)<=5 or len(set(seeds))!=len(seeds):
        raise ValueError("predeclare 2–5 unique seeds")
    seeds=[_integer("seed",s,0,2**31-1) for s in seeds]
    records=[]
    for seed in seeds:
        for signal in SIGNALS:
            for mechanism in MASKS:
                graph,latent=generate_toy(seed=seed,nodes_per_step=nodes_per_step,signal=signal,mechanism=mechanism)
                entry={"seed":seed,"signal":signal,"mechanism":mechanism,"toy_graph_sha256":graph_identity(graph)}
                try:
                    entry.update(status="complete",result=controlled_trial(graph,latent,budget=budget))
                except ValueError as exc:
                    entry.update(status="unsupported",reason=str(exc))
                records.append(entry)
    sensitivity={}
    for signal in SIGNALS:
        for mechanism in MASKS:
            eligible=[r["result"]["regimes"]["post"] for r in records if r["status"]=="complete" and
                      r["signal"]==signal and r["mechanism"]==mechanism]
            vals=[r["calibrated_rank"]["actual_latent_expected_recall"] for r in eligible
                  if r["calibrated_rank"]["actual_latent_expected_recall"] is not None]
            bias=[r["calibrated_rank"]["observed_known_recall"]-r["calibrated_rank"]["actual_latent_expected_recall"]
                  for r in eligible if r["calibrated_rank"]["observed_known_recall"] is not None and
                  r["calibrated_rank"]["actual_latent_expected_recall"] is not None]
            def summarize(x):
                return {"n":len(x),"mean":float(np.mean(x)) if x else None,
                        "min":min(x) if x else None,"max":max(x) if x else None}
            sensitivity[f"{signal}:{mechanism}"]={"latent_rank_recall":summarize(vals),
                                                  "known_minus_latent_rank_recall":summarize(bias)}
    completed=[r["result"] for r in records if r["status"]=="complete"]
    return {"version":VERSION,"seeds":seeds,"nodes_per_step":nodes_per_step,"budget":budget,
            "signals":SIGNALS,"mask_mechanisms":{"mcar":"P(known)=.55 independent",
                    "label_dependent":"P(known|latent positive)=.25; negative=.70",
                    "score_dependent":"P(known|f0)=.2+.7*sigmoid(f0)"},
            "chronological_windows":{"fit":[1,20],"calibration":[21,27],"threshold":[28,34],"test":[35,49]},
            "topology_witness":topology_leakage_witness(),"records":records,"sensitivity":sensitivity,
            "completed_trials":len(completed),"planned_trials":len(records),
            "defined_bound_checks":sum(r["defined_bound_checks"] for r in completed),
            "bound_violations":sum(r["bound_violations"] for r in completed),"decision_valid":False,
            "note":"Generated latent truth only, controlled synthetic oracle available for validation; no real graph or registered result."}
