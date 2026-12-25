import copy
import hashlib
import json

import numpy as np
import polars as pl
import pytest
from test_extension_btcx_registered_resume import tiny

from quantai.btcx.calibration_receipt import (
    GRID,
    _canonical,
    audit_checkpoint,
    brier_bin_bounds,
    file_sha,
    support_from_arrays,
    verify_quality,
)
from quantai.btcx.protocol import PROTOCOL, evaluate_test_predictions


def fixture(tmp_path):
    graph=tiny()
    path=tmp_path/"elliptic_nodes.parquet"
    pl.DataFrame({"step":graph.step,"label":graph.labels}).write_parquet(path)
    ix=np.flatnonzero(graph.step>=35)
    p=np.array([.1,.8,.2,.6,.3,.7,.4,.9])
    record=evaluate_test_predictions(graph,ix,p)
    support=support_from_arrays(graph.labels,graph.step)
    manifest={"version":"registered-resume-v1","protocol":PROTOCOL,"threshold":.5,"train_kwargs":{},
              "pair_grid":list(GRID),"full_shape_and_file_identity":False,"known_class_support":support,
              "input_files":[file_sha(path)]}
    payload={"manifest":manifest,"records":{GRID[0]:record}}
    cp=tmp_path/"checkpoint.json"
    write(cp,payload)
    return cp,path,payload


def write(path,payload):
    path.write_text(json.dumps({"payload":payload,"sha256":hashlib.sha256(_canonical(payload)).hexdigest()}))


def test_partial_receipt_independent_support_and_no_verdict(tmp_path):
    cp,source,_=fixture(tmp_path)
    r=audit_checkpoint(cp,node_parquet=source)
    assert r["completed_pairs"]==1 and r["calibration_windows_checked"]==3
    assert r["independent_input_support_verified"] and not r["complete_grid"]
    assert not r["decision_valid"]
    assert r["maximum_absolute_ece_residual"]<1e-12
    assert '"leaderboard"' not in json.dumps(r)
    assert '"records"' not in json.dumps(r)


def test_brier_bounds_contain_actual_bin_loss_and_extremes():
    y=np.array([1,0,1,0,1])
    p=np.array([.31,.34,.33,.39,.35])
    lo,hi=brier_bin_bounds(len(y),int(y.sum()),.3,.4,float(p.mean()))
    actual=float(np.sum((p-y)**2))
    assert lo<=actual<=hi
    lo,hi=brier_bin_bounds(2,1,0,1,.5)
    assert lo==0 and hi==2
    lo,hi=brier_bin_bounds(3,3,.5,.6,.5)
    assert lo==pytest.approx(.75) and hi==pytest.approx(.75)


def test_digest_and_manifest_mismatch(tmp_path):
    cp,source,payload=fixture(tmp_path)
    obj=json.loads(cp.read_text())
    obj["payload"]["manifest"]["threshold"]=.4
    cp.write_text(json.dumps(obj))
    with pytest.raises(ValueError,match="digest mismatch"):
        audit_checkpoint(cp)
    write(cp,obj["payload"])
    with pytest.raises(ValueError,match="protocol/grid"):
        audit_checkpoint(cp,node_parquet=source)


def test_independent_input_support_mismatch(tmp_path):
    cp,source,payload=fixture(tmp_path)
    pl.DataFrame({"step":[35,43],"label":[1,0]}).write_parquet(source)
    with pytest.raises(ValueError,match="digest/size"):
        audit_checkpoint(cp,node_parquet=source)
    payload["manifest"]["input_files"]=[file_sha(source)]
    write(cp,payload)
    with pytest.raises(ValueError,match="class support mismatch"):
        audit_checkpoint(cp,node_parquet=source)


@pytest.mark.parametrize("field,value,match",[
    ("ece",.99,"ECE"),
    ("mean_probability",.99,"weighted probability mean"),
    ("observed_climatology_relative_skill",99.,"skill identity"),
    ("brier_score",.99,"feasible bin bounds"),
])
def test_invalid_aggregate_even_with_correct_hash(tmp_path,field,value,match):
    cp,source,payload=fixture(tmp_path)
    payload["records"][GRID[0]]["probability_diagnostics"]["pooled"][field]=value
    write(cp,payload)
    with pytest.raises(ValueError,match=match):
        audit_checkpoint(cp,node_parquet=source)


def test_pooled_bin_reconciliation_and_integer_positive_count(tmp_path):
    cp,source,payload=fixture(tmp_path)
    q=payload["records"][GRID[0]]["probability_diagnostics"]["pooled"]
    occupied=next(b for b in q["bins"] if b["n"])
    occupied["observed_fraction"]=.123
    write(cp,payload)
    with pytest.raises(ValueError,match="integer positives"):
        audit_checkpoint(cp,node_parquet=source)
    cp,source,payload=fixture(tmp_path)
    # Per-step support must reconcile independently of reliability bins.
    payload["records"][GRID[0]]["per_step"]["35"]["n"]+=1
    write(cp,payload)
    with pytest.raises(ValueError,match="per-step class count"):
        audit_checkpoint(cp,node_parquet=source)


def test_complete_fixture_receipt_still_no_h3(tmp_path):
    cp,source,payload=fixture(tmp_path)
    record=payload["records"][GRID[0]]
    payload["records"]={key:copy.deepcopy(record) for key in GRID}
    write(cp,payload)
    r=audit_checkpoint(cp,node_parquet=source)
    assert r["complete_grid"] and r["calibration_windows_checked"]==90
    assert not r["decision_valid"]


def test_single_class_undefined_climatology():
    from quantai.btcx.diagnostics import probability_diagnostics
    q=probability_diagnostics(np.array([1,1]),np.array([.9,.8]))
    r=verify_quality(q,{"n":2,"n_illicit":2})
    assert r["n"]==2 and q["observed_climatology_relative_skill"] is None


def test_pooled_bin_moments_reconcile_even_if_each_window_valid(tmp_path):
    cp,source,payload=fixture(tmp_path)
    q=payload["records"][GRID[0]]["probability_diagnostics"]["pooled"]
    row=next(b for b in q["bins"] if b["n"] and b["mean_probability"]+.01<b["upper"])
    row["mean_probability"]+=.01
    occupied=[b for b in q["bins"] if b["n"]]
    q["mean_probability"]=sum(b["n"]*b["mean_probability"] for b in occupied)/q["n"]
    q["ece"]=sum(b["n"]*abs(b["mean_probability"]-b["observed_fraction"]) for b in occupied)/q["n"]
    q["brier_score"]=sum(b["n"]*(b["mean_probability"]**2-2*b["mean_probability"]*b["observed_fraction"]+
                                  b["observed_fraction"]) for b in occupied)/q["n"]
    q["observed_climatology_relative_skill"]=1-q["brier_score"]/q["observed_climatology_brier"]
    write(cp,payload)
    with pytest.raises(ValueError,match="score-mass reconciliation"):
        audit_checkpoint(cp,node_parquet=source)
