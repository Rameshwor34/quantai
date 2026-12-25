"""Population calibration partial identification from aggregate unknown-score moments.

No real holdout access. Unknown-score bins must be explicitly supplied; known-only
checkpoint calibration summaries cannot identify these quantities.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

VERSION="unknown-score-calibration-bounds-v1"
MAX_UNKNOWN=1000
MAX_TOTAL=2_000_000
KEYS={"lower","upper","known_n","known_positive","known_score_sum","known_squared_score_sum",
      "known_brier_sum","unknown_n","unknown_score_sum","unknown_squared_score_sum"}


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _count(value,name):
    _require(type(value) is int and 0<=value<=MAX_TOTAL,f"{name} must be bounded nonnegative integer")
    return value


def _finite(value,name):
    _require(type(value) in (int,float) and math.isfinite(value),f"{name} must be finite numeric")
    return float(value)


def _inside(v,lo,hi,n,message):
    tolerance=1e-9*max(1,n)
    _require(lo-tolerance<=v<=hi+tolerance,message)


def _moment_bounds(n,score,lower,upper):
    if n==0:
        return 0.,0.
    return score*score/n,(lower+upper)*score-n*lower*upper


def _score_moments(n,s,q,lower,upper,name):
    s=_finite(s,name+" score sum")
    q=_finite(q,name+" squared score sum")
    _inside(s,n*lower,n*upper,n,name+" score sum outside bin")
    if n==0:
        _require(s==0 and q==0,name+" empty moments must be zero")
        return
    lo,hi=_moment_bounds(n,s,lower,upper)
    _inside(q,lo,hi,n,name+" squared-score moment infeasible")


def validate_bins(bins):
    """Validate fixed-decile support and first/second moments, no raw scores."""
    _require(isinstance(bins,list) and len(bins)==10,"ten fixed reliability bins required")
    total=unknown=0
    for i,b in enumerate(bins):
        _require(isinstance(b,dict) and set(b)==KEYS and type(b["lower"]) in (int,float) and
                 type(b["upper"]) in (int,float) and b["lower"]==i/10 and b["upper"]==(i+1)/10,
                 "fixed reliability bin schema/geometry mismatch")
        n=_count(b["known_n"],"known_n")
        p=_count(b["known_positive"],"known_positive")
        u=_count(b["unknown_n"],"unknown_n")
        _require(p<=n,"known positives exceed known support")
        lower,upper=b["lower"],b["upper"]
        sk,qk=b["known_score_sum"],b["known_squared_score_sum"]
        su,qu=b["unknown_score_sum"],b["unknown_squared_score_sum"]
        _score_moments(n,sk,qk,lower,upper,"known")
        _score_moments(u,su,qu,lower,upper,"unknown")
        loss=_finite(b["known_brier_sum"],"known Brier sum")
        _inside(loss,0,n,n,"known Brier sum outside support")
        if n==0:
            _require(loss==0,"empty known Brier must be zero")
        # L=Q+P−2*S_positive. Verify inferred class score masses and
        # relaxed conditional second-moment constraints within the fixed bin.
        sp=(qk+p-loss)/2
        sn=sk-sp
        _inside(sp,p*lower,p*upper,n,"known positive score mass infeasible")
        _inside(sn,(n-p)*lower,(n-p)*upper,n,"known negative score mass infeasible")
        if n:
            lo1,hi1=_moment_bounds(p,sp,lower,upper)
            lo0,hi0=_moment_bounds(n-p,sn,lower,upper)
            _inside(qk,lo1+lo0,hi1+hi0,n,"known class-conditioned squared moment infeasible")
        total+=n+u
        unknown+=u
    _require(0<total<=MAX_TOTAL and unknown<=MAX_UNKNOWN,"aggregate exceeds bounded support budget")
    return total,unknown


def _allocation_dp(lower_costs,upper_costs):
    """Min/max additive objective for each exact number of unknown positives."""
    lower=np.array([0.])
    upper=np.array([0.])
    for lo,hi in zip(lower_costs,upper_costs):
        size=len(lower)+len(lo)-1
        newlo=np.full(size,np.inf)
        newhi=np.full(size,-np.inf)
        for j,(a,b) in enumerate(zip(lo,hi)):
            target=slice(j,j+len(lower))
            newlo[target]=np.minimum(newlo[target],lower+a)
            newhi[target]=np.maximum(newhi[target],upper+b)
        lower,upper=newlo,newhi
    return lower,upper


def _prior_range(unknown,positive_count_range):
    if positive_count_range is None:
        return 0,unknown
    _require(isinstance(positive_count_range,(list,tuple)) and len(positive_count_range)==2,
             "unknown positive-count range must have two integer endpoints")
    low,high=positive_count_range
    _require(type(low) is int and type(high) is int and 0<=low<=high<=unknown,
             "unknown positive-count range outside support")
    return low,high


def population_calibration_bounds(bins,*,positive_count_range=None):
    """Exact binned ECE extrema, conservative Brier bounds, fixed unknown count range.

    Unknown-label counts may be allocated arbitrarily across bins. Brier bounds
    additionally respect score sums and squared sums, but relax unknown
    class-conditional score-moment assignment. No missing-at-random assumption.
    """
    total,unknown=validate_bins(bins)
    low,high=_prior_range(unknown,positive_count_range)
    ece_cost=[]
    brier_low=[]
    brier_high=[]
    known_n=known_p=0
    score_sum=known_score_sum=known_brier_sum=known_ece_sum=0.
    for b in bins:
        n,p,u=b["known_n"],b["known_positive"],b["unknown_n"]
        sk,su,qu=b["known_score_sum"],b["unknown_score_sum"],b["unknown_squared_score_sum"]
        lower,upper=b["lower"],b["upper"]
        j=np.arange(u+1,dtype=float)
        ece_cost.append(np.abs(sk+su-(p+j)))
        # Feasible positive score mass given unknown total S and count j.
        smin=np.maximum(j*lower,su-(u-j)*upper)
        smax=np.minimum(j*upper,su-(u-j)*lower)
        brier_low.append(np.maximum(0,qu+j-2*smax))
        brier_high.append(np.minimum(u,qu+j-2*smin))
        known_n+=n
        known_p+=p
        score_sum+=sk+su
        known_score_sum+=sk
        known_brier_sum+=b["known_brier_sum"]
        known_ece_sum+=abs(sk-p)
    el,eh=_allocation_dp(ece_cost,ece_cost)
    bl,bh=_allocation_dp(brier_low,brier_high)
    mean_score=score_sum/total
    prev_lo,prev_hi=(known_p+low)/total,(known_p+high)/total
    known=None if not known_n else {"n":known_n,"positive":known_p,"prevalence":known_p/known_n,
              "mean_probability":known_score_sum/known_n,"ece":known_ece_sum/known_n,
              "brier_score":known_brier_sum/known_n,
              "calibration_in_large_signed_bias":(known_score_sum-known_p)/known_n}
    return {"version":VERSION,"n":total,"known_n":known_n,"unknown_n":unknown,
            "unknown_positive_count_range":[low,high],"known_only":known,
            "all_score_mean_probability":mean_score,"population_prevalence_bounds":[prev_lo,prev_hi],
            "population_calibration_in_large_signed_bias_bounds":[mean_score-prev_hi,mean_score-prev_lo],
            "population_ece_bounds":[float(el[low:high+1].min()/total),float(eh[low:high+1].max()/total)],
            "population_brier_relaxed_bounds":[float((known_brier_sum+bl[low:high+1].min())/total),
                                               float((known_brier_sum+bh[low:high+1].max())/total)],
            "decision_valid":False,
            "note":"ECE bounds sharp over unknown-positive bin count allocations. Brier relaxed score-mass bounds need not be attainable. Declared count constraints are scenarios, not estimated population prevalence."}


def prior_odds_mean_envelope(bins,*,source_prior,target_prior):
    """Mean transformed probability bounds under hypothetical label-prior odds correction.

    q(p)=r*p/(1+(r−1)*p). Jensen and the interval chord bound each bin's
    transformed mean using only its score mean. This is not a new calibration
    fit and assumes the chosen prior shift externally.
    """
    total,_=validate_bins(bins)
    source=_finite(source_prior,"source prior")
    target=_finite(target_prior,"target prior")
    _require(1e-6<=source<=1-1e-6 and 1e-6<=target<=1-1e-6,
             "priors must be in bounded open interval [1e-6,1−1e-6]")
    r=(target/(1-target))/(source/(1-source))
    def transform(p):
        # Stable positive denominator even for p near one and r small.
        return r*p/((1-p)+r*p)
    lo=hi=0.
    for b in bins:
        n=b["known_n"]+b["unknown_n"]
        if not n:
            continue
        lower,upper=b["lower"],b["upper"]
        m=(b["known_score_sum"]+b["unknown_score_sum"])/n
        m=min(upper,max(lower,m))
        chord=transform(lower)+(transform(upper)-transform(lower))*(m-lower)/(upper-lower)
        jensen=transform(m)
        lo+=n*min(chord,jensen)
        hi+=n*max(chord,jensen)
    return {"version":"prior-odds-mean-envelope-v1","source_prior":source,"target_prior":target,
            "odds_multiplier":r,"transformed_mean_probability_bounds":[lo/total,hi/total],
            "curvature":"linear" if r==1 else "concave" if r>1 else "convex",
            "note":"Conditional prior-odds correction only; source calibration and stable label-conditional score distributions not established. No exact transformed calibration or empirical prediction claim."}


def generated_bins(scores,labels):
    """Synthetic fixture helper; emits moments/counts only, no raw scores/labels."""
    p,y=np.asarray(scores,dtype=float),np.asarray(labels)
    _require(p.ndim==1 and y.shape==p.shape and np.isfinite(p).all() and np.all((p>=0)&(p<=1))
             and np.isin(y,[-1,0,1]).all(),"invalid generated scores/labels")
    idx=np.minimum(np.floor(p*10).astype(int),9)
    rows=[]
    for i in range(10):
        known=(idx==i)&(y!=-1)
        unknown=(idx==i)&(y==-1)
        a,b=p[known],p[unknown]
        rows.append({"lower":i/10,"upper":(i+1)/10,"known_n":len(a),"known_positive":int(np.sum(y[known]==1)),
                     "known_score_sum":float(a.sum()),"known_squared_score_sum":float(np.sum(a*a)),
                     "known_brier_sum":float(np.sum((a-y[known])**2)),"unknown_n":len(b),
                     "unknown_score_sum":float(b.sum()),"unknown_squared_score_sum":float(np.sum(b*b))})
    return rows


def exhaustive_synthetic_witness():
    """Enumerate every latent assignment of seven unknown labels; compare envelopes."""
    p=np.array([.04,.24,.55,.83,.02,.08,.22,.29,.54,.57,.96])
    y=np.array([0,1,1,0,-1,-1,-1,-1,-1,-1,-1])
    bins=generated_bins(p,y)
    unknown=np.flatnonzero(y==-1)
    idx=np.minimum(np.floor(p*10).astype(int),9)
    results={}
    for name,condition in (("unconstrained",None),("exact_three",[3,3])):
        bounds=population_calibration_bounds(bins,positive_count_range=condition)
        ece=[]
        brier=[]
        for assign in itertools.product((0,1),repeat=len(unknown)):
            if condition is not None and sum(assign)!=condition[0]:
                continue
            truth=y.copy()
            truth[unknown]=assign
            ece.append(sum(abs(float(p[idx==i].sum()-truth[idx==i].sum())) for i in range(10))/len(p))
            brier.append(float(np.mean((p-truth)**2)))
        _require(np.allclose([min(ece),max(ece)],bounds["population_ece_bounds"],atol=1e-12),"synthetic ECE extrema mismatch")
        lo,hi=bounds["population_brier_relaxed_bounds"]
        _require(all(lo-1e-10<=b<=hi+1e-10 for b in brier),"synthetic Brier containment violation")
        results[name]={"assignments":len(ece),"exact_ece_range":[min(ece),max(ece)],
                       "exact_brier_range":[min(brier),max(brier)],"bounds":bounds,"violations":0}
    shifts={}
    for target in (.1,.2,.4):
        r=prior_odds_mean_envelope(bins,source_prior=.2,target_prior=target)
        ratio=r["odds_multiplier"]
        actual=float(np.mean(ratio*p/((1-p)+ratio*p)))
        lo,hi=r["transformed_mean_probability_bounds"]
        _require(lo-1e-10<=actual<=hi+1e-10,"synthetic prior-odds envelope violation")
        shifts[str(target)]={"actual_transformed_mean":actual,"envelope":r}
    return {"version":"generated-unknown-score-witness-v1","nodes":len(p),"unknown":len(unknown),
            "assignment_witnesses":results,"prior_shift_witnesses":shifts,
            "decision_valid":False,"note":"Generated scores only. No known-only checkpoint, real holdout, training or operation."}
