"""Generated label-selection weighting diagnostics; no real propensity identification."""

from __future__ import annotations

import hashlib
import itertools
from pathlib import Path

import numpy as np

VERSION="generated-selection-weighting-v1"
EPS=1e-6
METRICS=("prevalence","brier","clipped_log_loss","tp","fp","fn","tn")
MECHANISMS=("mcar","score_group_mar","label_dependent_oracle_mnar")
DRAWS=120


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _arrays(labels,scores):
    y,p=np.asarray(labels),np.asarray(scores,dtype=float)
    _require(y.ndim==1 and y.shape==p.shape and 0<len(y)<=10000 and np.isin(y,[-1,0,1]).all(),
             "bounded aligned labels -1/0/1 and scores required")
    _require(np.isfinite(p).all() and np.all((p>=0)&(p<=1)),"probability outside finite [0,1]")
    return y,p


def _propensity(pi,n):
    p=np.asarray(pi,dtype=float)
    _require(p.shape==(n,) and np.isfinite(p).all() and np.all((p>0)&(p<=1)),
             "positive propensity <=1 required; zero-positivity strata not identified")
    _require(np.all(p>=1e-6),"propensity below bounded numerical study floor")
    return p


def _losses(y,p):
    _require(np.isin(y,[0,1]).all(),"additive truth requires binary labels")
    a=np.clip(p,EPS,1-EPS)
    pred=p>=.5
    return np.column_stack([y,(p-y)**2,-(y*np.log(a)+(1-y)*np.log1p(-a)),
                            pred&(y==1),pred&(y==0),~pred&(y==1),~pred&(y==0)])


def additive_design_truth(labels,scores,true_pi,*,used_pi=None):
    """Exact finite-population HT mean expectation and design variance.

    Independent Bernoulli label-selection draws conditional on fixed latent
    labels/scores. Used propensities can differ from true propensities; then
    the expectation is generally biased. This is a generated-oracle diagnostic.
    """
    y,p=_arrays(labels,scores)
    true=_propensity(true_pi,len(y))
    used=true if used_pi is None else _propensity(used_pi,len(y))
    z=_losses(y,p)
    n=len(y)
    truth=z.mean(axis=0)
    expected=(true[:,None]/used[:,None]*z).sum(axis=0)/n
    variance=(true[:,None]*(1-true[:,None])/(used[:,None]**2)*z**2).sum(axis=0)/n**2
    return {k:{"finite_population_truth":float(a),"ht_design_expectation":float(b),
               "ht_design_bias":float(b-a),"ht_design_variance":float(v)}
            for k,a,b,v in zip(METRICS,truth,expected,variance)}


def _ratios(tp,fp,fn,tn):
    def ratio(a,b):
        return float(a/b) if b else None
    return {"precision":ratio(tp,tp+fp),"recall":ratio(tp,tp+fn),
            "f1":ratio(2*tp,2*tp+fp+fn),"specificity":ratio(tn,tn+fp)}


def _ess(weights):
    return float(weights.sum()**2/np.sum(weights**2)) if len(weights) else 0.


def weighted_evaluation(observed_labels,scores,used_pi):
    """Known-label observed, HT and Hájek summaries; nonlinear ratios not unbiased."""
    y,p=_arrays(observed_labels,scores)
    used=_propensity(used_pi,len(y))
    mask=y!=-1
    z=_losses(y[mask],p[mask])
    w=1/used[mask]
    weighted=(w[:,None]*z).sum(axis=0)
    ht=weighted/len(y)
    hajek=weighted/w.sum() if len(w) else None
    observed=z.mean(axis=0) if len(w) else None
    def values(v):
        return {k:float(x) for k,x in zip(METRICS,v)} if v is not None else None
    idx=np.minimum(np.floor(p*10).astype(int),9)
    reliability=[]
    ht_ece=0.
    hajek_ece=0.
    missing=False
    for i in range(10):
        pop=idx==i
        sel=pop&mask
        n=int(pop.sum())
        known=int(sel.sum())
        if not n:
            reliability.append({"bin":i,"population_n":0,"selected_n":0,
                                "population_score_mean":None,"ht_positive_fraction":None,"hajek_positive_fraction":None})
            continue
        mean=float(p[pop].mean())
        weight=1/used[sel]
        pos_sum=float(np.sum(weight*y[sel]))
        ht_fraction=pos_sum/n
        normalized=pos_sum/weight.sum() if known else None
        ht_ece+=n/len(y)*abs(mean-ht_fraction)
        if normalized is None:
            missing=True
        else:
            hajek_ece+=n/len(y)*abs(mean-normalized)
        reliability.append({"bin":i,"population_n":n,"selected_n":known,"population_score_mean":mean,
                            "ht_positive_fraction":ht_fraction,"hajek_positive_fraction":normalized})
    return {"population_n":len(y),"selected_n":int(mask.sum()),"selected_positive":int(np.sum(y==1)),
            "min_used_propensity":float(used.min()),"max_selected_weight":float(w.max()) if len(w) else None,
            "selected_weight_ess":_ess(w),"positive_weight_ess":_ess(w[y[mask]==1]),
            "negative_weight_ess":_ess(w[y[mask]==0]),
            "observed_mean":values(observed),"ht_per_population_unit":values(ht),"hajek_mean":values(hajek),
            "weighted_threshold_ratios":_ratios(*weighted[3:]),
            "observed_threshold_ratios":_ratios(*z.sum(axis=0)[3:]),
            "reliability":reliability,"ht_ece_absolute_plugin":float(ht_ece),
            "hajek_ece_fixed_population_bins":None if missing else float(hajek_ece),
            "note":"HT additive means not clipped and need not lie in [0,1] for one draw. Hájek, ratios and ECE plugins nonlinear; empty populated bin prevents whole-bin Hájek ECE."}


def generated_population(seed=42):
    """Fixed 120 generated labels and scores, weak/inverted post relationship."""
    _require(type(seed) is int and 0<=seed<2**31,"invalid seed")
    rng=np.random.default_rng(seed)
    post=np.arange(120)>=60
    y=(rng.random(120)<np.where(post,.30,.16)).astype(int)
    p=np.clip(np.where(post,np.where(y==1,.30,.55),np.where(y==1,.75,.20))+rng.normal(0,.16,120),.001,.999)
    return y,p,post


def generated_propensities(y,p,post,mechanism):
    """Synthetic oracle mechanism, not an estimated propensity for real data."""
    y,p=_arrays(y,p)
    _require(np.isin(y,[0,1]).all() and np.asarray(post).shape==y.shape,"invalid latent scenario")
    if mechanism=="mcar":
        return np.full(len(y),.55)
    observable=.15+.65*p+.1*np.asarray(post,dtype=float)
    if mechanism=="score_group_mar":
        return observable
    if mechanism=="label_dependent_oracle_mnar":
        return .12+.45*p+.25*(y==0)
    raise ValueError("unknown selection mechanism")


def exact_mask_witness():
    """Enumerate all 2^5 Bernoulli masks and their exact joint probabilities."""
    y=np.array([1,0,1,0,1])
    p=np.array([.9,.2,.4,.8,.6])
    true=np.array([.15,.55,.3,.75,.9])
    wrong=np.full(5,.55)
    truth=additive_design_truth(y,p,true)
    misspecified=additive_design_truth(y,p,true,used_pi=wrong)
    vals=[]
    wrongvals=[]
    weights=[]
    normalized=[]
    for bits in itertools.product((0,1),repeat=5):
        mask=np.asarray(bits,dtype=bool)
        weight=float(np.prod(np.where(mask,true,1-true)))
        observed=np.where(mask,y,-1)
        a=weighted_evaluation(observed,p,true)
        b=weighted_evaluation(observed,p,wrong)
        vals.append([a["ht_per_population_unit"][k] for k in METRICS])
        wrongvals.append([b["ht_per_population_unit"][k] for k in METRICS])
        normalized.append(a["hajek_mean"]["prevalence"] if a["hajek_mean"] is not None else None)
        weights.append(weight)
    vals,wrongvals,weights=np.array(vals),np.array(wrongvals),np.array(weights)
    mean=weights@vals
    variance=weights@((vals-mean)**2)
    miss=weights@wrongvals
    _require(np.allclose(mean,[truth[k]["ht_design_expectation"] for k in METRICS],atol=1e-12),"HT exact expectation mismatch")
    _require(np.allclose(variance,[truth[k]["ht_design_variance"] for k in METRICS],atol=1e-12),"HT exact variance mismatch")
    _require(np.allclose(miss,[misspecified[k]["ht_design_expectation"] for k in METRICS],atol=1e-12),"misspecified exact expectation mismatch")
    valid=np.array([v is not None for v in normalized])
    hajek=float(sum(w*v for w,v in zip(weights,normalized) if v is not None)/weights[valid].sum())
    _require(abs(float(weights.sum())-1)<1e-12,"mask probability mass mismatch")
    return {"masks":len(weights),"probability_mass":float(weights.sum()),"additive_expectation_checks":len(METRICS),
            "additive_variance_checks":len(METRICS),"misspecified_expectation_checks":len(METRICS),
            "oracle_design":truth,"misspecified_design":misspecified,
            "hajek_prevalence_conditional_nonempty_expectation":hajek,
            "hajek_conditional_bias_vs_population":hajek-float(y.mean()),
            "empty_mask_probability":float(weights[~valid].sum()),"violations":0}


def _summary(samples,true_value):
    v=np.asarray([x for x in samples if x is not None],dtype=float)
    return {"defined_draws":len(v),"mean":float(v.mean()) if len(v) else None,
            "bias_vs_generated_population":float(v.mean()-true_value) if len(v) and true_value is not None else None,
            "conditional_mc_se_of_mean":float(v.std(ddof=1)/np.sqrt(len(v))) if len(v)>1 else None}


def run_generated_campaign(*,draws=DRAWS,seed=42):
    _require(type(draws) is int and 2<=draws<=200,"bounded 2–200 mask draws required")
    y,p,post=generated_population(seed)
    rng=np.random.default_rng(seed+1000)
    uniforms=rng.random((draws,len(y)))
    records=[]
    for mechanism in MECHANISMS:
        pi=generated_propensities(y,p,post,mechanism)
        used={"oracle_ht":pi,"assumed_mcar_ht":np.full(len(y),pi.mean()),
              "observable_only_ht":generated_propensities(y,p,post,"score_group_mar"),
              "truncated_ht":np.maximum(pi,.25)}
        selected=uniforms<pi
        for window,mask in (("pre",~post),("post",post)):
            yy,pp,true=y[mask],p[mask],pi[mask]
            z=_losses(yy,pp)
            true_metrics={k:float(v) for k,v in zip(METRICS,z.mean(axis=0))}
            true_metrics["f1"]=_ratios(*z.sum(axis=0)[3:])["f1"]
            estimators={name:{k:[] for k in ("prevalence","brier","clipped_log_loss","f1")} for name in
                        ("observed_only","oracle_ht","oracle_hajek","assumed_mcar_ht","observable_only_ht","truncated_ht")}
            esses=[]
            example=None
            for d in range(draws):
                obs=np.where(selected[d,mask],yy,-1)
                oracle=weighted_evaluation(obs,pp,true)
                if example is None:
                    example=oracle
                esses.append(oracle["selected_weight_ess"])
                for name,v,ratio in (("observed_only",oracle["observed_mean"],oracle["observed_threshold_ratios"]),
                                     ("oracle_ht",oracle["ht_per_population_unit"],oracle["weighted_threshold_ratios"]),
                                     ("oracle_hajek",oracle["hajek_mean"],oracle["weighted_threshold_ratios"])):
                    for k in ("prevalence","brier","clipped_log_loss"):
                        estimators[name][k].append(v[k] if v is not None else None)
                    estimators[name]["f1"].append(ratio["f1"])
                for name in ("assumed_mcar_ht","observable_only_ht","truncated_ht"):
                    r=weighted_evaluation(obs,pp,used[name][mask])
                    for k in ("prevalence","brier","clipped_log_loss"):
                        estimators[name][k].append(r["ht_per_population_unit"][k])
                    estimators[name]["f1"].append(r["weighted_threshold_ratios"]["f1"])
            records.append({"mechanism":mechanism,"window":window,"population_n":len(yy),"true_positive":int(yy.sum()),
                            "estimators":{name:{k:_summary(v,true_metrics[k]) for k,v in metrics.items()}
                                          for name,metrics in estimators.items()},
                            "generated_truth":true_metrics,
                            "analytic_ht_design":{name:additive_design_truth(yy,pp,true,used_pi=u[mask]) for name,u in used.items()},
                            "oracle_ess_mean":float(np.mean(esses)),"first_draw_aggregate_diagnostics":example})
    return {"version":VERSION,"seed":seed,"draws":draws,"population_n":len(y),
            "source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "records":records,"exact_mask_witness":exact_mask_witness(),"decision_valid":False,
            "note":"Generated latent population and conditional independent Bernoulli masks, same uniforms across mechanisms. Known oracle MNAR propensity is simulation-only, not estimable from ordinary observed labels. No real performance or operational claim."}
