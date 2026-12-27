"""Aggregate-only review budget and analyst economics, never casework."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.btcx.policy_audit import review_weights, unknown_label_bounds  # noqa: E402
from quantai.btcx.ranking_prevalence import observed_prior, ranking  # noqa: E402

MAX_BYTES = 262144
MAX_N_BATCH = 50000
MAX_N_TOTAL = 100000
PIN = re.compile(r"[a-f0-9]{64}\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}\Z")


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def keys(d, fields, label):
    require(isinstance(d, dict) and set(d) == set(fields), label + ": exact keys required")


def integer(x, lo, hi, label):
    require(type(x) is int and lo <= x <= hi, label + ": bounded integer required")
    return x


def pin(x):
    return isinstance(x, str) and bool(PIN.fullmatch(x))


def unique(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out, "duplicate input key")
        out[k] = v
    return out


def load_input(path, expected):
    require(path.is_file() and not path.is_symlink(), "ordinary local file required")
    with path.open("rb") as f:
        body = f.read(MAX_BYTES+1)
    require(len(body) <= MAX_BYTES, "bounded input size")
    digest = hashlib.sha256(body).hexdigest()
    require(expected is None or (pin(expected) and expected == digest), "input pin mismatch")
    d = json.loads(body.decode("utf-8"), object_pairs_hook=unique,
                   parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite input")))
    return d, digest


def encode(x):
    if isinstance(x, Fraction):
        return {"exact": str(x), "value": float(x)}
    if isinstance(x, dict):
        return {k:encode(v) for k,v in x.items()}
    if isinstance(x, (list, tuple)):
        return [encode(v) for v in x]
    return x


def check_settings(s):
    keys(s, {"available_minutes", "max_review_count", "initial_review_minutes",
             "negative_review_extra_minutes", "capacity_mode", "analyst_cents_per_hour",
             "negative_review_extra_nonlabor_cents", "score_floor_bp", "target_prevalence_bp"},
         "budget settings")
    for k, lo, hi in (("available_minutes", 0, 1000000), ("max_review_count", 0, MAX_N_BATCH),
                      ("initial_review_minutes", 1, 1440), ("negative_review_extra_minutes", 0, 1440),
                      ("analyst_cents_per_hour", 0, 10000000),
                      ("negative_review_extra_nonlabor_cents", 0, 10000000),
                      ("score_floor_bp", 0, 10000)):
        integer(s[k],lo,hi,k)
    require(s["capacity_mode"] in {"initial_only", "reserve_all_negative_followups"},
            "unknown review capacity choice")
    priors = s["target_prevalence_bp"]
    require(isinstance(priors, list) and 1 <= len(priors) <= 10
            and all(type(x) is int and 1 <= x <= 9999 for x in priors)
            and len(set(priors)) == len(priors), "fixed unique prevalence scenario list required")
    return s


def validate_histogram(b):
    keys(b, {"batch", "histogram"}, "aggregate review batch")
    require(isinstance(b["batch"], str) and NAME.fullmatch(b["batch"]),
            "ordinary non-identifying batch label required")
    hist = b["histogram"]
    require(isinstance(hist, list) and 1 <= len(hist) <= 100, "bounded histogram required")
    rows = []
    last = 10001
    n = 0
    for h in hist:
        keys(h, {"score_bp", "known_positive", "known_negative", "unknown"}, "score bin")
        score = integer(h["score_bp"], 0, 10000, "score_bp")
        require(score < last, "descending unique score bins required")
        p,z,u = [integer(h[k],0,MAX_N_BATCH,k) for k in ("known_positive","known_negative","unknown")]
        require(p+z+u>0, "empty score bin")
        n += p+z+u
        last = score
        rows.append((score,p,z,u))
    require(n <= MAX_N_BATCH,"batch resource cap")
    return rows


def trap_pr(curve):
    """Explicit origin (recall=0, precision=1), then trapezoids over descending ties."""
    prev_r,prev_p = Fraction(0),Fraction(1)
    area = Fraction(0)
    for row in curve:
        r,p = row["recall"],row["precision"]
        area += (r-prev_r)*(prev_p+p)/2
        prev_r,prev_p = r,p
    return area


def rank_summary(rows, priors):
    p = tuple(r[1] for r in rows)
    n = tuple(r[2] for r in rows)
    if min(sum(p),sum(n)) == 0:
        return {"status":"withheld_insufficient_known_class_support","observed":None,
                "prior_sensitivity":[]}
    def evaluate(q):
        out = ranking(p,n,q)
        return {"prevalence":q,"average_precision":out["average_precision"],
                "trapezoidal_pr_area":trap_pr(out["curve"]),"roc_auc":out["roc_auc"]}
    return {"status":"known_label_descriptive",
            "observed":evaluate(observed_prior(p,n)),
            "prior_sensitivity":[evaluate(Fraction(q,10000)) for q in priors]}


def allocate(rows, s):
    per=s["initial_review_minutes"]
    if s["capacity_mode"]=="reserve_all_negative_followups":
        per+=s["negative_review_extra_minutes"]
    capacity=min(s["max_review_count"],s["available_minutes"]//per)
    eligible=sum(p+z+u for score,p,z,u in rows if score>=s["score_floor_bp"])
    chosen=min(eligible,capacity)
    left=chosen
    weights=[]
    for score,p,z,u in rows:
        count=p+z+u
        included=min(count,left) if score>=s["score_floor_bp"] else 0
        weights.append(Fraction(included,count))
        left-=included
    require(left==0,"budget conservation")
    return {"analyst_slot_capacity":capacity,"eligible_score_count":eligible,
            "review_count":chosen,"weights":weights}


def native_marginals(rows, fractions, eligible_cut=None, review_count=None):
    # Bounded expansion of histogram counts only; no individual identifier,
    # wallet or transaction record ever admitted. Reuse the existing exact
    # boundary-tie semantics/unknown assignment routine.
    labels=np.concatenate([np.repeat(np.array([1,0,-1]), [p,z,u]) for _,p,z,u in rows])
    scores=np.concatenate([np.full(p+z+u, q/10000) for q,p,z,u in rows])
    w=np.concatenate([np.full(p+z+u,float(f)) for (_,p,z,u),f in zip(rows,fractions)])
    if review_count is not None:
        eligible=scores>=eligible_cut/10000
        native=np.zeros(len(scores))
        native[eligible]=review_weights(scores[eligible],review_count)
        require(np.max(np.abs(native-w)) <= 1e-12,"native tie weights inconsistent")
    return unknown_label_bounds(labels,w)


def mass(rows, weights):
    tp=sum((w*p for (_,p,_,_),w in zip(rows,weights)),Fraction(0))
    fp=sum((w*n for (_,_,n,_),w in zip(rows,weights)),Fraction(0))
    unknown=sum((w*u for (_,_,_,u),w in zip(rows,weights)),Fraction(0))
    return tp,fp,unknown


def economics(s, k, tp, fp, unknown):
    # More unknown positives means fewer negative reviews. Endpoints are sharp
    # under freely varying binary labels for these fixed marginal probabilities.
    initial=Fraction(k*s["initial_review_minutes"])
    fp_lo,fp_hi=fp,fp+unknown
    minutes_lo=initial+fp_lo*s["negative_review_extra_minutes"]
    minutes_hi=initial+fp_hi*s["negative_review_extra_minutes"]
    wage=Fraction(s["analyst_cents_per_hour"],60)
    labor_lo,labor_hi=minutes_lo*wage,minutes_hi*wage
    add=s["negative_review_extra_nonlabor_cents"]
    cost_lo,cost_hi=labor_lo+fp_lo*add,labor_hi+fp_hi*add
    return {"initial_review_minutes":initial,"total_minutes_lower":minutes_lo,
            "total_minutes_upper":minutes_hi,
            "expected_minutes_budget_exceeded_possible":minutes_hi>s["available_minutes"],
            "all_reviews_negative_minutes_cap":k*(s["initial_review_minutes"]+s["negative_review_extra_minutes"]),
            "all_negative_conservative_cap_exceeds_budget":k*(s["initial_review_minutes"]+s["negative_review_extra_minutes"])>s["available_minutes"],
            "analyst_cost_cents_lower":labor_lo,"analyst_cost_cents_upper":labor_hi,
            "extra_negative_handling_cents_lower":fp_lo*add,
            "extra_negative_handling_cents_upper":fp_hi*add,
            "total_modeled_cost_cents_lower":cost_lo,"total_modeled_cost_cents_upper":cost_hi,
            "ratio_cost_to_expected_positive_cents_lower":cost_lo/(tp+unknown) if tp+unknown else None,
            "ratio_cost_to_expected_positive_cents_upper":cost_hi/tp if tp else None,
            "ratio_undefined_possible":tp==0,
            "ratio_scope":"Ratio of expected counts under fixed hypothetical handling cost, not expected individual-case ratio or verified error harm."}


def queue_summary(rows,weights,s,native_cut=None,k=None):
    n=sum(p+z+u for _,p,z,u in rows)
    p=sum(p for _,p,_,_ in rows)
    z=sum(z for _,_,z,_ in rows)
    u=sum(u for _,_,_,u in rows)
    tp,fp,unk=mass(rows,weights)
    budget=tp+fp+unk
    require(budget.denominator==1,"integer total review capacity required")
    k_int=int(budget)
    bounds=native_marginals(rows,weights,native_cut,k)
    if budget:
        require(abs(bounds["expected_precision_lower"]-float(tp/budget))<1e-10
                and abs(bounds["expected_precision_upper"]-float((tp+unk)/budget))<1e-10,
                "native precision bound mismatch")
    return {"n":n,"known_positive":p,"known_negative":z,"unknown":u,
            "known_label_coverage":Fraction(p+z,n),"known_prevalence":Fraction(p,p+z) if p+z else None,
            "population_prevalence_lower":Fraction(p,n),"population_prevalence_upper":Fraction(p+u,n),
            "review_count":k_int,"unreviewed_count":n-k_int,"expected_known_positive_reviewed":tp,
            "expected_known_negative_reviewed":fp,"expected_unknown_reviewed":unk,
            "known_only_precision_ratio":tp/(tp+fp) if tp+fp else None,
            "known_positive_expected_recall":tp/p if p else None,
            "known_f1_ratio_of_expected_counts":2*tp/(tp+fp+p) if p else None,
            "all_population_expected_precision_lower":tp/budget if budget else None,
            "all_population_expected_precision_upper":(tp+unk)/budget if budget else None,
            "expected_recall_assignment_bounds_conditional_on_positive_support":bounds,
            "unknown_assignment_may_have_no_positives":p==0,
            "economic_scenarios":economics(s,k_int,tp,fp,unk),
            "no_actual_case_decision":True}


def compare_same_unknown(rows, weights, random_weights, s):
    d=[a-b for a,b in zip(weights,random_weights)]
    known_delta=sum((w*p for (_,p,_,_),w in zip(rows,d)),Fraction(0))
    lower=known_delta+sum((min(w,0)*u for (_,_,_,u),w in zip(rows,d)),Fraction(0))
    upper=known_delta+sum((max(w,0)*u for (_,_,_,u),w in zip(rows,d)),Fraction(0))
    per_negative=Fraction(s["analyst_cents_per_hour"]*s["negative_review_extra_minutes"],60)+s["negative_review_extra_nonlabor_cents"]
    # Equal count -> delta negative count = -delta positive count; base
    # reviewer cost equal. Shared unknown assignment, not independent extrema.
    return {"expected_positive_review_delta_lower":lower,"expected_positive_review_delta_upper":upper,
            "expected_negative_review_delta_lower":-upper,"expected_negative_review_delta_upper":-lower,
            "modeled_cost_delta_cents_lower":-upper*per_negative,
            "modeled_cost_delta_cents_upper":-lower*per_negative,
            "known_positive_review_delta":known_delta,
            "strict_positive_marginal_yield_delta_over_assignments":lower>0,
            "scope":"Same unknown class assignments and fixed comparison review count; descriptive marginal-expectation bounds, not confidence intervals."}


def evaluate(d, independent_pin=False):
    keys(d, {"schema","mode","chain","unit","feature_timing","permissions","settings","batches"},"input")
    require(d["schema"]=="quantai-aggregate-review-economics-v1","unknown schema")
    require(d["mode"] in {"generated_illustrative","authorized_local_aggregate_declaration"},
            "unknown input mode")
    require(isinstance(d["chain"],str) and NAME.fullmatch(d["chain"]) and
            d["unit"]=="transaction","one declared chain and transaction-level aggregate scope required")
    keys(d["permissions"],{"source_rights_sha256","aggregate_release_sha256","frozen_budget_protocol_sha256"},
         "permissions")
    if d["mode"]=="generated_illustrative":
        require(d["feature_timing"]=="fictional_declared" and all(
            v is None for v in d["permissions"].values()),"generated mode cannot claim source rights")
    else:
        require(d["feature_timing"]=="retrospective_not_independently_verified" and independent_pin
                and all(pin(v) for v in d["permissions"].values()),
                "authorized aggregate declaration and retrospective-only timing required")
    s=check_settings(d["settings"])
    bs=d["batches"]
    require(isinstance(bs,list) and 1<=len(bs)<=20,"bounded disjoint-or-unverified batch list required")
    seen=set()
    out=[]
    n_total=0
    for b in bs:
        rows=validate_histogram(b)
        require(b["batch"] not in seen,"duplicate batch")
        seen.add(b["batch"])
        n=sum(p+z+u for _,p,z,u in rows)
        n_total+=n
        require(n_total<=MAX_N_TOTAL,"total resource cap")
        a=allocate(rows,s)
        k=a["review_count"]
        w=a.pop("weights")
        rw=[Fraction(k,n)]*len(rows)
        out.append({"batch":b["batch"],"capacity":a,
                    "rank_metrics":rank_summary(rows,s["target_prevalence_bp"]),
                    "score_queue":queue_summary(rows,w,s,s["score_floor_bp"],k),
                    "same_count_random_comparator":queue_summary(rows,rw,s),
                    "paired_unknown_assignment_delta_vs_random":compare_same_unknown(rows,w,rw,s)})
    return {"schema":"quantai-aggregate-review-economics-result-v1","mode":d["mode"],
            "chain":d["chain"],"unit":d["unit"],"feature_timing":d["feature_timing"],
            "batches":out,"pooled_result":None,"entity_identity_or_accuracy":None,
            "cross_chain_transfer":None,"actual_analyst_cost_measured":False,
            "real_casework":False,"legal_or_regulatory_clearance":False,"rights_authenticated":False,
            "registered_h3_modified":False,
            "note":"Aggregate research economics only; no actual transaction, entity, person, suspicion finding or enforcement decision."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--input-sha256")
    a=p.parse_args()
    try:
        d,digest=load_input(a.input,a.input_sha256)
        result=evaluate(d,independent_pin=a.input_sha256 is not None)
        print(json.dumps(encode({"input_sha256":digest,**result}),indent=2,allow_nan=False))
    except (ValueError,OSError,TypeError,KeyError,OverflowError) as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
