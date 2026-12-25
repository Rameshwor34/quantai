"""Feature-provenance sensitivity, not a transaction-time leakage certification."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from quantai.btcx.baseline_comparison import BUDGETS, drift_failure_diagnostics, ranking_budget_curve
from quantai.btcx.data import BtcxGraph, oriented_edges
from quantai.btcx.exploratory import bounded_graph, graph_identity
from quantai.btcx.policy_audit import _integer, fit_development_calibration
from quantai.btcx.policy_campaign import SEEDS, WINDOWS, select_budget_threshold

VERSION="bounded-feature-provenance-v1"
VIEWS=("strict_prior_degree","snapshot_causal_degree","supplied_prefix","all_supplied")
SOURCE="https://arxiv.org/pdf/1908.02591"


def verify_local_layout(data_dir: str | Path) -> dict:
    """Read-only bounded CSV-to-parquet ordering witness, without returning any row values."""
    base=Path(data_dir)
    raw=sorted((base/"raw").rglob("elliptic_txs_features.csv"))
    pq=base/"raw"/"elliptic"/"parquet"/"elliptic_nodes.parquet"
    info={"version":"bounded-layout-witness-v1","source":SOURCE,"mapping_supported":False,
          "rows_checked":0,"source_features_including_step":166,"source_local_including_step":94,
          "source_neighbor_aggregated":72,"expected_supplied_nonstep":165,
          "expected_local_nonstep":93,"expected_neighbor_aggregated":72}
    if len(raw)!=1 or not pq.is_file():
        return info|{"reason":"unique existing raw CSV and node parquet required; no conversion/download"}
    # Small prefix checks named feature ordering and row identities internally.
    # No row, identifier or per-feature value is emitted.
    a=pd.read_csv(raw[0],header=None,nrows=32)
    b=pl.scan_parquet(pq).head(32).collect().to_pandas()
    cols=[f"f{i}" for i in range(165)]
    info["rows_checked"]=min(len(a),len(b))
    info["raw_column_count"]=a.shape[1]
    info["parquet_feature_count"]=sum(str(c).startswith("f") for c in b.columns)
    if len(a)!=32 or len(b)!=32 or a.shape[1]!=167 or not {"tx_id","step",*cols}<=set(b.columns):
        return info|{"reason":"unexpected local source or parquet schema"}
    ids_match=np.array_equal(a.iloc[:,0].to_numpy(),b["tx_id"].to_numpy())
    step_match=np.array_equal(a.iloc[:,1].to_numpy(),b["step"].to_numpy())
    values_match=np.allclose(a.iloc[:,2:].to_numpy(float),b[cols].to_numpy(float),rtol=1e-10,atol=1e-12)
    info.update(row_identity_and_order_match=bool(ids_match),step_match=bool(step_match),
                ordered_feature_values_match=bool(values_match),
                mapping_supported=bool(ids_match and step_match and values_match))
    info["reason"]="bounded witness only; not full row audit, independently authenticated data lineage, or proof of temporal availability"
    return info


def feature_views(graph:BtcxGraph,*,local_mapping_supported=False):
    """Four fixed views; snapshot degree can still use later transactions within a coarse step."""
    src,dst=oriented_edges(graph)
    prior=graph.step[src]<graph.step[dst]
    degree_prior=np.log1p(np.bincount(dst[prior],minlength=graph.n_nodes)).reshape(-1,1)
    degree_snapshot=np.log1p(np.bincount(dst,minlength=graph.n_nodes)).reshape(-1,1)
    supported=bool(local_mapping_supported and graph.name.startswith("elliptic") and graph.n_features==165)
    prefix_n=93 if supported else max(1,(graph.n_features+1)//2)
    description={
        "strict_prior_degree":"Only edges from strictly earlier steps; excludes all same-step edges.",
        "snapshot_causal_degree":"Earlier or same-step incoming arcs; not transaction-time causal.",
        "supplied_prefix":("Source-aligned first 93 non-step columns; local-designated but timing unaudited."
                           if supported else "Heuristic first half (ceiling) of supplied columns; no local/aggregate semantic claim."),
        "all_supplied":"All anonymous supplied non-step columns, including potential future-neighbor aggregates if Elliptic."
    }
    data={"strict_prior_degree":degree_prior,"snapshot_causal_degree":degree_snapshot,
          "supplied_prefix":graph.features[:,:prefix_n],"all_supplied":graph.features}
    return data,{"mapping_supported":supported,"prefix_width":prefix_n,
                 "tail_width":graph.n_features-prefix_n,"description":description,
                 "dimensions":{k:v.shape[1] for k,v in data.items()},
                 "nonzero_strict_prior_nodes":int(np.sum(degree_prior>0)),
                 "nonzero_snapshot_nodes":int(np.sum(degree_snapshot>0)),
                 "cross_step_arcs":int(prior.sum()),
                 "caveat":"Degree built from small induced graph. Same-step order is not known; local feature availability is not guaranteed."}


def _identity(config):
    h=hashlib.sha256()
    here=Path(__file__).parent
    for name in ("data.py","exploratory.py","policy_audit.py","policy_campaign.py","baseline_comparison.py",
                 "diagnostics.py","feature_provenance.py"):
        h.update(name.encode())
        h.update((here/name).read_bytes())
    return {"source_sha256":h.hexdigest(),"config_sha256":hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest(),
            "dependencies":{p:importlib.metadata.version(p) for p in ("numpy","scikit-learn","scipy","pandas","polars")}}


def run_feature_provenance(graph:BtcxGraph,*,cap=100,seeds=SEEDS,layout_witness=None):
    """Compare fixed views on exactly the same seed samples, learner and chronological windows."""
    cap=_integer("cap",cap,1,100)
    seeds=tuple(seeds)
    if not 2<=len(seeds)<=5 or len(set(seeds))!=len(seeds):
        raise ValueError("predeclare 2–5 unique seeds")
    seeds=[_integer("seed",s,0,2**31-1) for s in seeds]
    layout={} if layout_witness is None else layout_witness
    supported=bool(layout.get("mapping_supported",False) and layout.get("rows_checked")==32 and
                   layout.get("ordered_feature_values_match") is True and
                   layout.get("step_match") is True and layout.get("row_identity_and_order_match") is True)
    config={"version":VERSION,"windows":WINDOWS,"cap":cap,"seeds":seeds,"views":list(VIEWS),
            "learner":"balanced logistic, train-only scaling","threshold_budget":10,"budgets":list(BUDGETS),
            "source_aligned_layout_witness":supported}
    records=[]
    for seed in seeds:
        g=bounded_graph(graph,max_nodes_per_step=cap,seed=seed)
        views,provenance=feature_views(g,local_mapping_supported=supported)
        sample_hash=graph_identity(g)
        fit=(g.step<=20)&(g.labels!=-1)
        cal=(g.step>=21)&(g.step<=27)
        tune=(g.step>=28)&(g.step<=34)
        test=g.step>=35
        for name in VIEWS:
            x=views[name]
            entry={"seed":seed,"view":name,"sample_sha256":sample_hash,
                   "sample_nodes":g.n_nodes,"sample_edges":g.n_edges,"dimension":x.shape[1],
                   "view_metadata":provenance,"status":"unsupported",
                   "fit_known_positive":int(np.sum(g.labels[fit]==1)),"fit_known_negative":int(np.sum(g.labels[fit]==0))}
            if set(g.labels[fit])!={0,1} or not test.any():
                entry["reason"]="fit needs both known classes and test observations"
                records.append(entry)
                continue
            model=make_pipeline(StandardScaler(),LogisticRegression(class_weight="balanced",max_iter=1000,random_state=seed))
            model.fit(x[fit],g.labels[fit])
            p=model.predict_proba(x)[:,1]
            y,t=g.labels[test],g.step[test]
            entry["raw_curve"]=ranking_budget_curve(y,p[test],t)
            try:
                calibrator=fit_development_calibration(g.labels[cal],p[cal],g.step[cal],fit_end=20)
                selected=select_budget_threshold(g.labels[tune],calibrator.apply(p[tune]),g.step[tune],budget=10)
            except ValueError as exc:
                entry.update(status="raw_only",reason=str(exc))
                records.append(entry)
                continue
            q=calibrator.apply(p[test])
            entry.update(status="complete",calibrator=asdict(calibrator),threshold=selected,
                         calibrated_curve=ranking_budget_curve(y,q,t),
                         gated_curve=ranking_budget_curve(y,q,t,threshold=selected["threshold"]),
                         drift=drift_failure_diagnostics(y,p[test],q,t,threshold=selected["threshold"]))
            records.append(entry)
    pairs=[]
    by={(r["seed"],r["view"]):r for r in records}
    for seed in seeds:
        a=by[seed,"all_supplied"]
        for view in VIEWS[:-1]:
            b=by[seed,view]
            for k in BUDGETS:
                for window in ("pre","post"):
                    for policy in ("raw_curve","calibrated_curve","gated_curve"):
                        if policy not in a or policy not in b:
                            continue
                        v0=a[policy]["rows"][str(k)][window]["expected_known_positive"]
                        v1=b[policy]["rows"][str(k)][window]["expected_known_positive"]
                        pairs.append({"seed":seed,"view":view,"reference":"all_supplied","budget":k,
                                      "window":window,"policy":policy,"expected_known_positive_delta":v1-v0})
    summary={}
    for view in VIEWS:
        group=[r for r in records if r["view"]==view]
        counts=[r["raw_curve"]["rows"]["10"]["post"]["expected_known_positive"] for r in group if "raw_curve" in r]
        ap=[r["drift"]["regimes"]["post"]["known_average_precision_raw"] for r in group if r["status"]=="complete"]
        ap=[v for v in ap if v is not None]
        def stats(v):
            return {"n":len(v),"mean":float(np.mean(v)) if v else None,"min":min(v) if v else None,"max":max(v) if v else None}
        summary[view]={"post_raw_k10_known_positive":stats(counts),"post_known_average_precision":stats(ap)}
    return {"version":VERSION,"dataset":graph.name,"graph_sha256":graph_identity(graph),"config":config,
            "layout_witness":layout,"source_description":{"paper":SOURCE,"sections":"2.1.2, 2.1.3, 2.2, 3.1",
            "note":"Source defines 94 local-designated features including step and 72 immediate-neighbor aggregates. Local can include wallet-history summaries; forward neighbors may be unavailable at transaction time."},
            "fingerprints":_identity(config),"records":records,"seed_sensitivity":summary,"paired_view_deltas":pairs,
            "completed_pairs":sum(r["status"]=="complete" for r in records),"planned_pairs":len(records),
            "decision_valid":False,"note":"Bounded source-provenance sensitivity only. No held-out winner, no proof of transaction-time availability, no H3 verdict."}
