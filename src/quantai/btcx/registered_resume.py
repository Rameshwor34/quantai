"""Resumable exact default BTC-X registered replay; aggregates only."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import torch

from quantai.btcx.data import BtcxGraph
from quantai.btcx.exploratory import _json, _persist, graph_identity
from quantai.btcx.models import ALL_MODELS, train_and_score
from quantai.btcx.protocol import PROTOCOL, consolidate_btcx_benchmark, evaluate_test_predictions

VERSION="registered-resume-v1"
MODELS=tuple(ALL_MODELS)
SEEDS=tuple(PROTOCOL["default_seeds"])
GRID=tuple((m,s) for m in MODELS for s in SEEDS)
KEYS=tuple(f"{m}:{s}" for m,s in GRID)
METRIC_KEYS={"f1_illicit","pr_auc_illicit","precision_illicit","recall_illicit","recall_at_top_k","top_k","n","n_illicit"}
QUALITY_KEYS={"version","n","n_positive","n_negative","known_positive_fraction","brier_score",
              "observed_climatology_brier","observed_climatology_relative_skill","mean_probability","ece","bins","note"}
BIN_KEYS={"lower","upper","n","mean_probability","observed_fraction"}


def file_identity(path: Path) -> dict:
    """Hash input bytes without exporting local paths or rows."""
    h=hashlib.sha256()
    count=0
    with path.open("rb") as f:
        while block:=f.read(1024*1024):
            h.update(block)
            count+=len(block)
    return {"name":path.name,"bytes":count,"sha256":h.hexdigest()}


def source_runtime_identity() -> dict:
    root=Path(__file__).parent
    h=hashlib.sha256()
    for path in (root/"data.py",root/"models.py",root/"protocol.py",root/"diagnostics.py",
                 root/"exploratory.py",root/"registered_resume.py",root.parent/"validate"/"bootstrap.py"):
        h.update(path.name.encode())
        h.update(path.read_bytes())
    versions={name:importlib.metadata.version(name) for name in
              ("numpy","pandas","polars","pyarrow","scipy","scikit-learn","lightgbm","torch")}
    runtime={"python":sys.version,"platform":platform.platform(),"machine":platform.machine(),
             "processor":platform.processor(),"cpu_count":os.cpu_count(),
             "effective_torch_threads":min(4,torch.get_num_threads()),
             "torch_interop_threads":torch.get_num_interop_threads(),
             "torch_deterministic_algorithms":torch.are_deterministic_algorithms_enabled(),
             "torch_default_dtype":str(torch.get_default_dtype()),
             "numeric_thread_environment":{k:os.environ.get(k) for k in
                 ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","PYTHONHASHSEED")}}
    return {"source_sha256":h.hexdigest(),"dependencies":versions,"runtime":runtime}


@contextmanager
def writer_lock(path: Path):
    """OS-released advisory lock; never unlink the stable lock inode.

    A process crash releases the lock automatically. The empty/one-byte
    lock witness may remain, which is intentional and safe for reuse.
    """
    path.parent.mkdir(parents=True,exist_ok=True)
    lock=path.with_name(path.name+".lock")
    with lock.open("a+b") as f:
        if f.tell()==0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("checkpoint already has an active writer") from exc
        try:
            yield
        finally:
            f.seek(0)
            if os.name=="nt":
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)


def _support(graph):
    known=np.isin(graph.labels,[0,1])
    def count(mask):
        y=graph.labels[mask&known]
        return {"n":len(y),"n_illicit":int(np.sum(y==1))}
    return {"train":count((graph.step>=1)&(graph.step<=34)),
            "pooled":count((graph.step>=35)&(graph.step<=49)),
            "pre_drift":count((graph.step>=35)&(graph.step<=42)),
            "post_drift":count((graph.step>=43)&(graph.step<=49)),
            "per_step":{str(t):count(graph.step==t) for t in range(35,50)}}


def _valid_metric(record, support):
    if support["n"]==0:
        return record is None
    if not isinstance(record,dict) or set(record)!=METRIC_KEYS:
        return False
    if any(type(record[k]) is not int or record[k]!=v for k,v in support.items()):
        return False
    if type(record["top_k"]) is not int or record["top_k"]!=support["n_illicit"]:
        return False
    return all(type(record[k]) in (int,float) and np.isfinite(record[k]) and 0<=record[k]<=1+1e-12
               for k in METRIC_KEYS-{"n","n_illicit","top_k"})


def _valid_quality(record,support):
    if support["n"]==0:
        return record is None
    if not isinstance(record,dict) or set(record)!=QUALITY_KEYS:
        return False
    if (record["version"]!="known-label-calibration-v1" or record["n"]!=support["n"] or
        record["n_positive"]!=support["n_illicit"] or record["n_negative"]!=support["n"]-support["n_illicit"]):
        return False
    if not isinstance(record["note"],str) or not isinstance(record["bins"],list) or len(record["bins"])!=10:
        return False
    for key in ("known_positive_fraction","brier_score","observed_climatology_brier","mean_probability","ece"):
        if type(record[key]) not in (int,float) or not np.isfinite(record[key]) or not 0<=record[key]<=1+1e-12:
            return False
    skill=record["observed_climatology_relative_skill"]
    if skill is not None and (type(skill) not in (int,float) or not np.isfinite(skill)):
        return False
    total=0
    for i,row in enumerate(record["bins"]):
        if not isinstance(row,dict) or set(row)!=BIN_KEYS or row["lower"]!=i/10 or row["upper"]!=(i+1)/10:
            return False
        n=row["n"]
        if type(n) is not int or n<0:
            return False
        total+=n
        for key in ("mean_probability","observed_fraction"):
            v=row[key]
            if (n==0 and v is not None) or (n>0 and (type(v) not in (int,float) or not np.isfinite(v) or not 0<=v<=1)):
                return False
    return total==support["n"]


def _validate_record(record,support):
    if not isinstance(record,dict) or set(record)!={"pooled","pre_drift","post_drift","per_step","probability_diagnostics"}:
        raise ValueError("checkpoint pair metric schema mismatch")
    for window in ("pooled","pre_drift","post_drift"):
        if not _valid_metric(record[window],support[window]):
            raise ValueError("checkpoint aggregate metric/support mismatch")
    expected={s for s,c in support["per_step"].items() if c["n"]}
    per=record["per_step"]
    if not isinstance(per,dict) or set(per)!=expected or any(not _valid_metric(per[s],support["per_step"][s]) for s in expected):
        raise ValueError("checkpoint per-step support mismatch")
    q=record["probability_diagnostics"]
    if not isinstance(q,dict) or set(q)!={"pooled","pre_drift","post_drift"} or any(
        not _valid_quality(q[w],support[w]) for w in q
    ):
        raise ValueError("checkpoint calibration aggregate schema/support mismatch")


def _full_shape(graph):
    expected={"elliptic":165,"synthetic_elliptic_v1":23}
    return (graph.name in expected and graph.n_nodes==203769 and graph.n_edges==234355 and
            graph.n_features==expected[graph.name] and graph.n_steps==49 and
            graph.drift_step==43 and np.array_equal(np.unique(graph.step),np.arange(1,50)))


def _valid_input_files(files):
    return isinstance(files,list) and all(isinstance(r,dict) for r in files) and {r.get("name") for r in files}=={"elliptic_nodes.parquet","elliptic_edges.parquet"} and len(files)==2 and all(
        set(r)=={"name","bytes","sha256"} and type(r["bytes"]) is int and r["bytes"]>0 and
        isinstance(r["sha256"],str) and len(r["sha256"])==64 and all(c in "0123456789abcdef" for c in r["sha256"])
        for r in files)


def run_registered_resume(graph:BtcxGraph,*,checkpoint:str|Path,input_files=None,max_pairs=None,progress=False):
    """Exact fixed grid, no model/seed/threshold/hyperparameter override.

    Input-file digests and official full graph metadata are required for
    eligibility. Tiny or otherwise non-full graphs never yield a verdict.
    The supplied input-file identity is trusted local provenance, not a signature.
    """
    if max_pairs is not None and (type(max_pairs) is not int or not 1<=max_pairs<=len(GRID)):
        raise ValueError("max_pairs must be integer in [1,30]")
    inputs=[] if input_files is None else input_files
    if inputs and not _valid_input_files(inputs):
        raise ValueError("invalid registered input file identity")
    checkpoint=Path(checkpoint).resolve()
    if checkpoint.name.lower() in {"hypotheses.json","btcx_metrics.json"}:
        raise ValueError("checkpoint must not overwrite publication artifacts")
    support=_support(graph)
    full=bool(_full_shape(graph) and _valid_input_files(inputs))
    both_classes=all(0<support[w]["n_illicit"]<support[w]["n"] for w in ("train","pooled","pre_drift","post_drift"))
    manifest={"version":VERSION,"protocol":PROTOCOL,"graph_sha256":graph_identity(graph),
              "graph_summary":graph.summary(),"input_files":inputs,"implementation":source_runtime_identity(),
              "pair_grid":list(KEYS),"threshold":PROTOCOL["threshold"],"train_kwargs":{},
              "full_shape_and_file_identity":full,"known_class_support":support}
    with writer_lock(checkpoint):
        records={}
        if checkpoint.exists():
            envelope=json.loads(checkpoint.read_text(encoding="utf-8"))
            if not isinstance(envelope,dict) or set(envelope)!={"payload","sha256"}:
                raise ValueError("invalid checkpoint envelope")
            payload=envelope["payload"]
            if hashlib.sha256(_json(payload)).hexdigest()!=envelope["sha256"] or payload["manifest"]!=manifest:
                raise ValueError("checkpoint integrity or exact manifest mismatch")
            records=payload["records"]
            if not isinstance(records,dict) or not set(records)<=set(KEYS):
                raise ValueError("unexpected checkpoint pair keys")
            for r in records.values():
                _validate_record(r,support)
        new=0
        for m,s in GRID:
            key=f"{m}:{s}"
            if key in records:
                continue
            if max_pairs is not None and new>=max_pairs:
                break
            if progress:
                print(f"[btcx-resume] {m} seed={s}",file=sys.stderr,flush=True)
            idx,p=train_and_score(m,graph,seed=s)
            ev=evaluate_test_predictions(graph,idx,p,threshold=PROTOCOL["threshold"])
            _validate_record(ev,support)
            records[key]=ev
            _persist(checkpoint,manifest,records)
            new+=1
        complete=set(records)==set(KEYS)
        eligible=bool(complete and full and both_classes)
        consolidated=None
        if complete:
            by={m:{s:records[f"{m}:{s}"] for s in SEEDS} for m in MODELS}
            consolidated=consolidate_btcx_benchmark(graph,models=list(MODELS),seeds=list(SEEDS),
                                                    threshold=PROTOCOL["threshold"],per_model_seed=by)
            if not eligible:
                h=consolidated["h3"]
                for window in ("pooled","post_drift"):
                    h[window].update(decision_valid=False,rejected_h3=False,decision_status="ineligible: non-full graph or class support")
                h.update(decision_valid=False,rejected=False)
        return {"manifest":manifest,"completed_pairs":len(records),"new_pairs":new,"planned_pairs":len(GRID),
                "complete":complete,"decision_valid":eligible and consolidated["h3"]["decision_valid"],
                "h3":consolidated["h3"] if eligible else {"decision_valid":False,"rejected":False,
                    "decision_status":"no verdict: incomplete grid, full graph provenance, or class support"},
                "consolidated":consolidated,
                "note":"Atomic aggregate checkpoint only; partial runs have no H3 verdict. No publication artifact changes."}
