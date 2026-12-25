"""Independent, aggregate-only calibration accounting for registered BTC-X checkpoint snapshots."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import polars as pl

MODELS=("logistic","random_forest","lightgbm","gcn","graphsage","evolvegcn")
SEEDS=(0,1,2,3,4)
GRID=tuple(f"{m}:{s}" for m in MODELS for s in SEEDS)
WINDOWS=("pooled","pre_drift","post_drift")
QUALITY_KEYS={"version","n","n_positive","n_negative","known_positive_fraction","brier_score",
              "observed_climatology_brier","observed_climatology_relative_skill","mean_probability","ece","bins","note"}
BIN_KEYS={"lower","upper","n","mean_probability","observed_fraction"}
TOL=2e-9
VERSION="checkpoint-calibration-receipt-v1"


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _number(value):
    return type(value) in (int,float) and math.isfinite(value)


def _near(a,b,message,tol=TOL):
    _require(_number(a) and _number(b) and math.isclose(a,b,rel_tol=tol,abs_tol=tol),message)


def _canonical(obj):
    # Intentionally independent of the checkpoint producer implementation.
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def file_sha(path):
    h=hashlib.sha256()
    n=0
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
            n+=len(block)
    return {"name":Path(path).name,"bytes":n,"sha256":h.hexdigest()}


def support_from_arrays(labels,steps):
    y,t=np.asarray(labels),np.asarray(steps)
    _require(y.ndim==1 and y.shape==t.shape and np.isin(y,[-1,0,1]).all() and
             np.isin(t,np.arange(1,50)).all(),"invalid independent step/label columns")
    def count(lo,hi):
        z=y[(t>=lo)&(t<=hi)&(y!=-1)]
        return {"n":len(z),"n_illicit":int(np.sum(z==1))}
    return {"train":count(1,34),"pooled":count(35,49),"pre_drift":count(35,42),
            "post_drift":count(43,49),"per_step":{str(s):count(s,s) for s in range(35,50)}}


def support_from_local_parquet(path):
    """Read only step/label columns; no node rows or identifiers returned."""
    before=file_sha(path)
    frame=pl.read_parquet(path,columns=["step","label"])
    support=support_from_arrays(frame["label"].to_numpy(),frame["step"].to_numpy())
    _require(before==file_sha(path),"local input changed during independent support read")
    return before,support


def brier_bin_bounds(n,positive,lower,upper,mean_probability):
    """Closed-bin relaxation using exact bin count, positive count and total score.

    Lower bound: allocate the maximum feasible score mass to positives, Jensen
    within each class. Upper bound: minimum feasible positive score mass and
    convex secant bound for squared loss. Upper bound is conservative for
    finite discrete counts; neither bound reconstructs individual probabilities.
    """
    _require(type(n) is int and n>0 and type(positive) is int and 0<=positive<=n,"invalid bin counts")
    _require(_number(lower) and _number(upper) and 0<=lower<=upper<=1 and
             _number(mean_probability) and lower-TOL<=mean_probability<=upper+TOL,"invalid bin score support")
    mean=min(upper,max(lower,mean_probability))
    score_sum=n*mean
    negative=n-positive
    max_pos=max(positive*lower,min(positive*upper,score_sum-negative*lower))
    min_pos=min(positive*upper,max(positive*lower,score_sum-negative*upper))
    lo=(positive*(1-max_pos/positive)**2 if positive else 0)+(
        negative*((score_sum-max_pos)/negative)**2 if negative else 0)
    hi=(lower+upper)*score_sum-2*min_pos+positive-n*lower*upper
    return max(0.,lo),min(float(n),max(0.,hi))


def _validate_support(s):
    _require(isinstance(s,dict) and set(s)=={"train","pooled","pre_drift","post_drift","per_step"},
             "manifest support keys mismatch")
    per=s["per_step"]
    _require(isinstance(per,dict) and set(per)=={str(i) for i in range(35,50)},"manifest per-step support keys mismatch")
    for row in [s["train"],*(s[w] for w in WINDOWS),*per.values()]:
        _require(isinstance(row,dict) and set(row)=={"n","n_illicit"} and type(row["n"]) is int and
                 type(row["n_illicit"]) is int and 0<=row["n_illicit"]<=row["n"],"invalid manifest class support")
    for metric in ("n","n_illicit"):
        _require(s["pooled"][metric]==s["pre_drift"][metric]+s["post_drift"][metric],"pooled support mismatch")
        _require(s["pre_drift"][metric]==sum(per[str(i)][metric] for i in range(35,43)),"pre support mismatch")
        _require(s["post_drift"][metric]==sum(per[str(i)][metric] for i in range(43,50)),"post support mismatch")


def verify_quality(record,support):
    """Verify one observed-label calibration diagnostic against stored binned moments."""
    n,np_=support["n"],support["n_illicit"]
    if n==0:
        _require(record is None,"unexpected calibration for empty support")
        return None
    _require(isinstance(record,dict) and set(record)==QUALITY_KEYS,"calibration schema mismatch")
    _require(record["version"]=="known-label-calibration-v1","calibration protocol mismatch")
    _require(type(record["n"]) is int and type(record["n_positive"]) is int and type(record["n_negative"]) is int and
             (record["n"],record["n_positive"],record["n_negative"])==(n,np_,n-np_),"calibration class support mismatch")
    bins=record["bins"]
    _require(isinstance(bins,list) and len(bins)==10,"fixed reliability bin count mismatch")
    moments=[]
    brier_low=brier_high=ece_sum=0.
    for i,row in enumerate(bins):
        _require(isinstance(row,dict) and set(row)==BIN_KEYS and row["lower"]==i/10 and row["upper"]==(i+1)/10,
                 "fixed reliability bin geometry mismatch")
        count=row["n"]
        _require(type(count) is int and count>=0,"invalid reliability bin count")
        mean,observed=row["mean_probability"],row["observed_fraction"]
        if count==0:
            _require(mean is None and observed is None,"empty reliability bins must be null")
            moments.append((0,0,0.))
            continue
        lower,upper=row["lower"],row["upper"]
        _require(_number(mean) and lower-TOL<=mean<=upper+TOL and _number(observed) and 0<=observed<=1,
                 "invalid occupied bin probability/fraction")
        positives=round(count*observed)
        _near(count*observed,positives,"observed fraction not compatible with integer positives",tol=1e-8)
        moments.append((count,positives,count*mean))
        lo,hi=brier_bin_bounds(count,positives,lower,upper,mean)
        brier_low+=lo
        brier_high+=hi
        ece_sum+=count*abs(mean-observed)
    _require(sum(c for c,_,_ in moments)==n and sum(p for _,p,_ in moments)==np_,"bin totals do not reconcile with support")
    mean=sum(s for _,_,s in moments)/n
    ece=ece_sum/n
    prevalence=np_/n
    _near(record["known_positive_fraction"],prevalence,"known prevalence mismatch")
    _near(record["mean_probability"],mean,"weighted probability mean mismatch")
    _near(record["ece"],ece,"ECE recomputation mismatch")
    baseline=prevalence*(1-prevalence)
    _near(record["observed_climatology_brier"],baseline,"observed climatology Brier mismatch")
    brier=record["brier_score"]
    _require(_number(brier) and brier_low/n-TOL<=brier<=brier_high/n+TOL,"reported Brier outside feasible bin bounds")
    skill=record["observed_climatology_relative_skill"]
    if baseline==0:
        _require(skill is None,"climatology skill undefined for single-class support")
    else:
        _near(skill,1-brier/baseline,"observed climatology skill identity mismatch")
    return {"n":n,"positive":np_,"bin_moments":moments,"reported_brier":brier,"ece":ece,
            "mean_probability":mean,"brier_lower":brier_low/n,"brier_upper":brier_high/n,
            "ece_residual":abs(record["ece"]-ece)}


def verify_pair(record,support):
    _require(isinstance(record,dict) and set(record)=={"pooled","pre_drift","post_drift","per_step","probability_diagnostics"},
             "pair aggregate schema mismatch")
    per=record["per_step"]
    expected={step for step,s in support["per_step"].items() if s["n"]}
    _require(isinstance(per,dict) and set(per)==expected,"pair per-step support keys mismatch")
    for step,m in per.items():
        s=support["per_step"][step]
        _require(m["n"]==s["n"] and m["n_illicit"]==s["n_illicit"],"pair per-step class count mismatch")
    quality=record["probability_diagnostics"]
    _require(isinstance(quality,dict) and set(quality)==set(WINDOWS),"calibration windows mismatch")
    out={}
    for w in WINDOWS:
        s=support[w]
        m=record[w]
        _require((m is None if s["n"]==0 else isinstance(m,dict) and
                  m.get("n")==s["n"] and m.get("n_illicit")==s["n_illicit"]),"pair regime class support mismatch")
        out[w]=verify_quality(quality[w],s)
    pool=out["pooled"]
    if pool is not None:
        parts=[out[w] for w in ("pre_drift","post_drift") if out[w] is not None]
        for i,(n,p,score) in enumerate(pool["bin_moments"]):
            _require(sum(a["bin_moments"][i][0] for a in parts)==n and
                     sum(a["bin_moments"][i][1] for a in parts)==p,"pooled reliability bin count reconciliation failed")
            _near(sum(a["bin_moments"][i][2] for a in parts),score,"pooled reliability score-mass reconciliation failed")
        total=pool["n"]
        _near(pool["reported_brier"],sum(a["n"]*a["reported_brier"] for a in parts)/total,"pooled Brier weighted regime identity mismatch")
        _require(pool["ece"]<=sum(a["n"]*a["ece"] for a in parts)/total+TOL,
                 "pooled ECE violates convexity across regimes")
    return out


def audit_checkpoint(path,*,node_parquet=None):
    """Read one atomically published snapshot and emit no pair metrics or H3 verdict."""
    data=Path(path).read_bytes()
    envelope=json.loads(data)
    _require(isinstance(envelope,dict) and set(envelope)=={"payload","sha256"},"checkpoint envelope mismatch")
    payload=envelope["payload"]
    _require(isinstance(payload,dict) and set(payload)=={"manifest","records"},"checkpoint payload mismatch")
    digest=hashlib.sha256(_canonical(payload)).hexdigest()
    _require(digest==envelope["sha256"],"canonical payload digest mismatch")
    manifest=payload["manifest"]
    protocol=manifest["protocol"]
    _require(manifest["version"]=="registered-resume-v1" and protocol["version"]=="causal-graph-v2" and
             manifest["pair_grid"]==list(GRID) and protocol["models"]==list(MODELS) and
             protocol["default_seeds"]==list(SEEDS) and protocol["train_steps"]==[1,34] and
             protocol["test_steps"]==[35,49] and protocol["drift_step"]==43 and
             protocol["threshold"]==manifest["threshold"]==.5 and manifest["train_kwargs"]=={},
             "fixed registered protocol/grid mismatch")
    support=manifest["known_class_support"]
    _validate_support(support)
    independently_verified=False
    if node_parquet is not None:
        identity,independent=support_from_local_parquet(node_parquet)
        _require(identity in manifest["input_files"],"local node parquet digest/size mismatch")
        _require(independent==support,"independent local class support mismatch")
        independently_verified=True
    records=payload["records"]
    _require(isinstance(records,dict) and set(records)<=set(GRID),"unexpected checkpoint pair key")
    checked=0
    max_ece_residual=0.
    feasible_slack=[]
    for key,r in records.items():
        try:
            out=verify_pair(r,support)
        except (ValueError,KeyError,TypeError) as exc:
            raise ValueError(f"aggregate calibration validation failed for pair {key}: {exc}") from exc
        for row in out.values():
            if row is not None:
                checked+=1
                max_ece_residual=max(max_ece_residual,row["ece_residual"])
                feasible_slack.append(min(row["reported_brier"]-row["brier_lower"],row["brier_upper"]-row["reported_brier"]))
    complete=set(records)==set(GRID)
    return {"version":VERSION,"checkpoint_payload_sha256":digest,
            "checkpoint_file_sha256":hashlib.sha256(data).hexdigest(),"checkpoint_bytes":len(data),
            "completed_pairs":len(records),"expected_pairs":len(GRID),"complete_grid":complete,
            "independent_input_support_verified":independently_verified,"all_aggregate_checks_passed":True,
            "calibration_windows_checked":checked,"maximum_absolute_ece_residual":max_ece_residual,
            "minimum_brier_bound_slack":min(feasible_slack) if feasible_slack else None,
            "manifest_full_shape_and_file_identity":bool(manifest["full_shape_and_file_identity"]),
            "known_class_support":{w:support[w] for w in ("train",*WINDOWS)},
            "registered_threshold":.5,"decision_valid":False,
            "decision_status":"No H3 interpretation: independent calibration accounting receipt only.",
            "note":"No raw-score recomputation. Brier checked against conservative closed-bin bounds, calibration bin moments and pooled/regime identities. Per-step class support checked; per-step calibration bins are not stored."}
