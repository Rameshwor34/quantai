"""Exact paired threshold-policy bounds under unknown labels, from overlap counts."""

from __future__ import annotations

import itertools
import math

VERSION="paired-threshold-partial-id-v1"
CELLS=((0,0),(0,1),(1,0),(1,1))
METRICS=("precision","recall","f1","specificity","balanced_accuracy","mcc","fpr","fnr")
CONFUSION=("tp","fp","fn","tn")
MAX_STRATUM_UNKNOWN=40
MAX_TOTAL_UNKNOWN=100
MAX_TOTAL_N=2_000_000


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def validate_strata(strata,*,nesting=None):
    """Exactly four prediction-overlap cells per stratum; no raw predictions accepted."""
    _require(isinstance(strata,list) and 1<=len(strata)<=4,"provide 1–4 strata")
    _require(nesting in (None,"a_subset_b","b_subset_a"),"unsupported nesting declaration")
    names=set()
    normalized=[]
    total_unknown=total_n=0
    for row in strata:
        _require(isinstance(row,dict) and set(row)=={"name","cells"},"invalid stratum schema")
        name=row["name"]
        _require(isinstance(name,str) and 0<len(name)<=80 and name.strip()==name and name not in names,"invalid/duplicate stratum name")
        names.add(name)
        cells=row["cells"]
        _require(isinstance(cells,list) and len(cells)==4,"exactly four overlap cells required")
        by={}
        for c in cells:
            _require(isinstance(c,dict) and set(c)=={"a","b","known_positive","known_negative","unknown"},
                     "invalid overlap cell schema")
            a,b=c["a"],c["b"]
            _require(type(a) is int and type(b) is int and (a,b) in CELLS and (a,b) not in by,"invalid/duplicate prediction overlap key")
            values=tuple(c[k] for k in ("known_positive","known_negative","unknown"))
            _require(all(type(v) is int and 0<=v<=MAX_TOTAL_N for v in values),"invalid overlap count")
            by[a,b]=values
        arr=[by[k] for k in CELLS]
        u=sum(x[2] for x in arr)
        n=sum(sum(x) for x in arr)
        _require(0<n and u<=MAX_STRATUM_UNKNOWN,"stratum empty or exceeds unknown enumeration budget")
        if nesting:
            forbidden=(1,0) if nesting=="a_subset_b" else (0,1)
            _require(sum(by[forbidden])==0,"declared nested policies contradict overlap counts")
        total_unknown+=u
        total_n+=n
        normalized.append((name,arr))
    _require(total_unknown<=MAX_TOTAL_UNKNOWN and total_n<=MAX_TOTAL_N,"aggregate exceeds resource bounds")
    return normalized,total_unknown,total_n


def _range(total,positive_count_range):
    if positive_count_range is None:
        return 0,total
    _require(isinstance(positive_count_range,(list,tuple)) and len(positive_count_range)==2,
             "unknown-positive range must have two endpoints")
    lo,hi=positive_count_range
    _require(type(lo) is int and type(hi) is int and 0<=lo<=hi<=total,"unknown-positive range outside support")
    return lo,hi


def _confusion(cells,positive_unknown,policy):
    tp=fp=fn=tn=0
    for key,(p,n,u),j in zip(CELLS,cells,positive_unknown):
        positive=p+j
        negative=n+u-j
        if key[policy]:
            tp+=positive
            fp+=negative
        else:
            fn+=positive
            tn+=negative
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn}


def _metrics(c):
    tp,fp,fn,tn=(c[k] for k in CONFUSION)
    def ratio(x,y):
        return x/y if y else None
    precision=ratio(tp,tp+fp)
    recall=ratio(tp,tp+fn)
    specificity=ratio(tn,tn+fp)
    denom=(tp+fp)*(tp+fn)*(tn+fp)*(tn+fn)
    return {"precision":precision,"recall":recall,"f1":ratio(2*tp,2*tp+fp+fn),
            "specificity":specificity,"balanced_accuracy":(recall+specificity)/2 if recall is not None and specificity is not None else None,
            "mcc":(tp*tn-fp*fn)/math.sqrt(denom) if denom else None,
            "fpr":1-specificity if specificity is not None else None,
            "fnr":1-recall if recall is not None else None}


def _empty():
    return {"min":None,"max":None,"defined_assignments":0,"defined_count_configurations":0}


def _update(acc,value,weight):
    if value is None:
        return
    acc["min"]=value if acc["min"] is None else min(acc["min"],value)
    acc["max"]=value if acc["max"] is None else max(acc["max"],value)
    acc["defined_assignments"]+=weight
    acc["defined_count_configurations"]+=1


def _finish(acc,total_assignments):
    return {**acc,"undefined_assignments":total_assignments-acc["defined_assignments"],
            "all_assignments_defined":acc["defined_assignments"]==total_assignments}


def _enumerate(cells,lo,hi,*,profiles=False):
    """Enumerate integer unknown-positive cell counts, weighted by label multiplicity."""
    totals=0
    configs=0
    a_metrics={k:_empty() for k in METRICS}
    b_metrics={k:_empty() for k in METRICS}
    delta={k:_empty() for k in METRICS}
    conf_a={k:_empty() for k in CONFUSION}
    conf_b={k:_empty() for k in CONFUSION}
    conf_delta={k:_empty() for k in CONFUSION}
    unknown=[u for p,n,u in cells]
    chooses=[[math.comb(u,j) for j in range(u+1)] for u in unknown]
    profile={k:[_empty() for _ in range(sum(unknown)+1)] for k in METRICS} if profiles else None
    for j in itertools.product(*(range(u+1) for u in unknown)):
        count=sum(j)
        if not lo<=count<=hi:
            continue
        weight=math.prod(c[i] for c,i in zip(chooses,j))
        totals+=weight
        configs+=1
        ca,cb=_confusion(cells,j,0),_confusion(cells,j,1)
        ma,mb=_metrics(ca),_metrics(cb)
        for k in CONFUSION:
            _update(conf_a[k],ca[k],weight)
            _update(conf_b[k],cb[k],weight)
            _update(conf_delta[k],cb[k]-ca[k],weight)
        for k in METRICS:
            _update(a_metrics[k],ma[k],weight)
            _update(b_metrics[k],mb[k],weight)
            d=mb[k]-ma[k] if ma[k] is not None and mb[k] is not None else None
            _update(delta[k],d,weight)
            if profiles:
                _update(profile[k][count],d,weight)
    _require(totals>0,"no feasible unknown assignments")
    result={"unknown_positive_count_range":[lo,hi],"feasible_assignments":totals,
            "feasible_count_configurations":configs,
            "policy_a":{k:_finish(v,totals) for k,v in a_metrics.items()},
            "policy_b":{k:_finish(v,totals) for k,v in b_metrics.items()},
            "confusion_a":{k:_finish(v,totals) for k,v in conf_a.items()},
            "confusion_b":{k:_finish(v,totals) for k,v in conf_b.items()},
            "confusion_delta_b_minus_a":{k:_finish(v,totals) for k,v in conf_delta.items()},
            "paired_delta_b_minus_a":{}}
    for k,v in delta.items():
        row=_finish(v,totals)
        a,b=a_metrics[k],b_metrics[k]
        row["naive_independent_difference_interval"]=[b["min"]-a["max"],b["max"]-a["min"]] if a["min"] is not None and b["min"] is not None else None
        row["both_delta_signs_possible"]=v["min"] is not None and v["min"]<0<v["max"]
        result["paired_delta_b_minus_a"][k]=row
    return result,profile


def _macro(profile_groups,lo,hi,total_unknown):
    """Exact additive macro delta extrema under a shared global count constraint."""
    total_assignments=sum(math.comb(total_unknown,j) for j in range(lo,hi+1))
    result={}
    for metric in METRICS:
        dp=[(0.,0.,1)]
        for profile in profile_groups:
            rows=profile[metric]
            new=[(None,None,0)]*(len(dp)+len(rows)-1)
            for i,(amin,amax,aw) in enumerate(dp):
                if not aw:
                    continue
                for j,b in enumerate(rows):
                    bw=b["defined_assignments"]
                    if not bw:
                        continue
                    oldlo,oldhi,oldw=new[i+j]
                    candidate_lo=amin+b["min"]
                    candidate_hi=amax+b["max"]
                    new[i+j]=(candidate_lo if oldlo is None else min(oldlo,candidate_lo),
                              candidate_hi if oldhi is None else max(oldhi,candidate_hi),
                              oldw+aw*bw)
            dp=new
        feasible=[(a,b,w) for a,b,w in dp[lo:hi+1] if w]
        count=sum(w for a,b,w in feasible)
        g=len(profile_groups)
        result[metric]={"min":min(a for a,b,w in feasible)/g if feasible else None,
                        "max":max(b for a,b,w in feasible)/g if feasible else None,
                        "defined_assignments":count,"undefined_assignments":total_assignments-count,
                        "all_assignments_defined":count==total_assignments}
    return {"strata":len(profile_groups),"feasible_assignments":total_assignments,
            "macro_paired_delta_b_minus_a":result,
            "note":"Equal-weight macro difference across strata, only assignments with metric defined in every stratum; global latent-positive count constraint shared. No time-period independence assumption."}


def paired_policy_bounds(strata,*,positive_count_range=None,nesting=None):
    """Exact pooled and stratified partial identification from joint overlap counts."""
    rows,total_unknown,n=validate_strata(strata,nesting=nesting)
    lo,hi=_range(total_unknown,positive_count_range)
    pooled=[tuple(sum(cells[i][k] for name,cells in rows) for k in range(3)) for i in range(4)]
    pool,_=_enumerate(pooled,lo,hi)
    group_outputs=[]
    profiles=[]
    for name,cells in rows:
        u=sum(c[2] for c in cells)
        local_lo=max(0,lo-(total_unknown-u))
        local_hi=min(u,hi)
        c,p=_enumerate(cells,local_lo,local_hi,profiles=True)
        group_outputs.append({"name":name,"local_feasible_count_range":[local_lo,local_hi],"bounds":c})
        profiles.append(p)
    a_reviews=sum(sum(c) for key,c in zip(CELLS,pooled) if key[0])
    b_reviews=sum(sum(c) for key,c in zip(CELLS,pooled) if key[1])
    return {"version":VERSION,"n":n,"unknown":total_unknown,"unknown_positive_count_range":[lo,hi],
            "declared_nesting":nesting,"fixed_predicted_positive_a":a_reviews,"fixed_predicted_positive_b":b_reviews,
            "fixed_predicted_positive_delta_b_minus_a":b_reviews-a_reviews,
            "pooled":pool,"strata":group_outputs,"stratified_macro":_macro(profiles,lo,hi,total_unknown),
            "decision_valid":False,
            "note":"Exact discrete bounds conditional on supplied overlap counts. Common latent assignment shared by both policies. Undefined metrics excluded only from explicitly defined-case envelopes. Non-operational sensitivity, not an H3 result."}


def generated_strata(pred_a,pred_b,labels,groups):
    """Generated witness helper only; return no individual predictions or labels."""
    _require(len(pred_a)==len(pred_b)==len(labels)==len(groups),"generated arrays must align")
    result=[]
    for name in sorted(set(groups)):
        cells=[]
        for a,b in CELLS:
            counts=[0,0,0]
            for pa,pb,y,g in zip(pred_a,pred_b,labels,groups):
                _require(pa in (0,1) and pb in (0,1) and y in (-1,0,1),"invalid generated labels/predictions")
                if g==name and pa==a and pb==b:
                    counts[{1:0,0:1,-1:2}[y]]+=1
            cells.append({"a":a,"b":b,"known_positive":counts[0],"known_negative":counts[1],"unknown":counts[2]})
        result.append({"name":name,"cells":cells})
    return result


def exhaustive_synthetic_witness():
    """Exhaustively enumerate eight unknown labels in generated two-stratum example."""
    a=[1,0,1,0,0,1, 1,0,1,0,0,1]
    b=[1,1,0,0,1,1, 1,1,0,0,1,1]
    y=[1,0,-1,-1,-1,-1, 1,0,-1,-1,-1,-1]
    groups=["early"]*6+["late"]*6
    strata=generated_strata(a,b,y,groups)
    report=paired_policy_bounds(strata,positive_count_range=[3,5])
    unknown=[i for i,v in enumerate(y) if v==-1]
    pooled={k:[] for k in METRICS}
    macro={k:[] for k in METRICS}
    singles={"a":{k:[] for k in METRICS},"b":{k:[] for k in METRICS}}
    feasible=0
    def direct(pred,truth,indices):
        tp=sum(pred[i]==1 and truth[i]==1 for i in indices)
        fp=sum(pred[i]==1 and truth[i]==0 for i in indices)
        fn=sum(pred[i]==0 and truth[i]==1 for i in indices)
        tn=sum(pred[i]==0 and truth[i]==0 for i in indices)
        return _metrics({"tp":tp,"fp":fp,"fn":fn,"tn":tn})
    for ass in itertools.product((0,1),repeat=len(unknown)):
        if not 3<=sum(ass)<=5:
            continue
        feasible+=1
        truth=y.copy()
        for i,v in zip(unknown,ass):
            truth[i]=v
        ma,mb=direct(a,truth,range(len(y))),direct(b,truth,range(len(y)))
        parts=[]
        for g in ("early","late"):
            idx=[i for i,x in enumerate(groups) if x==g]
            ga,gb=direct(a,truth,idx),direct(b,truth,idx)
            parts.append({k:gb[k]-ga[k] if ga[k] is not None and gb[k] is not None else None for k in METRICS})
        for k in METRICS:
            if ma[k] is not None:
                singles["a"][k].append(ma[k])
            if mb[k] is not None:
                singles["b"][k].append(mb[k])
            if ma[k] is not None and mb[k] is not None:
                pooled[k].append(mb[k]-ma[k])
            if all(p[k] is not None for p in parts):
                macro[k].append(sum(p[k] for p in parts)/2)
    comparisons=0
    for k in METRICS:
        for values,interval in ((pooled[k],report["pooled"]["paired_delta_b_minus_a"][k]),
                                 (macro[k],report["stratified_macro"]["macro_paired_delta_b_minus_a"][k]),
                                 (singles["a"][k],report["pooled"]["policy_a"][k]),
                                 (singles["b"][k],report["pooled"]["policy_b"][k])):
            _require(len(values)==interval["defined_assignments"],"synthetic defined-assignment count mismatch")
            if values:
                _require(math.isclose(min(values),interval["min"],abs_tol=1e-12) and
                         math.isclose(max(values),interval["max"],abs_tol=1e-12),"synthetic exact envelope mismatch")
                comparisons+=1
    return {"version":"generated-paired-threshold-witness-v1","nodes":len(y),"unknown":len(unknown),
            "feasible_assignments":feasible,"metric_envelope_checks":comparisons,"violations":0,
            "aggregate_receipt":report,"decision_valid":False,
            "note":"Generated overlapping policies only. No real graph, holdout, deployment or training."}
