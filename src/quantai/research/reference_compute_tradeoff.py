"""CPU resource/metric comparison on one fixed retrospective reference cohort.

Generated mode is a size-matched operational fixture, never market evidence.
Actual mode verifies the already examined B39 receipt, never a new holdout.
"""
from __future__ import annotations

import gc
import hashlib
import json
import math
import platform
import statistics
import time
import tracemalloc
from datetime import timedelta
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestRegressor
from threadpoolctl import threadpool_limits

from quantai.data.treasury_macro import load_pinned_sources
from quantai.research import fed_h10_broad_reference as h10
from quantai.research import reference_era_stability as era
from quantai.research.native_strategy_capacity import peak_rss
from quantai.research.reference_model_interpretation import B39_BODY

ARMS = ("ridge", "shallow_forest")
ORDER = ("ridge", "shallow_forest", "shallow_forest", "ridge", "ridge", "shallow_forest")
COUNTS = (450,440,352,181,271)
FOREST = {"n_estimators":64,"max_depth":4,"min_samples_leaf":20,"max_features":1.0,
          "bootstrap":True,"random_state":137,"n_jobs":1}
DESIGN = {
    "prior_design_sha256":era.DESIGN_SHA256,
    "model_arms": {"ridge":{"penalty":era.PENALTY,"intercept":"prior_centered"},
                   "shallow_forest":FOREST},
    "prior_scope":"expanding earlier eras only, exactly B39 labels and fixed feature scale",
    "loss_unit":"reference index MSE bp2, MAE and mean prediction-minus-target bias bp",
    "worker_order":ORDER, "max_total_rows":2000, "threads":1,
    "generated_fixture_sizes":COUNTS,
    "measurement":"fresh CPU processes, fit/predict wall and process CPU separately; whole-process peak RSS/working set; separate traced Python allocations",
}


def _hash(body):
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


DESIGN_SHA256 = _hash(DESIGN)


def generated():
    """Size-matched known-generated rows. No actual source data or date selection."""
    rng = np.random.default_rng(8137)
    blocks = []
    for (ident,start,end),n in zip(era.ERAS,COUNTS,strict=True):
        rows = []
        for i in range(n):
            issue = start+timedelta(days=2*i)
            ticks = tuple(int(v) for v in rng.integers(-5*era.SCALE,5*era.SCALE+1,size=3))
            # Deliberately artificial nonlinear response plus integer noise.
            y = (4 if ticks[0]>0 else -4)*era.SCALE+int(rng.integers(-20*era.SCALE,20*era.SCALE+1))
            rows.append(era.Sample(issue,issue+timedelta(days=1),ticks,y))
        if rows[-1].target_end>end:
            raise ArithmeticError("generated size exceeds era")
        blocks.append((ident,start,end,tuple(rows),n,0))
    return blocks


def actual(source_dir: Path,h10_dir: Path|None=None):
    base = era.audit(source_dir,h10_dir)
    if base["receipt_sha256"]!=B39_BODY:
        raise ValueError("exact B39 source/reference result mismatch")
    archive = load_pinned_sources(source_dir)["nominal"]
    panel,_ = h10.load(source_dir/"fed-h10-broad" if h10_dir is None else h10_dir)
    blocks = era.prepare(archive,panel)
    if tuple(len(x[3]) for x in blocks)!=COUNTS:
        raise ValueError("actual B39 support mismatch")
    return blocks,base


def _arrays(rows):
    x = np.asarray([r.feature_ticks for r in rows],dtype=float)/era.SCALE/np.array(era.FEATURE_SCALE_BP)
    y = np.asarray([r.target_ticks for r in rows],dtype=float)/era.SCALE
    if x.shape!=(len(rows),3) or y.shape!=(len(rows),) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("finite matched features and target required")
    return x,y


def _fit(arm,x,y):
    if arm=="ridge":
        center=x.mean(0)
        mean=float(y.mean())
        z=x-center
        coef=np.linalg.solve(z.T@z+era.PENALTY*np.eye(3),z.T@(y-mean))
        return center,mean,coef
    if arm=="shallow_forest":
        model=RandomForestRegressor(**FOREST)
        model.fit(x,y)
        return model
    raise ValueError("unsupported model arm")


def _predict(arm,model,x):
    if arm=="ridge":
        center,mean,coef=model
        return mean+(x-center)@coef
    if arm=="shallow_forest":
        return model.predict(x)
    raise ValueError("unsupported model arm")


def _timed(call):
    w=time.perf_counter_ns()
    c=time.process_time_ns()
    result=call()
    return result,{"wall_ns":time.perf_counter_ns()-w,"cpu_ns":time.process_time_ns()-c}


def _scores(pred,y):
    if pred.shape!=y.shape or not np.isfinite(pred).all():
        raise ValueError("finite matched reference predictions required")
    r=pred-y
    return {"mean_squared_error_bp2":round(float(np.mean(r*r)),12),
            "mean_absolute_error_bp":round(float(np.mean(abs(r))),12),
            "bias_prediction_minus_target_bp":round(float(np.mean(r)),12)}


def evaluate(blocks,arm,base=None):
    if arm not in ARMS or sum(len(x[3]) for x in blocks)>DESIGN["max_total_rows"]:
        raise ValueError("bounded fixed supported comparison required")
    prior=()
    metrics=[]
    timing=[]
    with threadpool_limits(limits=1):
        for ident,_,_,rows,_,_ in blocks:
            if prior:
                if (len(prior)<era.MIN_TRAIN or len(rows)<era.MIN_TEST
                        or max(r.target_end for r in prior)>=min(r.issue_label for r in rows)):
                    raise ValueError("inadequate or nonprior fit support")
                (x,y),train_array=_timed(lambda prior=prior:_arrays(prior))
                (xx,yy),test_array=_timed(lambda rows=rows:_arrays(rows))
                model,fit=_timed(lambda x=x,y=y:_fit(arm,x,y))
                pred,predict=_timed(lambda model=model,xx=xx:_predict(arm,model,xx))
                scores=_scores(pred,yy)
                if base is not None and arm=="ridge":
                    expected=next(r for r in base["era_results"] if r["era"]==ident)["metrics"]["expanding_prior_ridge"]
                    if any(not math.isclose(value,float(F(expected[key])),rel_tol=1e-10,abs_tol=1e-9)
                           for key,value in scores.items()):
                        raise ArithmeticError("ridge scores differ from exact B39 reference")
                metrics.append({"era":ident,"train_rows":len(prior),"held_rows":len(rows),"metrics":scores})
                timing.append({"era":ident,"train_array":train_array,"test_array":test_array,
                               "fit":fit,"predict":predict})
                del model
            prior+=rows
    return metrics,timing


def worker(arm,source_dir=None,h10_dir=None):
    if arm not in ARMS:
        raise ValueError("unsupported model arm")
    scope="generated_size_matched" if source_dir is None else "actual_private_retrospective_reference"
    if source_dir is None:
        blocks,base=generated(),None
    else:
        blocks,base=actual(source_dir,h10_dir)
    gc.collect()
    pre=peak_rss()
    metrics,timings=evaluate(blocks,arm,base)
    timed_peak=peak_rss()
    # Separate traced replay; timing measurements are from first untraced loop.
    gc.collect()
    if tracemalloc.is_tracing():
        raise ValueError("fresh allocation trace required")
    tracemalloc.start()
    try:
        traced,_=evaluate(blocks,arm,base)
        _,py_peak=tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    if traced!=metrics or py_peak<=0:
        raise ArithmeticError("traced replay changed stable scores")
    stable={"scope":scope,"arm":arm,"design_sha256":DESIGN_SHA256,
            "b39_verified_receipt":None if base is None else B39_BODY,"metrics":metrics,
            "runtime":{"python":platform.python_version(),"numpy":np.__version__,"sklearn":sklearn.__version__}}
    observations={"arm":arm,"scope":scope,"platform_family":platform.system(),
                  "pre_fit_process_peak_rss_bytes":pre,"after_timed_process_peak_rss_bytes":timed_peak,
                  "separate_tracemalloc_peak_python_bytes":py_peak,"timings":timings}
    return {"stable":stable,"stable_sha256":_hash(stable),"observations":observations,
            "observation_sha256":_hash(observations)}


def _validate_worker(row):
    stable,obs=row["stable"],row["observations"]
    scope=stable["scope"]
    if (scope not in ("generated_size_matched","actual_private_retrospective_reference")
            or stable["design_sha256"]!=DESIGN_SHA256
            or stable["b39_verified_receipt"]!=(B39_BODY if scope=="actual_private_retrospective_reference" else None)
            or stable["arm"]!=obs["arm"] or scope!=obs["scope"]):
        raise ValueError("worker scope, design or receipt mismatch")
    if len(stable["metrics"])!=4 or len(obs["timings"])!=4:
        raise ValueError("four fixed held eras required")
    for i,(score,timing) in enumerate(zip(stable["metrics"],obs["timings"],strict=True),1):
        if (score["era"]!=era.ERAS[i][0] or timing["era"]!=score["era"]
                or score["train_rows"]!=sum(COUNTS[:i]) or score["held_rows"]!=COUNTS[i]
                or set(score["metrics"])!={"mean_squared_error_bp2","mean_absolute_error_bp","bias_prediction_minus_target_bp"}
                or any(type(v) not in (int,float) or not math.isfinite(v) for v in score["metrics"].values())):
            raise ValueError("worker matched support or metric invalid")
        for phase in ("train_array","test_array","fit","predict"):
            if (type(timing[phase]["wall_ns"]) is not int or timing[phase]["wall_ns"]<=0
                    or type(timing[phase]["cpu_ns"]) is not int or timing[phase]["cpu_ns"]<0):
                raise ValueError("worker time measurement invalid")
    pre=obs["pre_fit_process_peak_rss_bytes"]
    post=obs["after_timed_process_peak_rss_bytes"]
    if any(v is not None and (type(v) is not int or v<=0) for v in (pre,post)):
        raise ValueError("invalid process peak report")
    if pre is not None and post is not None and post<pre:
        raise ValueError("process high-water mark decreased")
    if type(obs["separate_tracemalloc_peak_python_bytes"]) is not int or obs["separate_tracemalloc_peak_python_bytes"]<=0:
        raise ValueError("invalid separate trace report")


def _range(values):
    if any(v is None for v in values):
        return None
    return {"min":min(values),"median":statistics.median(values),"max":max(values)}


def aggregate(runs):
    """Combine successful fresh-worker results only if order, scope and scores match."""
    if tuple(r["stable"]["arm"] for r in runs)!=ORDER:
        raise ValueError("all six prespecified fresh worker results required")
    if any(_hash(r["stable"])!=r["stable_sha256"] or _hash(r["observations"])!=r["observation_sha256"]
           for r in runs):
        raise ValueError("worker commitment mismatch")
    for row in runs:
        _validate_worker(row)
    if len({r["stable"]["scope"] for r in runs})!=1:
        raise ValueError("must not pool generated and actual results")
    stable={}
    observations={}
    for arm in ARMS:
        selected=[r for r in runs if r["stable"]["arm"]==arm]
        if len({r["stable_sha256"] for r in selected})!=1:
            raise ArithmeticError("fresh worker score replay mismatch")
        stable[arm]=selected[0]["stable"]
        obs=[r["observations"] for r in selected]
        for o in obs:
            if o["arm"]!=arm or o["scope"]!=selected[0]["stable"]["scope"]:
                raise ValueError("worker observations misbound")
        observations[arm]={
            "fresh_workers":len(obs),
            "pre_fit_process_peak_rss_bytes":_range([o["pre_fit_process_peak_rss_bytes"] for o in obs]),
            "after_timed_process_peak_rss_bytes":_range([o["after_timed_process_peak_rss_bytes"] for o in obs]),
            "separate_tracemalloc_peak_python_bytes":_range([o["separate_tracemalloc_peak_python_bytes"] for o in obs]),
            "sum_fit_wall_ns":_range([sum(t["fit"]["wall_ns"] for t in o["timings"]) for o in obs]),
            "sum_fit_cpu_ns":_range([sum(t["fit"]["cpu_ns"] for t in o["timings"]) for o in obs]),
            "sum_predict_wall_ns":_range([sum(t["predict"]["wall_ns"] for t in o["timings"]) for o in obs]),
            "sum_predict_cpu_ns":_range([sum(t["predict"]["cpu_ns"] for t in o["timings"]) for o in obs]),
        }
    a,b=stable["ridge"],stable["shallow_forest"]
    if a["runtime"]!=b["runtime"] or a["b39_verified_receipt"]!=b["b39_verified_receipt"]:
        raise ValueError("mismatched model runtime or reference cohort")
    contrasts=[]
    for ar,br in zip(a["metrics"],b["metrics"],strict=True):
        if any(ar[k]!=br[k] for k in ("era","train_rows","held_rows")):
            raise ValueError("model held support mismatch")
        contrasts.append({"era":ar["era"],"train_rows":ar["train_rows"],"held_rows":ar["held_rows"],
                          "forest_minus_ridge_mse_bp2":br["metrics"]["mean_squared_error_bp2"]-ar["metrics"]["mean_squared_error_bp2"]})
    body={"schema":"quantai-private-reference-compute-tradeoff-v1","scope":a["scope"],
          "design_sha256":DESIGN_SHA256,"runtime":a["runtime"],"stable":stable,
          "matched_contrasts":contrasts,"operational_observations":observations,
          "worker_observation_sha256":[r["observation_sha256"] for r in runs],
          "gpu_measured":False,"prospective_or_economic_gain_verified":False}
    return {**body,"receipt_sha256":_hash(body)}
