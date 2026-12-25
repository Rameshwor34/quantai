"""Family-wise tail-forecast research inference on pinned synthetic returns.

Separate from previously registered campaign analysis. Inference is approximate,
conditional on fixed forecasts and a stationary, weakly dependent score-
difference process with a block length adequate to capture serial dependence.
No causal, real-market, or deployment claim follows from synthetic results.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import confidence
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.forecast import _forecast_arrays
from quantai.portfolio.tail_benchmarks import joint_var_es_score, tail_model_forecasts
from quantai.validate.inputs import bootstrap_settings, finite_vector

FAMILY_PROTOCOL = {
    "panel_ids": list(PANEL_HASHES),
    "windows": [60, 120],
    "alphas": [.9, .95],
    "common_warmup": 120,
    "ewma_decay": .94,
    "primary_block_len": 10,
    "sensitivity_block_lengths": [5, 10, 20],
    "n_boot": 1999,
    "seed": 42,
    "family_level": .05,
    "conditional_shift_sd_grid": [-.2, -.1, 0., .1, .2],
    "alternative": "two-sided mean historical-minus-ewma FZ0 score difference",
}


def paired_score_differences(first: pd.DataFrame, second: pd.DataFrame, *, alpha: float) -> dict:
    """Validate common realized observations and clock; do not drop invalid ES dates."""
    confidence(alpha)
    _forecast_arrays(first, alpha)
    _forecast_arrays(second, alpha)
    if not first.index.equals(second.index):
        raise ValueError("forecast pair must share exactly the same ordered evaluation labels")
    if not first["loss"].equals(second["loss"]):
        raise ValueError("forecast pair must share realized losses")
    for frame in (first, second):
        if frame.attrs.get("horizon_observations") != 1:
            raise ValueError("paired model must declare one-observation horizon")
        if "train_end" not in frame or not (frame["train_end"].to_numpy() < frame.index.to_numpy()).all():
            raise ValueError("paired model must declare a past-only training end")
    n_bad_a=int((first["es"] <= 0).sum())
    n_bad_b=int((second["es"] <= 0).sum())
    if n_bad_a or n_bad_b:
        return {"status":"unsupported_domain","n":len(first),
                "first_nonpositive_es":n_bad_a,"second_nonpositive_es":n_bad_b,
                "differences":None}
    a=joint_var_es_score(first,alpha=alpha)
    b=joint_var_es_score(second,alpha=alpha)
    return {"status":"computed","n":len(a),"first_nonpositive_es":0,"second_nonpositive_es":0,
            "first_mean":float(a.mean()),"second_mean":float(b.mean()),"differences":a-b}


def centered_whole_block_test(
    differences, *, block_len: int, n_boot: int=1999, seed: int=42,
    level: float=.05, shifts_sd=(-.2,-.1,0.,.1,.2),
) -> dict:
    """Approximate two-sided null-centered circular whole-block test.

    Under H0 E[d_t]=0, resample overlapping whole circular blocks of d-mean(d).
    Full blocks are kept, so the bootstrap length is ceil(n/b)*b; no evaluation
    date is discarded. The null mean statistic uses that explicit bootstrap
    length, which may differ from n by at most b-1. Plus-one Monte Carlo p
    counts absolute null means >= absolute observed mean. Basic intervals use
    the same centered null draws. These are marginal, not simultaneous.

    A shift-grid estimates rejection fractions *conditional on this empirical
    block distribution and an additive score-unit location shift*. It is not a
    prospective power study or a guarantee in nonstationary markets.
    """
    d=finite_vector(differences,"score differences")
    n=len(d)
    bootstrap_settings(n,n_boot,block_len,level)
    if n<2 or block_len>=n:
        raise ValueError("whole-block inference needs multiple observations and shorter blocks")
    shifts=np.asarray(shifts_sd,dtype=float)
    if shifts.ndim!=1 or not len(shifts) or not np.isfinite(shifts).all() or len(set(shifts))!=len(shifts):
        raise ValueError("shift grid must be finite, unique, and one dimensional")
    mean=float(d.mean())
    sd=float(d.std(ddof=1))
    k=math.ceil(n/block_len)
    record={"n":n,"block_len":block_len,"n_boot":n_boot,"bootstrap_observations":k*block_len,
            "mean_difference":mean,"sample_sd":sd,"level":level,
            "zero_differences":int((d==0).sum())}
    if np.all(d==d[0]):
        return {**record,"status":"identical_scores" if d[0]==0 else "degenerate_nonzero",
                "p_value":1. if d[0]==0 else None,"basic_interval":[0.,0.] if d[0]==0 else None,
                "standardized_effect":None,"conditional_shift_rejection":None}
    centered=d-mean
    blocks=centered[(np.arange(n)[:,None]+np.arange(block_len))%n].mean(axis=1)
    rng=np.random.default_rng(seed)
    draws=blocks[rng.integers(0,n,size=(n_boot,k))].mean(axis=1)
    if not np.isfinite(draws).all():
        raise ValueError("nonfinite block statistics")
    if np.all(draws==draws[0]):
        return {**record,"status":"degenerate_null_resampling","p_value":None,
                "basic_interval":None,"standardized_effect":mean/sd,
                "conditional_shift_rejection":None}
    p=(1+int((np.abs(draws)>=abs(mean)).sum()))/(n_boot+1)
    lo,hi=np.quantile(draws,[level/2,1-level/2])
    # Use precisely the plus-one p-value rule (tie inclusive) for each
    # bootstrap-shifted alternative instead of choosing a favourable cutoff.
    sorted_null=np.sort(np.abs(draws))
    power=[]
    for shift in shifts:
        abs_shifted=np.abs(draws+shift*sd)
        exceed=n_boot-np.searchsorted(sorted_null,abs_shifted,side="left")
        reject=(1+exceed)/(n_boot+1)<=level
        power.append({"shift_sd":float(shift),"shift_score_units":float(shift*sd),
                      "conditional_rejection_fraction":float(reject.mean())})
    return {**record,"status":"computed","p_value":float(p),
            "basic_interval":[float(mean-hi),float(mean-lo)],
            "standardized_effect":float(mean/sd),"conditional_shift_rejection":power}


def holm_family(p_values: dict[str,float|None], *, level: float=.05) -> dict[str,dict]:
    """Holm step-down family correction retaining unavailable tests at p=1.

    This preserves the predeclared denominator. For valid marginal p-values,
    Holm controls FWER without assuming independence across tests. Bootstrap
    approximate p-values do not inherit exact finite-sample control.
    """
    if not 0<level<1 or not p_values:
        raise ValueError("nonempty family and level in (0,1) required")
    if any(p is not None and (not np.isfinite(p) or not 0<=p<=1) for p in p_values.values()):
        raise ValueError("p-values must lie in [0,1] or be unavailable")
    ordered=sorted(p_values,key=lambda key:(1. if p_values[key] is None else p_values[key],key))
    m=len(ordered)
    out={}
    running=0.
    for i,key in enumerate(ordered):
        p=p_values[key]
        included=1. if p is None else p
        running=max(running,min(1.,(m-i)*included))
        out[key]={"raw_p":p,"family_input_p":included,"adjusted_p":running,
                  "reject":p is not None and running<=level,"family_size":m}
    return out


def risk_family_report(panel_root: Path) -> dict:
    """Run the entire fixed family; sensitivity never changes the primary decision."""
    rows=[]
    for panel_id in FAMILY_PROTOCOL["panel_ids"]:
        x, provenance=load_pinned_panel(panel_root,panel_id)
        r=x.mean(axis=1)
        clock=r.index[FAMILY_PROTOCOL["common_warmup"]:]
        for window in FAMILY_PROTOCOL["windows"]:
            for alpha in FAMILY_PROTOCOL["alphas"]:
                key=f"{panel_id}/{window}/{alpha:.2f}"
                a=tail_model_forecasts(r,window=window,alpha=alpha,method="historical").loc[clock]
                b=tail_model_forecasts(r,window=window,alpha=alpha,method="ewma_normal",
                                       decay=FAMILY_PROTOCOL["ewma_decay"]).loc[clock]
                paired=paired_score_differences(a,b,alpha=alpha)
                diff=paired.pop("differences")
                sensitivity=[]
                if diff is not None:
                    for length in FAMILY_PROTOCOL["sensitivity_block_lengths"]:
                        sensitivity.append(centered_whole_block_test(
                            diff,block_len=length,n_boot=FAMILY_PROTOCOL["n_boot"],
                            seed=FAMILY_PROTOCOL["seed"],level=FAMILY_PROTOCOL["family_level"],
                            shifts_sd=FAMILY_PROTOCOL["conditional_shift_sd_grid"]))
                    primary=next(d for d in sensitivity if d["block_len"]==FAMILY_PROTOCOL["primary_block_len"])
                else:
                    primary={"status":"unsupported_domain","p_value":None}
                rows.append({"test_id":key,"panel_sha256":provenance["sha256"],
                             "evaluation_start":clock[0].isoformat(),"evaluation_end":clock[-1].isoformat(),
                             "n":len(clock),"window":window,"alpha":alpha,
                             "pair_status":paired,"primary":primary,"block_sensitivity":sensitivity})
    corrected=holm_family({row["test_id"]:row["primary"]["p_value"] for row in rows},
                          level=FAMILY_PROTOCOL["family_level"])
    for row in rows:
        row["holm"]=corrected[row["test_id"]]
    return {"version":"1.0.0","protocol":FAMILY_PROTOCOL,
            "protocol_sha256":hashlib.sha256(json.dumps(FAMILY_PROTOCOL,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "family_size":len(rows),"rows":rows,
            "scope":"pinned synthetic panels; no winner selection, no real-market skill or causal claim",
            "inference":"Null-centered whole circular block bootstrap assumes a stationary, weakly dependent paired score process with representative blocks. Approximate p-values, not exact exchangeability tests. Holm is across the complete predeclared primary family; invalid or degenerate cases enter as p=1. Sensitivity and shift rejection fractions are descriptive, not adjusted or prospective power.",
            "interpretation":"Positive mean historical-minus-EWMA FZ0 favours EWMA on these scores; negative favours historical. Standardized effect is in sample score-difference SD units, not economic benefit. Basic intervals are marginal, not family-wise; statistical significance does not imply decision value."}
