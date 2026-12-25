"""Independent checkpoint envelope/partial decision regressions."""

import hashlib
import json

import pytest

from quantai.research.graph_aggregate_audit import MODELS
from quantai.research.registered_checkpoint_audit import GRID, audit_registered_checkpoint


def metric(n,p):
    return {"n":n,"n_illicit":p,"top_k":p,"precision_illicit":.5,"recall_illicit":.5,
            "f1_illicit":.5,"pr_auc_illicit":.5,"recall_at_top_k":.5}


def write(path, complete=False, bad_support=False):
    support = {"train":{"n":100,"n_illicit":50},"pooled":{"n":30,"n_illicit":15},
               "pre_drift":{"n":16,"n_illicit":8},"post_drift":{"n":14,"n_illicit":7},
               "per_step":{str(i):{"n":2,"n_illicit":1} for i in range(35,50)}}
    manifest = {"version":"registered-resume-v1","pair_grid":GRID,"threshold":.5,"train_kwargs":{},
                "protocol":{"version":"causal-graph-v2","models":list(MODELS),"train_steps":[1,34],
                            "test_steps":[35,49],"drift_step":43,"default_seeds":list(range(5))},
                "graph_summary":{"name":"elliptic","n_nodes":203769,"n_edges":234355,"n_steps":49,"n_features":165},
                "full_shape_and_file_identity":True,"input_files":[
                    {"name":"elliptic_nodes.parquet","bytes":1,"sha256":"0"*64},
                    {"name":"elliptic_edges.parquet","bytes":1,"sha256":"1"*64}],
                "known_class_support":support}
    record = {"pooled":metric(30,15),"pre_drift":metric(16,8),"post_drift":metric(14,7),
              "per_step":{str(i):metric(2,1) for i in range(35,50)}}
    if bad_support:
        record["pooled"]["n"] = 31
    payload={"manifest":manifest,"records":{k:record for k in (GRID if complete else GRID[:1])}}
    sha=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    path.write_text(json.dumps({"payload":payload,"sha256":sha}))


def test_partial_has_no_verdict(tmp_path):
    p=tmp_path/"checkpoint.json"
    write(p)
    r=audit_registered_checkpoint(p)
    assert r["completed_pairs"]==1 and r["h3"] is None and not r["decision_valid"]


def test_complete_without_verified_source_not_eligible(tmp_path):
    p=tmp_path/"checkpoint.json"
    write(p,complete=True)
    r=audit_registered_checkpoint(p)
    assert r["complete"] and not r["decision_valid"]
    assert not r["h3"]["post_drift"]["rejected_h3"]


def test_bad_support(tmp_path):
    p=tmp_path/"checkpoint.json"
    write(p,bad_support=True)
    with pytest.raises(ValueError,match="support mismatch"):
        audit_registered_checkpoint(p)


def test_bad_external_digest(tmp_path):
    p=tmp_path/"checkpoint.json"
    write(p)
    with pytest.raises(ValueError,match="digest mismatch"):
        audit_registered_checkpoint(p,expected_sha256="0"*64)
