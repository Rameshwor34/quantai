"""Memory-bounded read-only structural audit of supplied Elliptic parquet graphs."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl

from quantai.btcx.feature_provenance import verify_local_layout

VERSION="structural-drift-audit-v1"
WINDOWS={"train":(1,34),"pre":(35,42),"post":(43,49)}


def _identity(path):
    h=hashlib.sha256()
    size=0
    with Path(path).open("rb") as fh:
        while block:=fh.read(1024*1024):
            h.update(block)
            size+=len(block)
    return {"name":Path(path).name,"bytes":size,"sha256":h.hexdigest()}


def label_support(labels):
    """Observed class support, no missing-at-random assumption; sharp prevalence bounds."""
    y=np.asarray(labels)
    if y.ndim!=1 or not np.isin(y,[-1,0,1]).all():
        raise ValueError("labels must be one-dimensional -1/0/1")
    n=len(y)
    pos,neg=int(np.sum(y==1)),int(np.sum(y==0))
    unknown=n-pos-neg
    known=pos+neg
    return {"nodes":n,"known_positive":pos,"known_negative":neg,"unknown":unknown,
            "known_coverage":known/n if n else None,
            "known_positive_fraction":pos/known if known else None,
            "population_prevalence_bounds":[pos/n,(pos+unknown)/n] if n else None,
            "both_known_classes":bool(pos and neg)}


def outcome_drift(labels,steps):
    y,t=np.asarray(labels),np.asarray(steps)
    if t.shape!=y.shape or not np.isin(t,np.arange(1,50)).all():
        raise ValueError("aligned steps 1–49 required")
    windows={name:label_support(y[(t>=lo)&(t<=hi)]) for name,(lo,hi) in WINDOWS.items()}
    a,b=windows["pre"],windows["post"]
    def delta(k):
        return b[k]-a[k] if a[k] is not None and b[k] is not None else None
    x,z=a["population_prevalence_bounds"],b["population_prevalence_bounds"]
    return {"windows":windows,"per_step":[{"step":s,**label_support(y[t==s])} for s in range(1,50)],
            "post_minus_pre_known_coverage":delta("known_coverage"),
            "post_minus_pre_known_positive_fraction":delta("known_positive_fraction"),
            "post_minus_pre_population_prevalence_bounds":[z[0]-x[1],z[1]-x[0]] if x and z else None,
            "note":"Bounds allow every unknown label assignment and are not confidence intervals; known prevalence is conditional on observed labels."}


def topology_audit(steps,edges):
    """Signed raw lags and strict-prior/snapshot incoming-degree diagnostics."""
    t,e=np.asarray(steps),np.asarray(edges)
    if t.ndim!=1 or not np.isin(t,np.arange(1,50)).all() or e.ndim!=2 or e.shape[1]!=2 or not np.issubdtype(e.dtype,np.integer) or np.any(e<0) or np.any(e>=len(t)):
        raise ValueError("invalid step or positional edge array")
    if len(np.unique(e,axis=0))!=len(e):
        raise ValueError("duplicate directed edges")
    t=t.astype(np.int64)
    src,dst=e.T
    lag=t[dst]-t[src]
    prior=lag>0
    reverse=lag<0
    same=lag==0
    a=np.concatenate([src[prior],dst[reverse],src[same],dst[same]])
    b=np.concatenate([dst[prior],src[reverse],dst[same],src[same]])
    arcs=np.unique(np.column_stack([a,b]),axis=0)
    a,b=arcs.T
    strict=t[a]<t[b]
    dp=np.bincount(b[strict],minlength=len(t))
    ds=np.bincount(b,minlength=len(t))
    rows=[]
    for step in range(1,50):
        m=t==step
        count=int(m.sum())
        rows.append({"step":step,"nodes":count,"raw_incoming_edges":int(np.sum(t[dst]==step)),
                     "raw_outgoing_edges":int(np.sum(t[src]==step)),
                     "strict_prior_incoming_arcs":int(dp[m].sum()),"snapshot_incoming_arcs":int(ds[m].sum()),
                     "strict_prior_zero_share":float(np.mean(dp[m]==0)) if count else None,
                     "snapshot_zero_share":float(np.mean(ds[m]==0)) if count else None,
                     "snapshot_degree_p50_p90_p99":np.quantile(ds[m],[.5,.9,.99]).tolist() if count else None})
    vals,counts=np.unique(lag,return_counts=True)
    return {"raw_edges":len(e),"same_step":int(same.sum()),"forward":int(prior.sum()),
            "backward":int(reverse.sum()),"self_loops":int(np.sum(src==dst)),
            "signed_lag_counts":{str(int(v)):int(c) for v,c in zip(vals,counts)},
            "strict_prior_arcs":int(strict.sum()),"snapshot_arcs":len(arcs),
            "strict_prior_nonzero_nodes":int(np.sum(dp>0)),"snapshot_nonzero_nodes":int(np.sum(ds>0)),
            "earlier_to_later_only":bool(np.all(t[a]<=t[b])),
            "per_step":rows,
            "note":"Snapshot includes same-step bidirectional arcs, not transaction-time availability. Strict-prior excludes same step entirely."}


def feature_shift(values,steps,*,null_mask=None,bins=10):
    """Train-fixed quantile distributions on finite values; explicit missing/nonfinite support."""
    x,t=np.asarray(values,dtype=float),np.asarray(steps)
    null=np.zeros(x.shape,dtype=bool) if null_mask is None else np.asarray(null_mask,dtype=bool)
    if x.ndim!=1 or t.shape!=x.shape or null.shape!=x.shape or not np.isin(t,np.arange(1,50)).all():
        raise ValueError("aligned feature/step/null data required")
    if type(bins) is not int or not 2<=bins<=50:
        raise ValueError("bins must be integer 2–50")
    groups={}
    stats={}
    for name,(lo,hi) in WINDOWS.items():
        m=(t>=lo)&(t<=hi)
        a=x[m]
        missing=null[m]
        finite=np.isfinite(a)&~missing
        groups[name]=a[finite]
        stats[name]={"rows":len(a),"finite":int(finite.sum()),"null":int(missing.sum()),
                     "nan":int(np.sum(np.isnan(a)&~missing)),"infinite":int(np.sum(np.isinf(a)&~missing)),
                     "finite_zero":int(np.sum(a[finite]==0)),"constant_finite":bool(len(groups[name]) and groups[name].min()==groups[name].max())}
    tr=groups["train"]
    if not len(tr):
        return {"support":stats,"train_bins":0,"pre":None,"post":None}
    const=bool(tr.min()==tr.max())
    cuts=np.unique(np.quantile(tr,np.linspace(0,1,bins+1)[1:-1]))
    nbin=3 if const else len(cuts)+1

    def hist(a):
        idx=np.where(a<tr[0],0,np.where(a==tr[0],1,2)) if const else np.searchsorted(cuts,a,side="right")
        return np.bincount(idx,minlength=nbin)/len(a)

    p=hist(tr)
    q25,q50,q75=np.quantile(tr,[.25,.5,.75])
    width=q75-q25
    result={"support":stats,"train_bins":nbin,"train_constant":const}
    for name in ("pre","post"):
        a=groups[name]
        if not len(a):
            result[name]=None
            continue
        q=hist(a)
        midpoint=(p+q)/2
        mp,mq=p>0,q>0
        js=.5*(np.sum(p[mp]*np.log2(p[mp]/midpoint[mp]))+np.sum(q[mq]*np.log2(q[mq]/midpoint[mq])))
        result[name]={"js_divergence":float(np.clip(js,0,1)),
                      "outside_train_range_fraction":float(np.mean((a<tr.min())|(a>tr.max()))),
                      "median_shift_in_train_iqr":float((np.median(a)-q50)/width) if width>0 else None}
    return result


def _feature_group_summary(rows, mapping_supported):
    groups={"source_designated_local":rows[:93],"source_neighbor_aggregate":rows[93:]} if mapping_supported else {"supplied_anonymous":rows}
    result={}
    for group,subset in groups.items():
        windows={}
        for name in WINDOWS:
            windows[name]={k:sum(r["support"][name][k] for r in subset) for k in
                           ("rows","finite","null","nan","infinite","finite_zero")}
            windows[name]["constant_finite_columns"]=sum(r["support"][name]["constant_finite"] for r in subset)
        shifts={}
        for name in ("pre","post"):
            eligible=[r for r in subset if r[name] is not None]
            js=[r[name]["js_divergence"] for r in eligible]
            shifts[name]={"supported_features":len(js),
                          "median_js":float(np.median(js)) if js else None,
                          "max_js":max(js) if js else None,
                          "top_three_js":[{"feature":r["feature"],"js":r[name]["js_divergence"]}
                                          for r in sorted(eligible,key=lambda r:(-r[name]["js_divergence"],r["feature"]))[:3]]}
        result[group]={"feature_count":len(subset),"windows":windows,"shifts":shifts}
    return result


def audit_parquet_graph(node_file,edge_file,*,dataset="unknown",layout_witness=None):
    """Read only selected metadata/edge columns and feature chunks of at most 8."""
    nodes,edges=Path(node_file),Path(edge_file)
    before=[_identity(nodes),_identity(edges)]
    schema=pl.read_parquet_schema(nodes)
    names=[f"f{i}" for i in range(len(schema)-3)]
    if not names or set(schema)!={"tx_id","step","label",*names}:
        raise ValueError("unexpected node parquet schema")
    eschema=pl.read_parquet_schema(edges)
    if list(eschema)!=["src_tx","dst_tx"]:
        raise ValueError("unexpected edge parquet schema")
    m=pl.read_parquet(nodes,columns=["tx_id","step","label"])
    e=pl.read_parquet(edges)
    if any(not m[c].dtype.is_integer() or m[c].null_count() for c in m.columns) or any(
        not e[c].dtype.is_integer() or e[c].null_count() for c in e.columns):
        raise ValueError("node identity, labels, steps and edge endpoints must be non-null integers")
    ids=m["tx_id"].to_numpy()
    t=m["step"].to_numpy()
    y=m["label"].to_numpy()
    idx=pd.Index(ids)
    if not idx.is_unique:
        raise ValueError("duplicate node IDs")
    src=idx.get_indexer(e["src_tx"].to_numpy())
    dst=idx.get_indexer(e["dst_tx"].to_numpy())
    if np.any(src<0) or np.any(dst<0):
        raise ValueError("orphan edge endpoints")
    results=[]
    for start in range(0,len(names),8):
        chunk=pl.read_parquet(nodes,columns=names[start:start+8])
        for name in chunk.columns:
            col=chunk[name]
            if not col.dtype.is_numeric():
                raise ValueError("feature columns must be numeric")
            f=feature_shift(col.cast(pl.Float64).to_numpy(),t,null_mask=col.is_null().to_numpy())
            results.append({"feature":name,**f})
    layout={} if layout_witness is None else layout_witness
    mapping=bool(dataset=="elliptic" and len(names)==165 and layout.get("mapping_supported") is True and layout.get("rows_checked")==32 and
                 layout.get("row_identity_and_order_match") is True and layout.get("step_match") is True and
                 layout.get("ordered_feature_values_match") is True)
    summary={"nodes":len(m),"edges":len(e),"feature_count":len(names),
             "step_count":int(len(np.unique(t))),"label_support":label_support(y),
             "unique_ids":True,"orphan_edges":0}
    top=topology_audit(t,np.column_stack([src,dst]))
    outcome=outcome_drift(y,t)
    after=[_identity(nodes),_identity(edges)]
    if before!=after:
        raise ValueError("input files changed during read-only audit")
    return {"version":VERSION,"dataset":dataset,"inputs":before,"graph_summary":summary,
            "layout_witness":layout,"source_group_mapping_supported":mapping,
            "topology":top,"outcome":outcome,"feature_rows":results,
            "feature_groups":_feature_group_summary(results,mapping),
            "configuration":{"windows":WINDOWS,"quantile_bins":10,"column_chunk_width":8,
                             "source_provenance":"https://arxiv.org/pdf/1908.02591"},
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "decision_valid":False,
            "note":"Read-only descriptive aggregate audit. Quantile cuts fit on finite train features only. No training, causal availability certification, or H3 verdict."}


def audit_local_dataset(data_dir,dataset):
    base=Path(data_dir)
    if dataset=="elliptic":
        folder=base/"raw"/"elliptic"/"parquet"
        layout=verify_local_layout(base)
    elif dataset=="synthetic":
        folder=base/"processed"/"elliptic_synthetic"
        layout=None
    else:
        raise ValueError("unknown local dataset")
    nodes,edges=folder/"elliptic_nodes.parquet",folder/"elliptic_edges.parquet"
    if not nodes.is_file() or not edges.is_file():
        return {"status":"unavailable","reason":"existing parquet required; no download or conversion"}
    return audit_parquet_graph(nodes,edges,dataset=dataset,layout_witness=layout)
