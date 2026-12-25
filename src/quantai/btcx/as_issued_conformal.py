"""Generated as-issued selective/conformal study; no real transaction training."""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from quantai.btcx.as_issued_graph import incremental_prefixes, validate_events

VERSION="generated-as-issued-conformal-v1"
SEEDS=(0,1,2)
REGIMES=("stable","shifted")
DELAYS=("short_independent","positive_delayed")
ALPHAS=(.1,.2)
CLOCKS={"train":[1,20],"train_freeze":21,"calibration":[21,40],"calibration_freeze":41,
        "test":[41,60],"evaluation":61}


def _require(c,message):
    if not c:
        raise ValueError(message)


def conformal_quantile(scores,alpha,*,min_support=5):
    """Finite split-conformal rank threshold with conservative include fallback.

    Under exchangeability, ceil((n+1)*(1-alpha)) is the finite-sample rank.
    Delayed label selection and graph drift do not establish exchangeability.
    """
    a=np.asarray(scores,dtype=float)
    _require(a.ndim==1 and np.isfinite(a).all() and np.all((a>=0)&(a<=1)),"nonconformity scores outside [0,1]")
    _require(type(alpha) in (float,int) and math.isfinite(alpha) and 0<alpha<1,"alpha must lie strictly in (0,1)")
    _require(type(min_support) is int and min_support>=1,"invalid class support gate")
    n=len(a)
    rank=math.ceil((n+1)*(1-Fraction(str(alpha))))
    if n<min_support:
        return {"n":n,"rank":rank,"threshold":1.,"status":"small_support_include_class"}
    if rank>n:
        return {"n":n,"rank":rank,"threshold":1.,"status":"finite_rank_include_class"}
    return {"n":n,"rank":rank,"threshold":float(np.partition(a,rank-1)[rank-1]),"status":"empirical_order_statistic"}


def thresholds(y,p,alpha):
    y,p=np.asarray(y),np.asarray(p,dtype=float)
    _require(y.ndim==1 and y.shape==p.shape and np.isin(y,[0,1]).all() and np.isfinite(p).all()
             and np.all((p>=0)&(p<=1)),"invalid calibration labels/probabilities")
    nc=np.where(y==1,1-p,p)
    marginal=conformal_quantile(nc,alpha,min_support=10)
    per_class={str(c):conformal_quantile(nc[y==c],alpha,min_support=5) for c in (0,1)}
    return {"marginal":marginal,"class_conditional":per_class}


def prediction_sets(prob,q,method):
    p=np.asarray(prob,dtype=float)
    _require(p.ndim==1 and np.isfinite(p).all() and np.all((p>=0)&(p<=1)),"invalid prediction probabilities")
    _require(method in ("marginal","class_conditional"),"unknown conformal method")
    if method=="marginal":
        t0=t1=q[method]["threshold"]
    else:
        t0=q[method]["0"]["threshold"]
        t1=q[method]["1"]["threshold"]
    return np.column_stack([p<=t0,1-p<=t1])


def selective_metrics(sets,latent,known):
    """Coverage/selection among known labels, generated oracle, and sharp unknown coverage envelope."""
    s,y,k=np.asarray(sets),np.asarray(latent),np.asarray(known)
    _require(s.ndim==2 and s.shape[1]==2 and s.dtype==bool and y.shape==(len(s),) and k.shape==y.shape
             and k.dtype==bool and np.isin(y,[0,1]).all() and len(y)>0,"invalid generated set evaluation")
    size=s.sum(axis=1)
    covered=s[np.arange(len(y)),y.astype(int)]
    single=size==1
    def subset(mask):
        count=int(mask.sum())
        sc=mask&single
        n_single=int(sc.sum())
        return {"n":count,"covered":int(np.sum(covered&mask)),
                "coverage":float(np.mean(covered[mask])) if count else None,
                "singleton_n":n_single,"singleton_error":float(np.mean(~covered[sc])) if n_single else None,
                "class_coverage":{str(c):{"n":int(np.sum(mask&(y==c))),
                                      "coverage":float(np.mean(covered[mask&(y==c)])) if np.any(mask&(y==c)) else None}
                                  for c in (0,1)}}
    known_covered=int(np.sum(covered&k))
    unknown_both=int(np.sum((~k)&(size==2)))
    unknown_single=int(np.sum((~k)&single))
    n=len(y)
    return {"n":n,"known_n":int(k.sum()),"unknown_n":int((~k).sum()),
            "empty":int(np.sum(size==0)),"singleton":int(single.sum()),"both":int(np.sum(size==2)),
            "singleton_rate":float(single.mean()),"abstention_rate":float((~single).mean()),
            "known_only":subset(k),"generated_latent_oracle":subset(np.ones(n,dtype=bool)),
            "population_coverage_unknown_assignment_bounds":[(known_covered+unknown_both)/n,
                (known_covered+unknown_both+unknown_single)/n],
            "note":"Unknown singleton labels may cover or not; empty never covers and both always covers. Oracle only for generated labels."}


def generate_events(*,seed=0,regime="stable",delay="short_independent"):
    """Fixed generated clock: 3 nodes/tick ×60 ticks, independent pre-freeze draws."""
    _require(type(seed) is int and 0<=seed<2**31 and regime in REGIMES and delay in DELAYS,"invalid generated scenario")
    rng=np.random.default_rng(seed)
    latent=rng.random(180)<.27
    signal=rng.normal(0,.19,180)
    feature_late=rng.random(180)<.18
    delay_noise=rng.integers(0,3,180)
    edge_late=rng.random((180,2))<.2
    edge_noise=rng.random(180)<.2
    events={"nodes":[],"edges":[],"features":[],"labels":[]}
    for i,label in enumerate(latent):
        tick=i//3+1
        ident=f"n{i}"
        shifted=regime=="shifted" and tick>=41
        signal_label=not label if shifted else bool(label)
        feature=float(np.clip((.7 if signal_label else .3)+signal[i],0,1))
        events["nodes"].append({"id":ident,"event":tick,"available":tick})
        events["features"].append({"node":ident,"effective":tick,"available":tick+int(feature_late[i]),"value":feature})
        if tick>1:
            # Deterministic prior tick source set; relationship changes only after test begins.
            count=(2 if signal_label else 0)
            if edge_noise[i]:
                count=1
            for j in range(count):
                source=(tick-2)*3+(i+j)%3
                events["edges"].append({"id":f"e{i}-{j}","src":f"n{source}","dst":ident,
                                        "event":tick,"available":tick+int(edge_late[i,j])})
        extra=8 if delay=="positive_delayed" and label else 0
        events["labels"].append({"node":ident,"event":tick+1,"available":tick+1+int(delay_noise[i])+extra,
                                 "value":int(label)})
    validate_events(events)
    return events


def issue_rows(events):
    """Build features from each node's own issue-time prefix. No future recomputation."""
    nodes,_,_,labels=validate_events(events)
    times=sorted({n["event"] for n in nodes.values()})
    prefixes=incremental_prefixes(events,times)
    rows=[]
    for ident,n in sorted(nodes.items(),key=lambda x:(x[1]["event"],x[0])):
        issue=n["event"]
        view=prefixes[issue]
        if ident not in view["nodes"]:
            continue  # late node was not issued in this generated study
        rev=view["revisions"].get(ident)
        neighbor=view["incoming_neighbor_mean"][ident]
        y=labels[ident]
        rows.append((issue,[view["degree"][ident],rev[2] if rev else 0.,neighbor if neighbor is not None else 0.,
                            float(rev is None),float(neighbor is None)],y["value"],y["available"]))
    _require(bool(rows),"no issued rows")
    return (np.asarray([r[0] for r in rows],dtype=int),np.asarray([r[1] for r in rows],dtype=float),
            np.asarray([r[2] for r in rows],dtype=int),np.asarray([r[3] for r in rows],dtype=int))


def run_trial(events,*,seed=0):
    """Frozen train and calibration stages; no test labels read into fitted model or quantiles."""
    tick,x,y,available=issue_rows(events)
    train=(tick>=1)&(tick<=20)&(available<=CLOCKS["train_freeze"])
    cal=(tick>=21)&(tick<=40)&(available<=CLOCKS["calibration_freeze"])
    test=(tick>=41)&(tick<=60)
    _require(int(train.sum())>=10 and set(y[train])=={0,1} and test.any(),"insufficient observed train/test support")
    scaler=StandardScaler().fit(x[train])
    model=LogisticRegression(max_iter=1000,random_state=seed).fit(scaler.transform(x[train]),y[train])
    pc=model.predict_proba(scaler.transform(x[cal]))[:,1] if cal.any() else np.empty(0)
    pt=model.predict_proba(scaler.transform(x[test]))[:,1]
    q={str(alpha):thresholds(y[cal],pc,alpha) for alpha in ALPHAS}
    h=hashlib.sha256()
    for value in (scaler.mean_,scaler.scale_,model.coef_,model.intercept_):
        h.update(np.ascontiguousarray(value,dtype=np.float64).tobytes())
    fit_hash=h.hexdigest()
    q_hash=hashlib.sha256(json.dumps(q,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    evaluated=available[test]<=CLOCKS["evaluation"]
    results={}
    for alpha in ALPHAS:
        key=str(alpha)
        results[key]={m:selective_metrics(prediction_sets(pt,q[key],m),y[test],evaluated) for m in ("marginal","class_conditional")}
    return {"fit_sha256":fit_hash,"calibration_sha256":q_hash,"thresholds":q,
            "support":{"issued_train":int(np.sum((tick>=1)&(tick<=20))),"train_known":int(train.sum()),
                       "train_positive":int(np.sum(y[train]==1)),"issued_calibration":int(np.sum((tick>=21)&(tick<=40))),
                       "calibration_known":int(cal.sum()),"calibration_positive":int(np.sum(y[cal]==1)),
                       "issued_test":int(test.sum()),"test_known":int(evaluated.sum()),
                       "test_known_positive":int(np.sum(y[test][evaluated]==1))},
            "evaluations":results,"decision_valid":False}


def finite_rank_witness():
    """All rotations of one exchangeable distinct-score toy set; no training."""
    data=np.array([.1,.2,.3,.4,.5])
    result={}
    for alpha in ALPHAS:
        covered=0
        for i in range(len(data)):
            q=conformal_quantile(np.delete(data,i),alpha,min_support=1)
            covered+=int(data[i]<=q["threshold"])
        result[str(alpha)]={"rotations":len(data),"covered":covered,"coverage":covered/len(data)}
    return result


def run_campaign():
    records=[]
    for seed in SEEDS:
        for delay in DELAYS:
            for regime in REGIMES:
                events=generate_events(seed=seed,regime=regime,delay=delay)
                row={"seed":seed,"delay":delay,"regime":regime,"status":"complete"}
                try:
                    row["result"]=run_trial(events,seed=seed)
                except ValueError as exc:
                    row.update(status="unsupported",reason=str(exc))
                records.append(row)
    completed=[r for r in records if r["status"]=="complete"]
    pairs=[]
    for seed in SEEDS:
        for delay in DELAYS:
            group=[r for r in completed if r["seed"]==seed and r["delay"]==delay]
            if len(group)==2:
                a,b=group
                _require(a["result"]["fit_sha256"]==b["result"]["fit_sha256"] and
                         a["result"]["calibration_sha256"]==b["result"]["calibration_sha256"],
                         "post-regime perturbation changed frozen fit/calibration")
                pairs.append({"seed":seed,"delay":delay,"frozen_fit_and_calibration_equal":True})
    summary={}
    for regime in REGIMES:
        for delay in DELAYS:
            group=[r["result"] for r in completed if r["regime"]==regime and r["delay"]==delay]
            for method in ("marginal","class_conditional"):
                for alpha in ALPHAS:
                    rows=[r["evaluations"][str(alpha)][method] for r in group]
                    def mean(values):
                        v=[x for x in values if x is not None]
                        return float(np.mean(v)) if v else None
                    summary[f"{regime}:{delay}:{method}:{alpha}"]={
                        "n_trials":len(rows),"oracle_coverage_mean":mean([r["generated_latent_oracle"]["coverage"] for r in rows]),
                        "known_coverage_mean":mean([r["known_only"]["coverage"] for r in rows]),
                        "singleton_rate_mean":mean([r["singleton_rate"] for r in rows]),
                        "oracle_singleton_error_mean":mean([r["generated_latent_oracle"]["singleton_error"] for r in rows])}
    return {"version":VERSION,"seeds":list(SEEDS),"regimes":list(REGIMES),"delays":list(DELAYS),"alphas":list(ALPHAS),
            "clocks":CLOCKS,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "completed_trials":len(completed),"planned_trials":len(records),"frozen_pair_checks":pairs,
            "finite_rank_witness":finite_rank_witness(),"records":records,"sensitivity":summary,
            "decision_valid":False,
            "note":"Generated synthetic score sets only. Split conformal finite rank requires exchangeability of suitable examples; temporal shift and delayed label selection do not establish it. No real graph performance or operational claim."}
