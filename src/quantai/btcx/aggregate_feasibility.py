"""Mathematical feasibility of externally supplied aggregate classification metrics.

No raw-score reconstruction, registered holdout reading or model fitting.
"""

from __future__ import annotations

import itertools
import math

import numpy as np
from sklearn.metrics import average_precision_score

from quantai.btcx.calibration_receipt import _validate_support, verify_pair
from quantai.btcx.protocol import binary_metrics

VERSION="aggregate-classification-feasibility-v1"
METRIC_KEYS={"n","n_illicit","top_k","precision_illicit","recall_illicit","f1_illicit",
             "pr_auc_illicit","recall_at_top_k"}
TOL=1e-8


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _close(a,b,label):
    _require(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),f"{label} mismatch")


def _integer(value,label):
    _require(math.isfinite(value) and abs(value-round(value))<=1e-7,f"{label} cannot be an integer count")
    return round(value)


def rank_bounds(bin_counts):
    """AP/top-k envelopes from descending score bins with unknown within-bin rank/ties.

    Each entry is (positive,negative). Bins are non-overlapping and sorted
    highest first. The AP lower uses negatives first, individually ranked
    positives. The upper places all positives tied before negatives.
    These are valid relaxed bounds, not proof of raw probability feasibility.
    """
    counts=list(bin_counts)
    _require(all(type(p) is int and type(n) is int and p>=0 and n>=0 for p,n in counts),
             "rank bin counts must be nonnegative integers")
    _require(sum(p+n for p,n in counts)<=2_000_000,"rank support exceeds resource bound")
    positives=sum(p for p,n in counts)
    if positives==0:
        return {"ap_bounds":[0.,0.],"top_k_recall_bounds":[0.,0.]}
    prior_n=prior_p=0
    ap_lo=ap_hi=0.
    top_lo=top_hi=0
    remaining=positives
    for p,n in counts:
        if p:
            ap_lo+=math.fsum((prior_p+j)/(prior_n+n+j) for j in range(1,p+1))
            ap_hi+=p*(prior_p+p)/(prior_n+p)
        slots=min(remaining,p+n)
        top_lo+=max(0,slots-n)
        top_hi+=min(slots,p)
        remaining-=slots
        prior_n+=p+n
        prior_p+=p
    return {"ap_bounds":[ap_lo/positives,ap_hi/positives],
            "top_k_recall_bounds":[top_lo/positives,top_hi/positives]}


def _check_rank(metrics,bounds,label):
    for field,key in (("pr_auc_illicit","ap_bounds"),("recall_at_top_k","top_k_recall_bounds")):
        lo,hi=bounds[key]
        _require(lo-TOL<=metrics[field]<=hi+TOL,f"{label}: {field} outside feasible ranking bounds")


def threshold_metric_feasibility(metrics):
    """Recover integer TP and, when identified, FP from support+precision+recall.

    A zero-TP row with zero precision leaves predicted-negative/positive
    counts undisclosed: FP is an interval [0, known negatives].
    """
    _require(isinstance(metrics,dict) and set(metrics)==METRIC_KEYS,"classification metric schema mismatch")
    n,p=metrics["n"],metrics["n_illicit"]
    _require(type(n) is int and type(p) is int and type(metrics["top_k"]) is int and
             0<=p<=n<=2_000_000 and metrics["top_k"]==p,"invalid classification support")
    for k in METRIC_KEYS-{"n","n_illicit","top_k"}:
        v=metrics[k]
        _require(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1,f"invalid metric {k}")
    pr,re=metrics["precision_illicit"],metrics["recall_illicit"]
    tp=_integer(p*re,"true positives from recall")
    _require(0<=tp<=p,"true positive count outside support")
    _close(re,tp/p if p else 0.,"recall")
    _close(metrics["f1_illicit"],2*pr*re/(pr+re) if pr+re else 0.,"harmonic F1")
    if tp:
        _require(pr>0,"positive TP requires positive precision")
        pred=_integer(tp/pr,"predicted positives from precision")
        fp=pred-tp
        _require(0<=fp<=n-p,"false positive count outside support")
        _close(pr,tp/(tp+fp),"precision")
        fp_bounds=[fp,fp]
        bounds=rank_bounds([(tp,fp),(p-tp,n-p-fp)])
    else:
        _require(pr==0,"zero TP requires zero precision")
        fp_bounds=[0,n-p]
        bounds=({"ap_bounds":[0.,0.],"top_k_recall_bounds":[0.,0.]} if p==0 else
                {"ap_bounds":[1.,1.],"top_k_recall_bounds":[1.,1.]} if p==n else
                {"ap_bounds":[0.,1.],"top_k_recall_bounds":[0.,1.]})
    _check_rank(metrics,bounds,"threshold partition")
    return {"n":n,"known_positive":p,"tp":tp,"fn":p-tp,"fp_bounds":fp_bounds,
            "tn_bounds":[n-p-fp_bounds[1],n-p-fp_bounds[0]],
            "threshold_partition_rank_bounds":bounds,
            "note":"FP interval is unidentified when TP=0; no raw-score inference."}


def exact_confusion_from_bins(metrics,quality):
    """Fixed .5 threshold falls at the boundary between bins 4 and 5."""
    inferred=threshold_metric_feasibility(metrics)
    _require(isinstance(quality,dict) and isinstance(quality.get("bins"),list) and len(quality["bins"])==10,
             "ten fixed reliability bins required")
    counts=[]
    for i,b in enumerate(quality["bins"]):
        _require(b["lower"]==i/10 and b["upper"]==(i+1)/10,"unexpected reliability bin geometry")
        count=b["n"]
        _require(type(count) is int and count>=0,"invalid reliability support")
        p=_integer(count*b["observed_fraction"],"reliability positive count") if count else 0
        _require(0<=p<=count,"invalid reliability positive count")
        counts.append((p,count-p))
    _require(sum(p+n for p,n in counts)==inferred["n"] and sum(p for p,n in counts)==inferred["known_positive"],
             "reliability/class support mismatch")
    tp=sum(p for p,n in counts[5:])
    fp=sum(n for p,n in counts[5:])
    fn=sum(p for p,n in counts[:5])
    tn=sum(n for p,n in counts[:5])
    _require(tp==inferred["tp"] and fn==inferred["fn"] and inferred["fp_bounds"][0]<=fp<=inferred["fp_bounds"][1],
             "fixed-threshold confusion contradicts aggregate metric")
    pr=tp/(tp+fp) if tp+fp else 0.
    re=tp/(tp+fn) if tp+fn else 0.
    _close(metrics["precision_illicit"],pr,"bin-reconstructed precision")
    _close(metrics["recall_illicit"],re,"bin-reconstructed recall")
    _close(metrics["f1_illicit"],2*pr*re/(pr+re) if pr+re else 0.,"bin-reconstructed F1")
    bounds=rank_bounds(reversed(counts))
    _check_rank(metrics,bounds,"reliability partition")
    slack=[]
    for field,key in (("pr_auc_illicit","ap_bounds"),("recall_at_top_k","top_k_recall_bounds")):
        lo,hi=bounds[key]
        slack.append(min(metrics[field]-lo,hi-metrics[field]))
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"rank_bounds":bounds,"minimum_rank_bound_slack":min(slack)}


def audit_aggregate(record,support,*,threshold=.5):
    """Validate one supplied aggregate run; support is declared, not independently sourced."""
    _require(type(threshold) in (int,float) and threshold==.5,"audit supports fixed .5 threshold only")
    _validate_support(support)
    _require(support["pooled"]["n"]>0,"nonempty pooled support required")
    verify_pair(record,support)  # checks binned moments/Brier feasibility and support arithmetic
    windows={}
    for name in ("pooled","pre_drift","post_drift"):
        if support[name]["n"]:
            windows[name]=exact_confusion_from_bins(record[name],record["probability_diagnostics"][name])
        else:
            windows[name]={"tp":0,"fp":0,"fn":0,"tn":0,"rank_bounds":None,"minimum_rank_bound_slack":None}
    for field in ("tp","fp","fn","tn"):
        _require(windows["pooled"][field]==windows["pre_drift"][field]+windows["post_drift"][field],
                 f"pooled/regime confusion additivity mismatch: {field}")
    rows={}
    for step,m in record["per_step"].items():
        rows[step]=threshold_metric_feasibility(m)
    accounting={}
    for name,lo,hi in (("pooled",35,49),("pre_drift",35,42),("post_drift",43,49)):
        group=[r for step,r in rows.items() if lo<=int(step)<=hi]
        tp=sum(r["tp"] for r in group)
        fn=sum(r["fn"] for r in group)
        fp_lo=sum(r["fp_bounds"][0] for r in group)
        fp_hi=sum(r["fp_bounds"][1] for r in group)
        exact=windows[name]
        _require(tp==exact["tp"] and fn==exact["fn"],f"{name} per-step true-positive/false-negative additivity mismatch")
        _require(fp_lo<=exact["fp"]<=fp_hi,f"{name} per-step false-positive interval contradicts bin total")
        accounting[name]={"per_step_tp_sum":tp,"per_step_fn_sum":fn,"per_step_fp_interval":[fp_lo,fp_hi],
                          "exact_fp_from_bins":exact["fp"],"steps_with_unidentified_fp":sum(r["fp_bounds"][0]!=r["fp_bounds"][1] for r in group)}
    return {"version":VERSION,"threshold":threshold,"all_checks_passed":True,"decision_valid":False,
            "windows":windows,"per_step_accounting":accounting,"per_step_rows_checked":len(rows),
            "note":"Aggregate feasibility only. Support is supplied; score order/values unreconstructed. AP/top-k bounds relax score-moment constraints and allow unknown within-bin ties. No H3 or performance claim."}


def exhaustive_rank_witness():
    """Enumerate all label orders and adjacent tie partitions within three tiny bins."""
    counts=[(1,1),(2,1),(0,2)]  # highest→lowest, total n=7
    candidates=[]
    for group,(pos,neg) in enumerate(counts):
        n=pos+neg
        rows=[]
        for y in sorted(set(itertools.permutations([1]*pos+[0]*neg))):
            for cuts in itertools.product((0,1),repeat=n-1):
                # All group scores lie strictly in their assigned reliability bin.
                ordinal=np.r_[0,np.cumsum(cuts)]
                scores=(.95-.3*group)-.02*ordinal
                rows.append((np.array(y,dtype=int),scores))
        candidates.append(rows)
    bounds=rank_bounds(counts)
    ap=[]
    top=[]
    for combination in itertools.product(*candidates):
        y=np.concatenate([a for a,b in combination])
        scores=np.concatenate([b for a,b in combination])
        metrics=binary_metrics(y,scores)
        ap.append(float(average_precision_score(y,scores)))
        top.append(metrics["recall_at_top_k"])
    _require(all(bounds["ap_bounds"][0]-TOL<=v<=bounds["ap_bounds"][1]+TOL for v in ap),"exhaustive AP envelope failed")
    _require(all(bounds["top_k_recall_bounds"][0]-TOL<=v<=bounds["top_k_recall_bounds"][1]+TOL for v in top),"exhaustive top-k envelope failed")
    return {"declared_bin_counts_high_to_low":counts,"nodes":7,"cases":len(ap),
            "observed_ap_range":[min(ap),max(ap)],"observed_top_k_recall_range":[min(top),max(top)],
            "analytic_bounds":bounds,"violations":0,"note":"Exhaustive within-bin rank and tie partitions on generated scores only."}
