"""Aggregate-only, bounded, multi-seed AML operating-policy research campaign."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from quantai.btcx.data import BtcxGraph, node_feature_matrix
from quantai.btcx.exploratory import bounded_graph, graph_identity
from quantai.btcx.policy_audit import (
    _arrays,
    _integer,
    compare_rankings_by_time,
    fit_development_calibration,
    quality_by_support,
    review_weights,
    unknown_label_bounds,
)

VERSION = "bounded-policy-campaign-v1"
SEEDS = (0, 1, 2)
WINDOWS = {"fit": [1,20], "calibration": [21,27], "threshold": [28,34], "test": [35,49]}


def sample_support(full: BtcxGraph, sample: BtcxGraph) -> dict:
    """First-order uniform within-step inclusion and realized, known-label support."""
    rows=[]
    for step in range(1,50):
        f, s = full.step==step, sample.step==step
        n,k = int(f.sum()),int(s.sum())
        if k>n:
            raise ValueError("sample exceeds full step population")
        def support(y):
            return {"known_positive":int(np.sum(y==1)),"known_negative":int(np.sum(y==0)),
                    "unknown":int(np.sum(y==-1))}
        rows.append({"step":step,"population_n":n,"sample_n":k,
                     "inclusion_probability":k/n if n else None,
                     "population_support":support(full.labels[f]),"sample_support":support(sample.labels[s])})
    return {"rows":rows,"population_nodes":full.n_nodes,"sample_nodes":sample.n_nodes,
            "population_edges":full.n_edges,"induced_edges":sample.n_edges,
            "edge_retention_fraction":sample.n_edges/full.n_edges if full.n_edges else None,
            "note":"Within-step equal node inclusion; induced edge sampling changes topology. Label counts are descriptive, not sampling weights."}


def threshold_weights(scores, *, threshold: float, budget: int) -> np.ndarray:
    """Review up to budget eligible scores; never fill unused capacity below threshold."""
    p=np.asarray(scores,dtype=float)
    _arrays(np.zeros(p.shape),p)
    _integer("budget",budget,0,1000000)
    if not np.isfinite(threshold) or not 0<=threshold<=1:
        raise ValueError("threshold must be finite in [0,1]")
    eligible=p>=threshold
    weights=np.zeros(len(p))
    weights[eligible]=review_weights(p[eligible],budget)
    return weights


def _queue_summary(y,w):
    return {"expected_reviewed":float(w.sum()),"expected_known_positive":float(w[y==1].sum()),
            "expected_known_negative":float(w[y==0].sum()),"expected_unknown":float(w[y==-1].sum()),
            "known_positive":int(np.sum(y==1)),"known_negative":int(np.sum(y==0)),
            "unknown":int(np.sum(y==-1)),"assignment_bounds":unknown_label_bounds(y,w)}


def _weights_over_steps(p,t,threshold,budget):
    w=np.zeros(len(p))
    for step in np.unique(t):
        m=t==step
        w[m]=threshold_weights(p[m],threshold=threshold,budget=budget)
    return w


def select_budget_threshold(labels,scores,steps,*,budget:int,min_each_class=3,min_known=20) -> dict:
    """Optimize known-label expected-count F1 on a fixed threshold grid, only t28–34.

    Unknown labels compete for reviews but are never counted as negatives.
    A threshold never sees the calibration-fit or final test time windows.
    """
    y,p,t=_arrays(labels,scores,steps)
    budget=_integer("budget",budget,1,100)
    if not len(y) or np.any((t<28)|(t>34)):
        raise ValueError("threshold selection requires only steps 28–34")
    pos,neg=int(np.sum(y==1)),int(np.sum(y==0))
    if min(pos,neg)<min_each_class or pos+neg<min_known:
        raise ValueError("insufficient known threshold-window support")
    candidates=[]
    for threshold in np.arange(21)/20:
        w=_weights_over_steps(p,t,float(threshold),budget)
        tp=float(w[y==1].sum())
        fp=float(w[y==0].sum())
        f1=2*tp/(pos+tp+fp)
        candidates.append((f1,float(threshold),float(w.sum())))
    # Fixed tie policy: same F1 → fewer expected reviews → higher threshold.
    f1,threshold,reviews=min(candidates,key=lambda x:(-x[0],x[2],-x[1]))
    return {"threshold":threshold,"development_expected_count_f1":f1,"development_expected_reviews":reviews,
            "known_positive":pos,"known_negative":neg,"unknown":int(np.sum(y==-1)),
            "selection_rule":"fixed grid 0..1 by .05; highest expected-count known F1, fewest reviews, then highest threshold"}


def heldout_policy_comparison(labels,raw_scores,cal_scores,steps,*,threshold,budget):
    """Step-matched test policies and quality; no threshold selection or refitting."""
    y,a,t=_arrays(labels,raw_scores,steps)
    _,b=_arrays(y,cal_scores)
    if not len(y) or np.any(t<35):
        raise ValueError("held-out comparison needs steps 35–49")
    rows=[]
    for step in range(35,50):
        m=t==step
        yy,aa,bb=y[m],a[m],b[m]
        raw=quality_by_support(yy,aa)
        calibrated=quality_by_support(yy,bb)
        qa,qb=raw["quality"],calibrated["quality"]
        rows.append({"step":step,"n":int(m.sum()),"known_n":raw["n_known"],"unknown_n":raw["n_unknown"],
                     "raw_quality":qa,"calibrated_quality":qb,
                     "brier_delta":qb["brier_score"]-qa["brier_score"] if qa is not None else None,
                     "log_loss_delta":qb["clipped_log_loss"]-qa["clipped_log_loss"] if qa is not None else None,
                     "raw_budget_queue":_queue_summary(yy,review_weights(aa,budget)),
                     "calibrated_budget_queue":_queue_summary(yy,review_weights(bb,budget)),
                     "calibrated_threshold_queue":_queue_summary(yy,threshold_weights(bb,threshold=threshold,budget=budget))})
    windows={}
    for name,lo,hi in (("pre",35,42),("post",43,49)):
        group=[r for r in rows if lo<=r["step"]<=hi]
        valid=[r for r in group if r["brier_delta"] is not None]
        window={}
        for k in ("brier_delta","log_loss_delta"):
            window["macro_"+k]=float(np.mean([r[k] for r in valid])) if valid else None
        window["supported_steps"]=len(valid)
        window["observed_known_n"]=sum(r["known_n"] for r in group)
        window["unknown_n"]=sum(r["unknown_n"] for r in group)
        for policy in ("raw_budget_queue","calibrated_budget_queue","calibrated_threshold_queue"):
            window[policy]={k:sum(r[policy][k] for r in group) for k in
                            ("expected_reviewed","expected_known_positive","expected_known_negative","expected_unknown")}
        windows[name]=window
    return {"rows":rows,"regimes":windows,"paired_ranking":compare_rankings_by_time(y,a,b,t,budget=budget),
            "note":"Equal step weighting for score differences; same held-out nodes; conditional observed-label performance."}


def _fingerprints(config):
    h=hashlib.sha256()
    here=Path(__file__).parent
    for name in ("data.py","exploratory.py","policy_audit.py","diagnostics.py","models.py","protocol.py","policy_campaign.py"):
        h.update(name.encode())
        h.update((here/name).read_bytes())
    return {"source_sha256":h.hexdigest(),"config_sha256":hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest(),
            "dependencies":{p:importlib.metadata.version(p) for p in ("numpy","scikit-learn","scipy","pandas","polars")}}


def run_policy_campaign(graph:BtcxGraph,*,max_nodes_per_step=100,budget=10,seeds=SEEDS) -> dict:
    """Predeclared seeds with fixed chronological splits, aggregate-only results and manifests."""
    cap=_integer("max_nodes_per_step",max_nodes_per_step,1,100)
    budget=_integer("budget",budget,1,100)
    seeds=tuple(seeds)
    if not 2<=len(seeds)<=5 or len(set(seeds))!=len(seeds):
        raise ValueError("predeclare 2–5 distinct sample seeds")
    seeds=[_integer("seed",s,0,2**31-1) for s in seeds]
    config={"version":VERSION,"windows":WINDOWS,"max_nodes_per_step":cap,"budget":budget,
            "sample_seeds":seeds,"model":"balanced logistic with train-only StandardScaler",
            "threshold_grid":"0..1 step .05","calibration_min_known":20,"calibration_min_each_class":5,
            "threshold_min_known":20,"threshold_min_each_class":3}
    records=[]
    for seed in seeds:
        g=bounded_graph(graph,max_nodes_per_step=cap,seed=seed)
        entry={"seed":seed,"sample_sha256":graph_identity(g),"inclusion":sample_support(graph,g),
               "status":"unsupported"}
        x=node_feature_matrix(g)
        fit=(g.step<=20)&(g.labels!=-1)
        cal=(g.step>=21)&(g.step<=27)
        tune=(g.step>=28)&(g.step<=34)
        test=g.step>=35
        if set(g.labels[fit])!={0,1} or not test.any():
            entry["reason"]="fit needs both classes and test observations"
            records.append(entry)
            continue
        model=make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=1000,random_state=seed))
        model.fit(x[fit],g.labels[fit])
        p=model.predict_proba(x)[:,1]
        try:
            calibrator=fit_development_calibration(g.labels[cal],p[cal],g.step[cal],fit_end=20)
            tuned=select_budget_threshold(g.labels[tune],calibrator.apply(p[tune]),g.step[tune],budget=budget)
        except ValueError as exc:
            entry["reason"]=str(exc)
            records.append(entry)
            continue
        entry.update(status="complete",fit_known_n=int(fit.sum()),calibrator=asdict(calibrator),threshold=tuned,
                     evaluation=heldout_policy_comparison(g.labels[test],p[test],calibrator.apply(p[test]),g.step[test],
                                                          threshold=tuned["threshold"],budget=budget))
        records.append(entry)
    completed=[r for r in records if r["status"]=="complete"]
    def distribution(values):
        return {"n":len(values),"mean":float(np.mean(values)) if values else None,
                "min":min(values) if values else None,"max":max(values) if values else None}
    summary={}
    for window in ("pre","post"):
        for metric in ("macro_brier_delta","macro_log_loss_delta"):
            vals=[r["evaluation"]["regimes"][window][metric] for r in completed]
            summary[window+"_"+metric]=distribution([v for v in vals if v is not None])
    return {"version":VERSION,"dataset":graph.name,"graph_sha256":graph_identity(graph),"config":config,
            "fingerprints":_fingerprints(config),"records":records,"completed_seeds":len(completed),
            "planned_seeds":len(seeds),"sensitivity":summary,"decision_valid":False,
            "note":"All predeclared seeds reported, no best-seed selection. Aggregate sample evidence only, not operational or registered H3."}
