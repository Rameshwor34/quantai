"""Independent complete-only model-family sensitivity audit of registered BTC-X aggregates."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t

from quantai.btcx.calibration_receipt import GRID, MODELS, SEEDS, audit_checkpoint
from quantai.research.registered_checkpoint_audit import audit_registered_checkpoint

VERSION="complete-family-sensitivity-v1"
GNNS=("gcn","graphsage","evolvegcn")
TREES=("random_forest","lightgbm")
WINDOWS=("pooled","post_drift")


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _stats(values):
    v=list(values)
    _require(len(v)>=2 and all(type(x) in (int,float) and math.isfinite(x) for x in v),"invalid seed gap vector")
    mu=mean(v)
    half=float(t.ppf(.975,len(v)-1))*stdev(v)/math.sqrt(len(v))
    # Exact enumeration of paired sign flips, descriptive under a symmetric
    # null; distinct training seeds are not independent test time periods.
    flips=[mean([x*s for x,s in zip(v,signs)]) for signs in itertools.product((-1,1),repeat=len(v))]
    p=sum(abs(x)>=abs(mu)-1e-15 for x in flips)/len(flips)
    return {"gap_mean":mu,"ci_low":mu-half,"ci_high":mu+half,"n_seeds":len(v),
            "seed_min":min(v),"seed_max":max(v),"descriptive_two_sided_sign_flip_fraction":p}


def _gaps(records,window,*,gnns=GNNS,trees=TREES,seeds=SEEDS,step=None):
    def value(model,seed):
        r=records[f"{model}:{seed}"]
        return r[window]["f1_illicit"] if step is None else r["per_step"][str(step)]["f1_illicit"]
    return [mean(value(m,s) for m in gnns)-mean(value(m,s) for m in trees) for s in seeds]


def reconstruct_aggregates(records,support,*,eligible):
    """Independent fixed-grid reconstruction; never called by public audit on partial data."""
    _require(set(records)==set(GRID),"complete 30-pair grid required")
    leaderboard=[]
    step_curves={}
    for model in MODELS:
        rows=[records[f"{model}:{s}"] for s in SEEDS]
        def vals(window,key,rows=rows):
            return [r[window][key] for r in rows if r[window] is not None]
        pf=vals("pooled","f1_illicit")
        pa=vals("pooled","pr_auc_illicit")
        rk=vals("pooled","recall_at_top_k")
        pre=vals("pre_drift","f1_illicit")
        post=vals("post_drift","f1_illicit")
        leaderboard.append({"model":model,"family":"gnn" if model in GNNS else ("tree" if model in TREES else "linear"),
                            "f1_illicit":mean(pf),"f1_illicit_std":stdev(pf),
                            "pr_auc_illicit":mean(pa),"pr_auc_illicit_std":stdev(pa),
                            "recall_at_top_k":mean(rk),"recall_at_top_k_std":stdev(rk),
                            "f1_pre_drift":mean(pre) if pre else None,"f1_post_drift":mean(post) if post else None,
                            "f1_post_drift_std":stdev(post) if len(post)>1 else 0.,
                            "per_seed_f1":{str(s):f for s,f in zip(SEEDS,pf)}})
        evaluated=[]
        fm=[]
        fs=[]
        ap=[]
        for step in range(35,50):
            key=str(step)
            exists=support["per_step"][key]["n"]>0
            evaluated.append(exists)
            if exists:
                a=[r["per_step"][key]["f1_illicit"] for r in rows]
                b=[r["per_step"][key]["pr_auc_illicit"] for r in rows]
                fm.append(mean(a))
                fs.append(stdev(a))
                ap.append(mean(b))
            else:
                fm.append(0.)
                fs.append(0.)
                ap.append(0.)
        step_curves[model]={"evaluated":evaluated,"f1_mean":fm,"f1_std":fs,"pr_auc_mean":ap}
    leaderboard.sort(key=lambda row:-row["f1_illicit"])
    for i,row in enumerate(leaderboard,1):
        row["rank"]=i
    h3={}
    for w in WINDOWS:
        gaps=_gaps(records,w)
        stats=_stats(gaps)
        h3[w]={k:stats[k] for k in ("gap_mean","ci_low","ci_high","n_seeds")}
        h3[w].update(decision_valid=eligible,rejected_h3=bool(eligible and stats["ci_low"]>0),
                     per_seed=[{"seed":s,
                                "gnn_mean_f1":mean(records[f"{m}:{s}"][w]["f1_illicit"] for m in GNNS),
                                "tree_mean_f1":mean(records[f"{m}:{s}"][w]["f1_illicit"] for m in TREES),
                                "gap":g} for s,g in zip(SEEDS,gaps)])
    h3["decision_valid"]=eligible
    h3["rejected"]=h3["post_drift"]["rejected_h3"]
    return {"leaderboard":leaderboard,
            "per_step":{"steps":list(range(35,50)),"drift_step":43,
                        "missing_value_convention":"legacy numeric zero placeholder; use evaluated mask",
                        "models":step_curves},"h3":h3,
            "per_model_seed":{m:{str(s):records[f"{m}:{s}"]["pooled"] for s in SEEDS} for m in MODELS},
            "per_model_seed_post_drift":{m:{str(s):records[f"{m}:{s}"]["post_drift"] for s in SEEDS} for m in MODELS},
            "probability_diagnostics_by_model_seed":{m:{str(s):records[f"{m}:{s}"]["probability_diagnostics"] for s in SEEDS} for m in MODELS}}


def family_influence(records):
    _require(set(records)==set(GRID),"complete 30-pair grid required")
    out={}
    for w in WINDOWS:
        out[w]={"all_families":_stats(_gaps(records,w)),
                "leave_one_gnn":{m:_stats(_gaps(records,w,gnns=tuple(x for x in GNNS if x!=m))) for m in GNNS},
                "leave_one_tree":{m:_stats(_gaps(records,w,trees=tuple(x for x in TREES if x!=m))) for m in TREES},
                "leave_one_seed":{str(s):_stats(_gaps(records,w,seeds=tuple(x for x in SEEDS if x!=s))) for s in SEEDS}}
    return {"windows":out,
            "note":"Post-hoc influence analysis, not alternative registered verdicts. T intervals are conditional seed dispersion, not independent temporal/generalization uncertainty. Sign-flip fractions are descriptive under symmetric null."}


def temporal_support_sensitivity(records,support):
    """Describe macro step gaps, never reinterpret them as pooled F1."""
    _require(set(records)==set(GRID),"complete 30-pair grid required")
    rows=[]
    for step in range(35,50):
        s=support["per_step"][str(step)]
        both=0<s["n_illicit"]<s["n"]
        rows.append({"step":step,"known":s["n"],"known_positive":s["n_illicit"],"both_classes":both,
                     "macro_seed_family_f1_gap":mean(_gaps(records,None,step=step)) if both else None})
    def summarize(r):
        valid=[x for x in r if x["both_classes"]]
        if not valid:
            return {"supported_steps":0,"unweighted_macro_step_gap":None,"known_count_weighted_macro_gap":None,
                    "known_positive_weighted_macro_gap":None}
        return {"supported_steps":len(valid),"unweighted_macro_step_gap":mean(x["macro_seed_family_f1_gap"] for x in valid),
                "known_count_weighted_macro_gap":sum(x["known"]*x["macro_seed_family_f1_gap"] for x in valid)/sum(x["known"] for x in valid),
                "known_positive_weighted_macro_gap":sum(x["known_positive"]*x["macro_seed_family_f1_gap"] for x in valid)/sum(x["known_positive"] for x in valid)}
    regimes={}
    for name,lo,hi in (("pre",35,42),("post",43,49)):
        group=[r for r in rows if lo<=r["step"]<=hi]
        regimes[name]={"full":summarize(group),
                       "leave_contiguous_two_steps_out":[{"removed":[s,s+1],**summarize([r for r in group if r["step"] not in (s,s+1)])}
                                                        for s in range(lo,hi)]}
    return {"rows":rows,"regimes":regimes,
            "note":"Descriptive weighted macro steps; never pooled F1. Unsupported steps excluded. Seeds averaged within step; no independent time-period inference."}


def _compare(actual,expected,path="result"):
    if isinstance(expected,dict):
        _require(isinstance(actual,dict) and set(expected)<=set(actual),f"consolidated keys mismatch at {path}")
        for k,v in expected.items():
            _compare(actual[k],v,f"{path}.{k}")
    elif isinstance(expected,list):
        _require(isinstance(actual,list) and len(actual)==len(expected),f"consolidated list mismatch at {path}")
        for i,(a,b) in enumerate(zip(actual,expected)):
            _compare(a,b,f"{path}[{i}]")
    elif type(expected) is float:
        _require(type(actual) in (float,int) and math.isclose(actual,expected,rel_tol=1e-10,abs_tol=1e-12),
                 f"consolidated numeric mismatch at {path}")
    else:
        _require(type(actual) is type(expected) and actual==expected,f"consolidated value mismatch at {path}")


def compare_final_consolidation(path,expected,manifest):
    blob=Path(path).read_bytes()
    obj=json.loads(blob)
    if "consolidated" in obj:
        _require(obj.get("complete") is True and isinstance(obj["consolidated"],dict),"final consolidation is incomplete")
        obj=obj["consolidated"]
    _compare(obj,expected)
    _compare(obj["graph"],manifest["graph_summary"],"graph")
    _compare(obj["protocol"],manifest["protocol"],"protocol")
    _compare(obj["seeds"],list(SEEDS),"seeds")
    _compare(obj["threshold"],.5,"threshold")
    return {"verified":True,"file_sha256":hashlib.sha256(blob).hexdigest()}


def historical_comparison(path,records,support,graph):
    """Compare historical pooled/post aggregate means only if exact recorded support agrees."""
    blob=Path(path).read_bytes()
    old=json.loads(blob)
    if "consolidated" in old:
        old=old["consolidated"]
    def incompatible(reason):
        return {"comparable":False,"reason":reason,"historical_sha256":hashlib.sha256(blob).hexdigest()}
    if not isinstance(old,dict) or old.get("graph")!=graph or old.get("seeds")!=list(SEEDS) or old.get("threshold")!=.5:
        return incompatible("graph, seeds or threshold differ")
    result=[]
    for window,field in (("pooled","per_model_seed"),("post_drift","per_model_seed_post_drift")):
        v=old.get(field)
        if not isinstance(v,dict) or set(v)!=set(MODELS):
            return incompatible("historical complete model grid unavailable")
        for m in MODELS:
            if set(v[m])!={str(s) for s in SEEDS}:
                return incompatible("historical seed grid differs")
            vals=[]
            for s in SEEDS:
                row=v[m][str(s)]
                if not isinstance(row,dict) or row.get("n")!=support[window]["n"] or row.get("n_illicit")!=support[window]["n_illicit"]:
                    return incompatible("historical class support differs")
                f=row.get("f1_illicit")
                if type(f) not in (int,float) or not 0<=f<=1 or not math.isfinite(f):
                    return incompatible("historical F1 invalid")
                vals.append(f)
            current=mean(records[f"{m}:{s}"][window]["f1_illicit"] for s in SEEDS)
            result.append({"window":window,"model":m,"historical_mean_f1":mean(vals),
                           "current_mean_f1":current,"current_minus_historical":current-mean(vals)})
    return {"comparable":True,"historical_sha256":hashlib.sha256(blob).hexdigest(),"rows":result,
            "note":"Historical aggregate only, pooled/post support matched; historical per-step class support not established. Changes cannot be attributed to any single correction."}


def audit_complete_family(path,*,frozen_repo,data_dir,final_json=None,historical_json=None):
    """Fail closed for partial grids or unverified provenance; release no comparisons."""
    p=Path(path)
    blob=p.read_bytes()
    digest=hashlib.sha256(blob).hexdigest()
    envelope=json.loads(blob)
    verified=audit_registered_checkpoint(p,frozen_repo=Path(frozen_repo),data_dir=Path(data_dir),expected_sha256=digest)
    receipt={"version":VERSION,"checkpoint_sha256":digest,"completed_pairs":verified["completed_pairs"],
             "expected_pairs":30,"complete":verified["complete"],"comparisons_released":False}
    if not verified["complete"]:
        return receipt|{"reason":"incomplete registered grid; no comparisons, leaderboard or H3 interpretation"}
    _require(verified["decision_valid"] and verified["source_match"] and verified["input_bytes_match"],
             "complete checkpoint not independently eligible for family interpretation")
    manifest=envelope["payload"]["manifest"]
    name=manifest["graph_summary"]["name"]
    nodes=Path(data_dir)/("raw/elliptic/parquet" if name=="elliptic" else "processed/elliptic_synthetic")/"elliptic_nodes.parquet"
    calibration=audit_checkpoint(p,node_parquet=nodes)
    _require(calibration["checkpoint_file_sha256"]==digest and calibration["complete_grid"] and
             calibration["independent_input_support_verified"] and calibration["all_aggregate_checks_passed"],
             "independent calibration/class-support receipt does not match complete checkpoint")
    records=envelope["payload"]["records"]
    support=manifest["known_class_support"]
    aggregate=reconstruct_aggregates(records,support,eligible=True)
    return receipt|{"comparisons_released":True,"source_input_and_class_support_verified":True,
                    "registered_aggregation":aggregate,
                    "final_consolidation_parity":compare_final_consolidation(final_json,aggregate,manifest) if final_json else None,
                    "post_hoc_family_influence":family_influence(records),
                    "post_hoc_temporal_support_sensitivity":temporal_support_sensitivity(records,support),
                    "historical_only_comparison":historical_comparison(historical_json,records,support,manifest["graph_summary"]) if historical_json else None,
                    "note":"Registered result reproduced separately from post-hoc robustness. No raw rows, scores, or operational claims."}
