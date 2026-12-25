"""Exact generated ranking prevalence standardization, not registered H3."""
from __future__ import annotations

import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path

VERSION = "generated-ranking-prevalence-v1"
REFERENCE = Fraction(1, 10)
FACTORS = ("prevalence", "positive_shape", "negative_shape")


def _counts(values):
    result = tuple(values)
    if not 1 <= len(result) <= 100 or any(type(v) is not int or not 0 <= v <= 1_000_000 for v in result):
        raise ValueError("bounded nonnegative integer tie counts required")
    if sum(result) == 0:
        raise ValueError("both class-conditional supports required")
    return result


def _hist(positive, negative):
    p, n = _counts(positive), _counts(negative)
    if len(p) != len(n):
        raise ValueError("same descending score bins required")
    return p, n


def _prior(value):
    if type(value) is int:
        value = Fraction(value)
    if not isinstance(value, Fraction) or not 0 < value < 1:
        raise ValueError("exact prevalence strictly between zero and one required")
    return value


def observed_prior(positive, negative):
    p, n = _hist(positive,negative)
    return Fraction(sum(p),sum(p)+sum(n))


def ranking(positive, negative, target_prior):
    """Descending score ties, exact weighted step AP and half-tie ROC AUC.

    Fixed class-conditional distributions transported to target prior. Not
    calibrated probabilities. Empty bins omitted; no-positive/negative support fails.
    """
    p,n = _hist(positive,negative)
    q = _prior(target_prior)
    pp, nn = sum(p), sum(n)
    cp, cn, ap, wins = 0, 0, Fraction(0), 0
    curve = []
    below = nn
    for idx,(a,b) in enumerate(zip(p,n)):
        below -= b
        wins += a*(2*below+b)
        cp += a
        cn += b
        if not a+b:
            continue
        tpr, fpr = Fraction(cp,pp), Fraction(cn,nn)
        precision = q*tpr/(q*tpr+(1-q)*fpr)
        ap += Fraction(a,pp)*precision
        curve.append({"bin":idx,"recall":tpr,"false_positive_rate":fpr,"precision":precision})
    return {"roc_auc":Fraction(wins,2*pp*nn),"average_precision":ap,
            "prevalence":q,"curve":curve}


def replica_histograms(positive, negative, target_prior):
    """Exact minimal class-multiplier replication (integer arithmetic only)."""
    p,n = _hist(positive,negative)
    q = _prior(target_prior)
    # x*P / (x*P + y*N) = q.
    ratio = q*sum(n)/((1-q)*sum(p))
    x,y = ratio.numerator,ratio.denominator
    out_p,out_n = tuple(x*v for v in p),tuple(y*v for v in n)
    _hist(out_p,out_n)
    return out_p,out_n


def _factorial(pre,post,fine):
    old_p,old_n = _hist(*pre)
    new_p,new_n = _hist(*post)
    if len(old_p) != len(new_p):
        raise ValueError("common score-bin vocabulary required")
    q0,q1 = observed_prior(*pre),observed_prior(*post)
    names = FACTORS if fine else ("prevalence","class_conditional_shape")
    count = len(names)
    table = {}
    for mask in itertools.product((0,1), repeat=count):
        q = (q0,q1)[mask[0]]
        p = (old_p,new_p)[mask[1]]
        n = (old_n,new_n)[mask[2] if fine else mask[1]]
        table[mask] = ranking(p,n,q)["average_precision"]
    attribution = [Fraction(0) for _ in names]
    paths = list(itertools.permutations(range(count)))
    for order in paths:
        state = [0]*count
        for i in order:
            before = table[tuple(state)]
            state[i] = 1
            attribution[i] += table[tuple(state)]-before
    attribution = [x/len(paths) for x in attribution]
    delta = table[(1,)*count]-table[(0,)*count]
    residual = delta-sum(attribution)
    if residual:
        raise AssertionError("attribution accounting failed")
    return {"factors":list(names),"factorial_ap":{"".join(map(str,k)):v for k,v in table.items()},
            "path_count":len(paths),"attribution":dict(zip(names,attribution)),
            "observed_ap_change":delta,"exact_residual":residual}


def compare(pre,post,reference=REFERENCE):
    q = _prior(reference)
    p0,n0 = _hist(*pre)
    p1,n1 = _hist(*post)
    if len(p0) != len(p1):
        raise ValueError("common score-bin vocabulary required")
    old=ranking(p0,n0,observed_prior(p0,n0))
    new=ranking(p1,n1,observed_prior(p1,n1))
    old_ref=ranking(p0,n0,q)
    new_ref=ranking(p1,n1,q)
    observed_delta=new["average_precision"]-old["average_precision"]
    standardized_delta=new_ref["average_precision"]-old_ref["average_precision"]
    return {"pre":old,"post":new,"pre_at_reference":old_ref,"post_at_reference":new_ref,
            "observed_ap_change":observed_delta,"standardized_ap_change":standardized_delta,
            "auc_change":new["roc_auc"]-old["roc_auc"],
            "ranking_sign_reversal":observed_delta*standardized_delta<0,
            "two_factor":_factorial(pre,post,False),"three_factor":_factorial(pre,post,True)}


def _encode(x):
    if isinstance(x,Fraction):
        return {"exact":str(x),"value":float(x)}
    if isinstance(x,dict):
        return {k:_encode(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):
        return [_encode(v) for v in x]
    return x


def run_generated_campaign():
    pre=((8,2),(2,8))
    regimes={
        "prior_only":((8,2),(38,152)),
        "shape_only":((9,1),(1,9)),
        "opposed_prior_shape":((9,1),(19,171)),
        "same_direction_worse":((6,4),(76,114)),
        "tie_heavy":((4,4,2),(2,5,3)),
    }
    out={}
    for name,post in regimes.items():
        before=pre if name!="tie_heavy" else ((4,5,1),(3,2,5))
        out[name]=compare(before,post)
    priors=(Fraction(1,100),Fraction(1,20),Fraction(1,10),Fraction(1,2),Fraction(9,10))
    # Exhaustive small histograms: every nonempty binary-class count vector.
    hist=[x for x in itertools.product(range(3),repeat=3) if sum(x)]
    checks=0
    for p,n in itertools.product(hist,repeat=2):
        previous=None
        auc=None
        for q in priors:
            rank=ranking(p,n,q)
            rp,rn=replica_histograms(p,n,q)
            replicated=ranking(rp,rn,observed_prior(rp,rn))
            if rank!=replicated:
                raise AssertionError("integer replication identity failed")
            if auc is not None and rank["roc_auc"]!=auc:
                raise AssertionError("AUC prior invariance failed")
            if previous is not None and rank["average_precision"]<previous:
                raise AssertionError("AP monotonicity failed")
            previous=rank["average_precision"]
            auc=rank["roc_auc"]
            checks+=1
    fixture={"pre":pre,"regimes":regimes,"reference":str(REFERENCE),"priors":[str(x) for x in priors],
             "exhaustive_count_values":[0,1,2],"exhaustive_bins":3}
    return _encode({"protocol":VERSION,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "fixture_config_sha256":hashlib.sha256(json.dumps(fixture,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                    "scope":"generated aggregate count histograms only, no real data or H3 adjustment",
                    "caveat":"prior transport assumes unchanged class-conditional score distributions; factorial attribution is descriptive and not causal",
                    "ordered_bins":"highest score first; ties remain grouped; both-class support required",
                    "reference_prevalence":REFERENCE,"regimes":out,
                    "exact_checks":{"histogram_pairs":len(hist)**2,"priors_per_pair":len(priors),"replication_checks":checks,
                                    "auc_invariance_checks":len(hist)**2*(len(priors)-1),
                                    "ap_monotonicity_checks":len(hist)**2*(len(priors)-1),"violations":0}})
