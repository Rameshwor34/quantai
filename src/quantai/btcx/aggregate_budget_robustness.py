"""Bounded non-operational toy review-budget frontier under unknown-label concentration."""

from __future__ import annotations

import itertools

import numpy as np

VERSION="aggregate-budget-concentration-v1"
MAX_UNKNOWN=60
MAX_BUDGET=30
MAX_ALLOCATIONS=2500


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _int(value,low,high,label):
    _require(type(value) is int and low<=value<=high,f"{label} outside integer bounds")
    return value


def _range(value,total,label):
    if value is None:
        return 0,total
    _require(isinstance(value,(list,tuple)) and len(value)==2,label+" must have two endpoints")
    lo=_int(value[0],0,total,label)
    hi=_int(value[1],lo,total,label)
    return lo,hi


def validate_scenario(steps,*,budget,positive_count_range=None):
    """Ordered score-tie group counts; no individual scores or rows accepted."""
    _require(isinstance(steps,list) and 1<=len(steps)<=6,"provide 1–6 time steps")
    budget=_int(budget,1,MAX_BUDGET,"fixed budget")
    names=set()
    total_n=total_u=total_p=0
    caps=[]
    ranges=[]
    for step in steps:
        _require(isinstance(step,dict) and set(step)=={"name","cap","unknown_positive_range","groups"},
                 "step schema mismatch")
        name=step["name"]
        _require(isinstance(name,str) and 0<len(name)<=80 and name.strip()==name and name not in names,
                 "invalid/duplicate step name")
        names.add(name)
        groups=step["groups"]
        _require(isinstance(groups,list) and 1<=len(groups)<=12,"provide 1–12 ordered tie groups")
        p=n=u=0
        for g in groups:
            _require(isinstance(g,dict) and set(g)=={"known_positive","known_negative","unknown"},"tie group schema mismatch")
            pp,nn,uu=(_int(g[k],0,100_000,k) for k in ("known_positive","known_negative","unknown"))
            _require(pp+nn+uu>0,"empty tie group")
            p+=pp
            n+=nn
            u+=uu
        cap=_int(step["cap"],0,min(p+n+u,MAX_BUDGET),"per-step cap")
        limits=_range(step["unknown_positive_range"],u,"per-step unknown-positive range")
        total_n+=p+n+u
        total_u+=u
        total_p+=p
        caps.append(cap)
        ranges.append(limits)
    _require(total_n<=100_000 and total_u<=MAX_UNKNOWN,"scenario exceeds resource limits")
    _require(sum(caps)>=budget,"fixed budget exceeds combined caps")
    requested=_range(positive_count_range,total_u,"global unknown-positive range")
    lo=max(requested[0],sum(r[0] for r in ranges))
    hi=min(requested[1],sum(r[1] for r in ranges))
    _require(lo<=hi,"global and per-step positive constraints are incompatible")
    return {"total_n":total_n,"total_unknown":total_u,"known_positive":total_p,"caps":caps,
            "local_ranges":ranges,"global_feasible_range":[lo,hi],"budget":budget}


def tie_weights(groups,budget):
    """Uniform marginal probability at boundary ties, all high groups first."""
    _require(type(budget) is int and 0<=budget<=sum(sum(g.values()) for g in groups),"budget outside group capacity")
    remaining=budget
    weights=[]
    for g in groups:
        size=sum(g.values())
        slots=min(remaining,size)
        weights.append(slots/size)
        remaining-=slots
    return weights


def _profile(step,budget,*,other=None):
    groups=step["groups"]
    w=tie_weights(groups,budget)
    if other is not None:
        # Contrast is candidate minus reference on the same unknown labels.
        w=[a-b for a,b in zip(w,tie_weights(groups,other))]
    known=sum(x*g["known_positive"] for x,g in zip(w,groups))
    unknown=np.asarray(sorted(x for x,g in zip(w,groups) for _ in range(g["unknown"])),dtype=float)
    lo=np.r_[0.,np.cumsum(unknown)]
    hi=np.r_[0.,np.cumsum(unknown[::-1])]
    minimum,maximum=_range(step["unknown_positive_range"],len(unknown),"per-step unknown-positive range")
    lo[:minimum]=np.inf
    lo[maximum+1:]=np.inf
    hi[:minimum]=-np.inf
    hi[maximum+1:]=-np.inf
    return known,lo,hi


def _dp(profiles):
    """Exact min/max additive expected positive yield for each total unknown-positive count."""
    low=np.array([0.])
    high=np.array([0.])
    known=0.
    for k,a,b in profiles:
        known+=k
        size=len(low)+len(a)-1
        new_low=np.full(size,np.inf)
        new_high=np.full(size,-np.inf)
        for j,(lower,upper) in enumerate(zip(a,b)):
            if not np.isfinite(lower):
                continue
            target=slice(j,j+len(low))
            new_low[target]=np.minimum(new_low[target],low+lower)
            new_high[target]=np.maximum(new_high[target],high+upper)
        low,high=new_low,new_high
    return known,low+known,high+known


def _allocation_check(allocation,meta):
    _require(isinstance(allocation,(tuple,list)) and len(allocation)==len(meta["caps"]),"allocation must align with steps")
    for x,cap in zip(allocation,meta["caps"]):
        _int(x,0,cap,"allocation")
    _require(sum(allocation)==meta["budget"],"allocation must use exact fixed budget")


def _report(profiles,meta):
    known,low,high=_dp(profiles)
    lo,hi=meta["global_feasible_range"]
    counts=np.arange(lo,hi+1)
    feasible=np.isfinite(low[lo:hi+1])&np.isfinite(high[lo:hi+1])
    _require(feasible.any(),"no feasible unknown allocation")
    counts=counts[feasible]
    low=low[counts]
    high=high[counts]
    denom=meta["known_positive"]+counts
    support=denom>0
    yl,yh=float(low.min()),float(high.max())
    return {"known_positive_expected_review":float(known),
            "latent_expected_positive_yield_bounds":[yl,yh],
            "latent_expected_precision_bounds":[yl/meta["budget"],yh/meta["budget"]],
            "latent_expected_recall_bounds":[float(np.min(low[support]/denom[support])),float(np.max(high[support]/denom[support]))] if support.any() else None,
            "feasible_total_unknown_positive_counts":counts.tolist(),
            "recall_undefined_count_values":counts[~support].tolist()}


def _weights_summary(steps,allocation):
    out=[]
    for step,budget in zip(steps,allocation):
        groups=step["groups"]
        weights=tie_weights(groups,budget)
        out.append({"step":step["name"],"budget":budget,
                    "tie_group_marginal_review_weights":weights,
                    "expected_known_positive":sum(w*g["known_positive"] for w,g in zip(weights,groups)),
                    "expected_known_negative":sum(w*g["known_negative"] for w,g in zip(weights,groups)),
                    "expected_unknown":sum(w*g["unknown"] for w,g in zip(weights,groups))})
    return out


def allocation_bounds(steps,allocation,*,budget,positive_count_range=None):
    meta=validate_scenario(steps,budget=budget,positive_count_range=positive_count_range)
    _allocation_check(allocation,meta)
    return {"allocation":list(allocation),"support":meta,
            "per_step":_weights_summary(steps,allocation),
            "bounds":_report([_profile(s,b) for s,b in zip(steps,allocation)],meta),
            "note":"Sharp expected yield bounds under fixed marginal tie probabilities and allowed label counts; not empirical performance."}


def compare_allocations(steps,reference,candidate,*,budget,positive_count_range=None):
    """Candidate minus reference, with the same latent labels and fixed review count."""
    meta=validate_scenario(steps,budget=budget,positive_count_range=positive_count_range)
    _allocation_check(reference,meta)
    _allocation_check(candidate,meta)
    a=_report([_profile(s,b) for s,b in zip(steps,reference)],meta)
    b=_report([_profile(s,k) for s,k in zip(steps,candidate)],meta)
    delta=_report([_profile(s,k,other=r) for s,k,r in zip(steps,candidate,reference)],meta)
    lo,hi=delta["latent_expected_positive_yield_bounds"]
    al,ah=a["latent_expected_positive_yield_bounds"]
    bl,bh=b["latent_expected_positive_yield_bounds"]
    return {"reference":list(reference),"candidate":list(candidate),"delta_candidate_minus_reference":delta,
            "naive_independent_yield_difference_interval":[bl-ah,bh-al],
            "both_delta_signs_possible":bool(lo<0<hi),
            "note":"Shared unknown-label truth across allocations; signed marginal differences, not independent extrema subtraction."}


def enumerate_allocations(caps,budget):
    """Enumerate exact-budget allocations; resource gate before any frontier computation."""
    rows=[]
    def visit(i,left,prefix):
        if i==len(caps):
            if left==0:
                rows.append(tuple(prefix))
                _require(len(rows)<=MAX_ALLOCATIONS,"candidate allocation budget exceeded")
            return
        lower=max(0,left-sum(caps[i+1:]))
        for v in range(lower,min(left,caps[i])+1):
            visit(i+1,left-v,prefix+[v])
    visit(0,budget,[])
    return rows


def budget_frontier(steps,*,budget,positive_count_range=None):
    """Exhaustive finite toy frontier; no operational optimization or model selection."""
    meta=validate_scenario(steps,budget=budget,positive_count_range=positive_count_range)
    candidates=enumerate_allocations(meta["caps"],budget)
    profiles=[[_profile(step,k) for k in range(cap+1)] for step,cap in zip(steps,meta["caps"])]
    rows=[]
    for allocation in candidates:
        result=_report([profiles[i][b] for i,b in enumerate(allocation)],meta)
        lo,hi=result["latent_expected_positive_yield_bounds"]
        rows.append({"allocation":list(allocation),"worst_case_yield":lo,"best_case_yield":hi,
                     "known_positive_expected_review":result["known_positive_expected_review"]})
    objectives=("worst_case_yield","best_case_yield","known_positive_expected_review")
    values=np.array([[r[k] for k in objectives] for r in rows])
    optimum={}
    for i,name in enumerate(objectives):
        maximum=float(values[:,i].max())
        optimum[name]={"value":maximum,"tied_allocations":[r["allocation"] for j,r in enumerate(rows) if abs(values[j,i]-maximum)<=1e-12]}
    frontier=[]
    for i,row in enumerate(rows):
        dominated=np.any(np.all(values>=values[i]-1e-12,axis=1)&np.any(values>values[i]+1e-12,axis=1))
        if not dominated:
            frontier.append(row)
    return {"version":VERSION,"support":meta,"candidate_allocations":len(rows),"all_allocations":rows,
            "objective_extrema":optimum,"nondominated_allocations":frontier,"decision_valid":False,
            "note":"Toy finite mathematical frontier over declared aggregate groups and count constraints; not a real review policy recommendation or registered decision."}


def synthetic_scenario():
    """Three generated steps and eight unknown labels, no raw data."""
    def group(p,n,u):
        return {"known_positive":p,"known_negative":n,"unknown":u}
    return [{"name":"step1","cap":3,"unknown_positive_range":[0,2],"groups":[group(1,0,2),group(0,1,1),group(1,1,0)]},
            {"name":"step2","cap":3,"unknown_positive_range":[1,3],"groups":[group(0,1,1),group(1,0,2),group(0,1,0)]},
            {"name":"step3","cap":2,"unknown_positive_range":[0,2],"groups":[group(1,0,1),group(0,1,1)]}]


def exhaustive_synthetic_witness():
    steps=synthetic_scenario()
    budget=4
    positive_range=[3,4]
    frontier=budget_frontier(steps,budget=budget,positive_count_range=positive_range)
    meta=frontier["support"]
    assignments=[]
    for bits in itertools.product((0,1),repeat=meta["total_unknown"]):
        counts=[sum(bits[:3]),sum(bits[3:6]),sum(bits[6:])]
        if 3<=sum(bits)<=4 and all(lower<=c<=upper for c,(lower,upper) in zip(counts,meta["local_ranges"])):
            assignments.append(bits)
    def latent_yield(allocation,bits):
        cursor=0
        tp=0.
        for step,k in zip(steps,allocation):
            for group,w in zip(step["groups"],tie_weights(step["groups"],k)):
                u=group["unknown"]
                tp+=w*(group["known_positive"]+sum(bits[cursor:cursor+u]))
                cursor+=u
        return tp
    checks=0
    for row in frontier["all_allocations"]:
        allocation=row["allocation"]
        vals=[latent_yield(allocation,a) for a in assignments]
        r=allocation_bounds(steps,allocation,budget=budget,positive_count_range=positive_range)["bounds"]
        recall=[v/(meta["known_positive"]+sum(a)) for v,a in zip(vals,assignments)]
        _require(np.allclose(r["latent_expected_positive_yield_bounds"],[min(vals),max(vals)],atol=1e-12),
                 "toy expected yield envelope mismatch")
        _require(np.allclose(r["latent_expected_precision_bounds"],[min(vals)/budget,max(vals)/budget],atol=1e-12),
                 "toy precision envelope mismatch")
        _require(np.allclose(r["latent_expected_recall_bounds"],[min(recall),max(recall)],atol=1e-12),
                 "toy recall envelope mismatch")
        checks+=3
    reference=[2,2,0]
    candidate=[1,1,2]
    contrast=compare_allocations(steps,reference,candidate,budget=budget,positive_count_range=positive_range)
    delta=[latent_yield(candidate,a)-latent_yield(reference,a) for a in assignments]
    _require(np.allclose(contrast["delta_candidate_minus_reference"]["latent_expected_positive_yield_bounds"],[min(delta),max(delta)],atol=1e-12),
             "toy shared-label delta envelope mismatch")
    checks+=1
    return {"version":"generated-budget-concentration-witness-v1","unknown_label_assignments":len(assignments),
            "allocations":frontier["candidate_allocations"],"envelope_checks":checks,
            "violations":0,"frontier":frontier,"shared_label_contrast":contrast,"decision_valid":False}
