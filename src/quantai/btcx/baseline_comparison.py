"""Bounded comparator campaign for AML drift failures; no held-out model selection."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from quantai.btcx.data import BtcxGraph
from quantai.btcx.exploratory import bounded_graph, graph_identity
from quantai.btcx.policy_audit import (
    _arrays,
    _integer,
    fit_development_calibration,
    quality_by_support,
    review_weights,
    unknown_label_bounds,
)
from quantai.btcx.policy_campaign import SEEDS, WINDOWS, select_budget_threshold, threshold_weights

VERSION="bounded-baseline-comparison-v1"
MODELS=("logistic_unweighted","logistic_balanced","shallow_tree")
BUDGETS=(1,5,10,20)


def _model(name, seed):
    if name in MODELS[:2]:
        return make_pipeline(StandardScaler(), LogisticRegression(
            class_weight="balanced" if name=="logistic_balanced" else None,
            max_iter=1000,random_state=seed))
    if name=="shallow_tree":
        return DecisionTreeClassifier(max_depth=3,min_samples_leaf=10,random_state=seed)
    raise ValueError("unregistered comparator")


def _summary(y,w):
    tp=float(w[y==1].sum())
    fp=float(w[y==0].sum())
    u=float(w[y==-1].sum())
    pos=int(np.sum(y==1))
    return {"n":len(y),"known_positive":pos,"known_negative":int(np.sum(y==0)),
            "unknown":int(np.sum(y==-1)),
            "expected_reviewed":float(w.sum()),"expected_known_positive":tp,
            "expected_known_negative":fp,"expected_unknown":u,
            "known_precision_ratio_of_expected_counts":tp/(tp+fp) if tp+fp else None,
            "known_recall":tp/pos if pos else None,
            "assignment_bounds":unknown_label_bounds(y,w)}


def ranking_budget_curve(labels,scores,steps,*,budgets=BUDGETS,threshold=None):
    """Review curves pooled over time-specific queues (not one retrospective global ranking)."""
    y,p,t=_arrays(labels,scores,steps)
    if not len(y) or np.any(t<35):
        raise ValueError("test steps 35–49 required")
    budgets=tuple(_integer("budget",k,1,100) for k in budgets)
    if not budgets or tuple(sorted(set(budgets)))!=budgets:
        raise ValueError("budgets must be strictly increasing")
    rows={}
    for k in budgets:
        w=np.zeros(len(y))
        per_step=[]
        for step in range(35,50):
            mask=t==step
            w[mask]=review_weights(p[mask],k) if threshold is None else threshold_weights(
                p[mask],threshold=threshold,budget=k)
            per_step.append({"step":step,**_summary(y[mask],w[mask])})
        rows[str(k)]={"per_step":per_step,"pooled":_summary(y,w),
                      "pre":_summary(y[t<43],w[t<43]),"post":_summary(y[t>=43],w[t>=43])}
    return {"budgets":list(budgets),"threshold":threshold,"rows":rows,
            "note":"Pooled bounds use every held-out node with per-step marginal selection probability, not pooled ranking."}


def drift_failure_diagnostics(labels,raw_scores,calibrated_scores,steps,*,threshold,budget=10):
    """Partition known positive misses into ranking capacity and threshold gate components."""
    y,p,t=_arrays(labels,raw_scores,steps)
    _,q=_arrays(y,calibrated_scores)
    if not len(y) or np.any(t<35):
        raise ValueError("held-out steps required")
    result={}
    for name,lo,hi in (("pre",35,42),("post",43,49)):
        mask=(t>=lo)&(t<=hi)
        yy,pp,qq,tt=y[mask],p[mask],q[mask],t[mask]
        raw_w, rank_w, gate_w=(np.zeros(len(yy)) for _ in range(3))
        for s in range(lo,hi+1):
            m=tt==s
            raw_w[m]=review_weights(pp[m],budget)
            rank_w[m]=review_weights(qq[m],budget)
            gate_w[m]=threshold_weights(qq[m],threshold=threshold,budget=budget)
        pos,neg=int(np.sum(yy==1)),int(np.sum(yy==0))
        rank_tp=float(rank_w[yy==1].sum())
        gate_tp=float(gate_w[yy==1].sum())
        raw_quality=quality_by_support(yy,pp)["quality"]
        cal_quality=quality_by_support(yy,qq)["quality"]
        def quantiles(a,m):
            return np.quantile(a[m],[.1,.5,.9]).tolist() if m.any() else None
        known=yy!=-1
        result[name]={"known_positive":pos,"known_negative":neg,"unknown":int(np.sum(~known)),
                      "known_average_precision_raw":float(average_precision_score(yy[known],pp[known])) if min(pos,neg)>0 else None,
                      "known_average_precision_calibrated":float(average_precision_score(yy[known],qq[known])) if min(pos,neg)>0 else None,
                      "score_quantiles_raw_by_observed_label":{str(label):quantiles(pp,yy==label) for label in (-1,0,1)},
                      "score_quantiles_calibrated_by_observed_label":{str(label):quantiles(qq,yy==label) for label in (-1,0,1)},
                      "expected_known_positive_raw_rank":float(raw_w[yy==1].sum()),
                      "expected_known_positive_calibrated_rank":rank_tp,
                      "expected_known_positive_gated":gate_tp,
                      "expected_known_positive_rank_budget_miss":pos-rank_tp,
                      "expected_known_positive_extra_gate_miss":rank_tp-gate_tp,
                      "raw_brier":raw_quality["brier_score"] if raw_quality else None,
                      "calibrated_brier":cal_quality["brier_score"] if cal_quality else None,
                      "raw_clipped_log_loss":raw_quality["clipped_log_loss"] if raw_quality else None,
                      "calibrated_clipped_log_loss":cal_quality["clipped_log_loss"] if cal_quality else None}
    return {"budget":budget,"threshold":threshold,"regimes":result,
            "note":"Expected misses are conditional on observed known positives; ranking miss and gate miss sum with gated yield to known positives."}


def _fingerprints(config):
    h=hashlib.sha256()
    here=Path(__file__).parent
    for name in ("data.py","exploratory.py","policy_audit.py","policy_campaign.py","diagnostics.py",
                 "models.py","protocol.py","baseline_comparison.py"):
        h.update(name.encode())
        h.update((here/name).read_bytes())
    return {"source_sha256":h.hexdigest(),"config_sha256":hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest(),
            "dependencies":{p:importlib.metadata.version(p) for p in ("numpy","scikit-learn","scipy","pandas","polars")}}


def run_baseline_comparison(graph:BtcxGraph,*,cap=100,seeds=SEEDS):
    """All declared feature-only baselines on each identical per-seed time sample."""
    cap=_integer("cap",cap,1,100)
    seeds=tuple(seeds)
    if not 2<=len(seeds)<=5 or len(set(seeds))!=len(seeds):
        raise ValueError("declare 2–5 unique seeds")
    seeds=[_integer("seed",s,0,2**31-1) for s in seeds]
    config={"version":VERSION,"windows":WINDOWS,"cap":cap,"seeds":seeds,"models":list(MODELS),
            "feature_policy":"raw features only; no degree", "budgets":list(BUDGETS),
            "threshold_selection_budget":10,"class_weight":"balanced logistic only",
            "tree_max_depth":3,"tree_min_samples_leaf":10}
    records=[]
    for seed in seeds:
        g=bounded_graph(graph,max_nodes_per_step=cap,seed=seed)
        x=g.features
        fit=(g.step<=20)&(g.labels!=-1)
        cal=(g.step>=21)&(g.step<=27)
        tune=(g.step>=28)&(g.step<=34)
        test=g.step>=35
        sample_hash=graph_identity(g)
        for m in MODELS:
            entry={"seed":seed,"model":m,"sample_sha256":sample_hash,"sample_nodes":g.n_nodes,
                   "induced_edges":g.n_edges,"fit_known_positive":int(np.sum(g.labels[fit]==1)),
                   "fit_known_negative":int(np.sum(g.labels[fit]==0)),"status":"unsupported"}
            if set(g.labels[fit])!={0,1} or not test.any():
                entry["reason"]="fit needs both classes and test observations"
                records.append(entry)
                continue
            model=_model(m,seed)
            model.fit(x[fit],g.labels[fit])
            p=model.predict_proba(x)[:,1]
            y,t=g.labels[test],g.step[test]
            entry["raw_curve"]=ranking_budget_curve(y,p[test],t)
            try:
                calibrator=fit_development_calibration(g.labels[cal],p[cal],g.step[cal],fit_end=20)
                tuned=select_budget_threshold(g.labels[tune],calibrator.apply(p[tune]),g.step[tune],budget=10)
            except ValueError as exc:
                entry.update(status="raw_only",reason=str(exc))
                records.append(entry)
                continue
            q=calibrator.apply(p[test])
            entry.update(status="complete",calibrator=asdict(calibrator),threshold=tuned,
                         calibrated_curve=ranking_budget_curve(y,q,t),
                         gated_curve=ranking_budget_curve(y,q,t,threshold=tuned["threshold"]),
                         drift=drift_failure_diagnostics(y,p[test],q,t,threshold=tuned["threshold"]))
            records.append(entry)
    sensitivity={}
    for m in MODELS:
        by=[r for r in records if r["model"]==m]
        rsum={}
        for regime in ("pre","post"):
            for k in BUDGETS:
                for policy in ("raw_curve","calibrated_curve","gated_curve"):
                    vals=[r[policy]["rows"][str(k)][regime]["expected_known_positive"] for r in by if policy in r]
                    rsum[f"{regime}:{k}:{policy}"]={"n":len(vals),"mean":float(np.mean(vals)) if vals else None,
                                                    "min":min(vals) if vals else None,"max":max(vals) if vals else None}
        sensitivity[m]=rsum
    # Paired comparisons keep exactly the same sample seed and known-label condition.
    paired=[]
    bykey={(r["seed"],r["model"]):r for r in records}
    for seed in seeds:
        for m in MODELS[1:]:
            a,b=bykey[seed,MODELS[0]],bykey[seed,m]
            for k in BUDGETS:
                for regime in ("pre","post"):
                    for policy in ("raw_curve","calibrated_curve","gated_curve"):
                        if policy not in a or policy not in b:
                            continue
                        av=a[policy]["rows"][str(k)][regime]["expected_known_positive"]
                        bv=b[policy]["rows"][str(k)][regime]["expected_known_positive"]
                        paired.append({"seed":seed,"model":m,"reference":MODELS[0],"budget":k,"regime":regime,
                                       "policy":policy,"expected_known_positive_delta":bv-av})
    return {"version":VERSION,"dataset":graph.name,"graph_sha256":graph_identity(graph),
            "config":config,"fingerprints":_fingerprints(config),"records":records,"sensitivity":sensitivity,
            "paired_model_deltas":paired,"completed_pairs":sum(r["status"]=="complete" for r in records),
            "planned_pairs":len(seeds)*len(MODELS),"decision_valid":False,
            "note":"No held-out model selection; all declared pairs retained; raw feature temporal provenance unaudited; not operational or H3."}
