"""Publish a minimal aggregate-only witness of a complete frozen graph replay.

The public witness independently reconstructs registered seed-paired F1 arithmetic.
It contains no individual rows, node/edge IDs, probabilities, model weights, paths,
or private input files. Aggregate arithmetic is not raw-score or scientific validation.
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
from pathlib import Path

from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json

MODELS={"logistic":"linear","random_forest":"tree","lightgbm":"tree","gcn":"gnn","graphsage":"gnn","evolvegcn":"gnn"}
SEEDS=tuple(str(x) for x in range(5))
WINDOWS=("pooled","post_drift")
T_CRITICAL=2.7764451051977987  # two-sided 95%, df=4, fixed five-seed protocol
SCOPE="complete registered aggregate replay; seed-paired arithmetic only, not raw-score verification, independent temporal uncertainty or operational AML"
CAVEATS=["Unknown labels are excluded from known-class metrics.","Anonymous supplied feature timing is not independently verified.","Five paired seeds share the same held-out dates; intervals quantify conditional seed dispersion only.","Failure to reject is not equivalence. No alternative family is selected post hoc.","This corrected aggregate is separate from the immutable historical public web JSON."]
MAX_INPUT=8*1024*1024


def require(condition,message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def read_pinned(path,expected):
    path=Path(path)
    require(isinstance(expected,str) and FINGERPRINT.fullmatch(expected),"require independently pinned SHA-256")
    require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=MAX_INPUT,"unsafe aggregate input")
    blob=path.read_bytes()
    require(0<len(blob)<=MAX_INPUT and sha(blob)==expected,"aggregate byte digest differs")
    value=_strict_json(blob)
    require(isinstance(value,dict),"expected aggregate JSON object")
    return value


def finite_probability(v):
    return type(v) in (float,int) and math.isfinite(v) and 0<=v<=1


def close(a,b):
    return type(a) in (float,int) and type(b) in (float,int) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)


def support_row(row):
    require(isinstance(row,dict) and set(row)=={"n","n_illicit"},"invalid known-class support")
    n,p=row["n"],row["n_illicit"]
    require(type(n) is int and type(p) is int and 0<p<n,"both classes required")
    return {"n":n,"n_illicit":p}


def seed_values(value):
    require(isinstance(value,dict) and set(value)==set(MODELS),"complete model grid required")
    out={}
    for model,row in value.items():
        require(isinstance(row,dict) and set(row)==set(SEEDS),"complete seed grid required")
        require(all(finite_probability(v) for v in row.values()),"invalid seed F1")
        out[model]={s:float(row[s]) for s in SEEDS}
    return out


def aggregate(values):
    v=seed_values(values)
    gaps=[]
    for seed in SEEDS:
        g=statistics.mean(v[m][seed] for m in MODELS if MODELS[m]=="gnn")
        t=statistics.mean(v[m][seed] for m in MODELS if MODELS[m]=="tree")
        gaps.append(g-t)
    mean=statistics.mean(gaps)
    half=T_CRITICAL*statistics.stdev(gaps)/math.sqrt(len(gaps))
    return {"gap_mean":mean,"ci_low":mean-half,"ci_high":mean+half,"n_seeds":len(gaps),
            "rejected_h3":mean-half>0.0}


def compare_h3(reference,actual):
    require(isinstance(reference,dict),"H3 missing")
    for k in ("gap_mean","ci_low","ci_high"):
        require(close(reference.get(k),actual[k]),f"H3 arithmetic mismatch: {k}")
    for k in ("n_seeds","rejected_h3"):
        require(type(reference.get(k)) is type(actual[k]) and reference[k]==actual[k],f"H3 decision mismatch: {k}")


def model_means(windows):
    result=[]
    for model in MODELS:
        result.append({"model":model,"family":MODELS[model],
                       **{f"{window}_mean_f1":statistics.mean(windows[window][model].values()) for window in WINDOWS}})
    return sorted(result,key=lambda row:(-row["pooled_mean_f1"],row["model"]))


def build_summary(final_path,family_path,*,final_sha256,family_sha256,checkpoint_sha256,frozen_revision):
    require(isinstance(frozen_revision,str) and REVISION.fullmatch(frozen_revision),"require frozen full Git revision")
    require(isinstance(checkpoint_sha256,str) and FINGERPRINT.fullmatch(checkpoint_sha256),"require checkpoint digest")
    final=read_pinned(final_path,final_sha256)
    family=read_pinned(family_path,family_sha256)
    require(final.get("complete") is True and final.get("decision_valid") is True and final.get("completed_pairs")==30
            and final.get("planned_pairs")==30,"final incomplete or invalid")
    require(family.get("complete") is True and family.get("comparisons_released") is True
            and family.get("source_input_and_class_support_verified") is True and family.get("completed_pairs")==30
            and family.get("expected_pairs")==30 and family.get("checkpoint_sha256")==checkpoint_sha256,
            "family audit incomplete or wrong checkpoint")
    parity=family.get("final_consolidation_parity",{})
    require(parity.get("verified") is True and parity.get("file_sha256")==final_sha256,"final parity not verified")
    manifest=final["manifest"]
    protocol=manifest["protocol"]
    require(set(protocol["models"])==set(MODELS) and protocol["default_seeds"]==list(range(5))
            and protocol["train_steps"]==[1,34] and protocol["test_steps"]==[35,49] and protocol["drift_step"]==43
            and protocol["threshold"]==0.5 and protocol["primary_metric"]=="illicit F1","registered protocol mismatch")
    graph=manifest["graph_summary"]
    require(graph["name"]=="elliptic","only completed registered real Elliptic witness allowed")
    fields=("n_nodes","n_edges","n_features","n_licit","n_illicit","n_unknown","n_steps")
    g={k:graph[k] for k in fields}
    require(all(type(x) is int and x>0 for x in g.values()) and g["n_licit"]+g["n_illicit"]+g["n_unknown"]==g["n_nodes"]
            and g["n_steps"]==49,"graph count mismatch")
    g["unknown_share"]=g["n_unknown"]/g["n_nodes"]
    support={w:support_row(manifest["known_class_support"][w]) for w in ("pooled","pre_drift","post_drift")}
    require(all(support["pooled"][k]==support["pre_drift"][k]+support["post_drift"][k] for k in ("n","n_illicit")),"support additivity mismatch")
    a=family["registered_aggregation"]
    f=final["consolidated"]
    windows={}
    decisions={}
    for w,field in (("pooled","per_model_seed"),("post_drift","per_model_seed_post_drift")):
        require(set(a[field])==set(MODELS) and set(f[field])==set(MODELS),"incomplete aggregate model grid")
        vals={}
        for model in MODELS:
            require(set(a[field][model])==set(SEEDS) and set(f[field][model])==set(SEEDS),"incomplete aggregate seed grid")
            vals[model]={}
            for seed in SEEDS:
                ar=a[field][model][seed]
                fr=f[field][model][seed]
                require(all(ar[k]==fr[k]==support[w][k] for k in ("n","n_illicit")),"model/seed support mismatch")
                require(finite_probability(ar["f1_illicit"]) and close(ar["f1_illicit"],fr["f1_illicit"]),"model/seed F1 mismatch")
                vals[model][seed]=ar["f1_illicit"]
        windows[w]=seed_values(vals)
        decisions[w]=aggregate(windows[w])
        compare_h3(a["h3"][w],decisions[w])
        compare_h3(f["h3"][w],decisions[w])
    means=model_means(windows)
    for row in means:
        source=next(x for x in a["leaderboard"] if x["model"]==row["model"])
        require(close(source["f1_illicit"],row["pooled_mean_f1"]) and close(source["f1_post_drift"],row["post_drift_mean_f1"]),"leaderboard mismatch")
    identity={"frozen_revision":frozen_revision,"graph_sha256":manifest["graph_sha256"],
              "source_sha256":manifest["implementation"]["source_sha256"],"checkpoint_sha256":checkpoint_sha256,
              "final_aggregate_sha256":final_sha256,"independent_family_audit_sha256":family_sha256}
    body={"schema":"quantai-registered-graph-summary-v1","scope":SCOPE,"caveats":CAVEATS,"source_identity":identity,
          "graph_counts":g,"known_support":support,"protocol":{"train_steps":[1,34],"test_steps":[35,49],"drift_step":43,"threshold":0.5,"seeds":list(range(5)),"completed_pairs":30},
          "per_seed_f1":windows,"model_mean_f1_ranked_pooled":means,"h3":decisions}
    result=body|{"content_sha256":sha(canonical(body))}
    validate_summary(result)
    return result


def validate_summary(value):
    keys={"schema","scope","caveats","source_identity","graph_counts","known_support","protocol","per_seed_f1","model_mean_f1_ranked_pooled","h3","content_sha256"}
    require(isinstance(value,dict) and set(value)==keys,"unexpected public summary fields")
    body={k:v for k,v in value.items() if k!="content_sha256"}
    require(value["content_sha256"]==sha(canonical(body)),"public summary digest mismatch")
    require(value["schema"]=="quantai-registered-graph-summary-v1" and value["scope"]==SCOPE and value["caveats"]==CAVEATS,"scope/caveat mismatch")
    ident=value["source_identity"]
    require(set(ident)=={"frozen_revision","graph_sha256","source_sha256","checkpoint_sha256","final_aggregate_sha256","independent_family_audit_sha256"},"unknown source identity fields")
    require(isinstance(ident["frozen_revision"],str) and REVISION.fullmatch(ident["frozen_revision"]) and all(isinstance(v,str) and FINGERPRINT.fullmatch(v) for k,v in ident.items() if k!="frozen_revision"),"source identity mismatch")
    g=value["graph_counts"]
    require(set(g)=={"n_nodes","n_edges","n_features","n_licit","n_illicit","n_unknown","n_steps","unknown_share"},"graph fields mismatch")
    require(all(type(v) is int and v>0 for k,v in g.items() if k!="unknown_share") and g["n_steps"]==49
            and g["n_licit"]+g["n_illicit"]+g["n_unknown"]==g["n_nodes"] and close(g["unknown_share"],g["n_unknown"]/g["n_nodes"]),"graph count mismatch")
    support=value["known_support"]
    require(set(support)=={"pooled","pre_drift","post_drift"},"support fields mismatch")
    for row in support.values():
        support_row(row)
    require(all(support["pooled"][k]==support["pre_drift"][k]+support["post_drift"][k] for k in ("n","n_illicit"))
            and support["pooled"]["n"]<=g["n_licit"]+g["n_illicit"] and support["pooled"]["n_illicit"]<=g["n_illicit"],"support inconsistency")
    require(value["protocol"]=={"train_steps":[1,34],"test_steps":[35,49],"drift_step":43,"threshold":0.5,"seeds":list(range(5)),"completed_pairs":30},"protocol mismatch")
    windows=value["per_seed_f1"]
    require(set(windows)==set(WINDOWS) and set(value["h3"])==set(WINDOWS),"window mismatch")
    for w in WINDOWS:
        require(set(value["h3"][w])=={"gap_mean","ci_low","ci_high","n_seeds","rejected_h3"},"unexpected H3 fields")
        compare_h3(value["h3"][w],aggregate(windows[w]))
    expected=model_means(windows)
    require(isinstance(value["model_mean_f1_ranked_pooled"],list) and len(value["model_mean_f1_ranked_pooled"])==len(expected),"ranked means mismatch")
    for row,want in zip(value["model_mean_f1_ranked_pooled"],expected,strict=True):
        require(set(row)==set(want) and row["model"]==want["model"] and row["family"]==want["family"] and close(row["pooled_mean_f1"],want["pooled_mean_f1"]) and close(row["post_drift_mean_f1"],want["post_drift_mean_f1"]),"ranked model arithmetic mismatch")
    return {"verified":True,"registered_pairs":30,"known_support":support,"h3":value["h3"],"scope":SCOPE,"content_sha256":value["content_sha256"]}
