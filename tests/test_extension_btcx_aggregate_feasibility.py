import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from quantai.btcx.aggregate_feasibility import (
    audit_aggregate,
    exact_confusion_from_bins,
    exhaustive_rank_witness,
    rank_bounds,
    threshold_metric_feasibility,
)
from quantai.btcx.diagnostics import probability_diagnostics
from quantai.btcx.protocol import binary_metrics

spec=importlib.util.spec_from_file_location("fixture_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_btcx_aggregate_feasibility.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_integer_threshold_and_zero_tp_interval():
    m=binary_metrics(np.array([1,1,0,0]),np.array([.8,.1,.7,.2]))
    r=threshold_metric_feasibility(m)
    assert r["tp"]==1 and r["fn"]==1 and r["fp_bounds"]==[1,1] and r["tn_bounds"]==[1,1]
    zero=binary_metrics([1,1,0,0],[.1,.2,.9,.8])
    assert threshold_metric_feasibility(zero)["fp_bounds"]==[0,2]
    no_pos=binary_metrics([0,0],[.5,.9])
    assert threshold_metric_feasibility(no_pos)["fp_bounds"]==[0,2]


def test_fractional_tp_and_impossible_fp_rejected():
    m=binary_metrics([1,1,0,0],[.8,.1,.7,.2])
    m.update(recall_illicit=.25,precision_illicit=.5,f1_illicit=1/3)
    with pytest.raises(ValueError,match="integer count"):
        threshold_metric_feasibility(m)
    m.update(recall_illicit=.5,precision_illicit=.25,f1_illicit=1/3)
    with pytest.raises(ValueError,match="false positive"):
        threshold_metric_feasibility(m)


def test_exact_threshold_includes_ties_at_half():
    y=[1,0,1,0]
    p=[.5,.5,.49,.49]
    r=exact_confusion_from_bins(binary_metrics(y,p),probability_diagnostics(y,p))
    assert (r["tp"],r["fp"],r["fn"],r["tn"])==(1,1,1,1)


def test_bin_confusion_contradiction_even_when_metric_integer_feasible():
    y=[1,0,1,0]
    p=[.95,.85,.75,.65]
    m=binary_metrics(y,p)
    m.update(precision_illicit=.5,recall_illicit=.5,f1_illicit=.5)
    threshold_metric_feasibility(m)
    with pytest.raises(ValueError,match="confusion contradicts"):
        exact_confusion_from_bins(m,probability_diagnostics(y,p))


@pytest.mark.parametrize("field,value",[("pr_auc_illicit",.6),("recall_at_top_k",0.)])
def test_impossible_rank_metric_in_fine_bins(field,value):
    y=[1,0,1,0]
    p=[.95,.85,.75,.65]
    m=binary_metrics(y,p)
    m[field]=value
    threshold_metric_feasibility(m)
    with pytest.raises(ValueError,match="reliability partition"):
        exact_confusion_from_bins(m,probability_diagnostics(y,p))


def test_exhaustive_rank_and_ties_bounds():
    r=exhaustive_rank_witness()
    assert r["nodes"]==7 and r["cases"]>20 and r["violations"]==0
    assert r["observed_ap_range"]==pytest.approx(r["analytic_bounds"]["ap_bounds"])
    assert r["observed_top_k_recall_range"]==pytest.approx(r["analytic_bounds"]["top_k_recall_bounds"])
    assert rank_bounds([(0,3)])["ap_bounds"]==[0,0]


def test_cross_window_and_per_step_fp_ambiguity():
    record,support=cli.synthetic_aggregate()
    x=audit_aggregate(record,support)
    assert x["all_checks_passed"] and not x["decision_valid"]
    assert (x["windows"]["pooled"]["tp"],x["windows"]["pooled"]["fp"],
            x["windows"]["pooled"]["fn"],x["windows"]["pooled"]["tn"])==(3,6,4,3)
    assert x["per_step_accounting"]["pooled"]["per_step_fp_interval"]==[2,7]
    assert x["per_step_accounting"]["pooled"]["steps_with_unidentified_fp"]==2
    bad=copy.deepcopy(record)
    bad["per_step"]["36"].update(precision_illicit=1.,recall_illicit=.5,f1_illicit=2/3,pr_auc_illicit=.75,recall_at_top_k=.5)
    with pytest.raises(ValueError,match="true-positive/false-negative"):
        audit_aggregate(bad,support)


def test_external_json_contract_rejects_duplicates_and_raw_fields(tmp_path):
    p=tmp_path/"aggregate.json"
    p.write_text('{"threshold":0.5,"threshold":0.5,"support":{},"record":{}}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_strict(p)
    record,support=cli.synthetic_aggregate()
    p.write_text(json.dumps({"threshold":.5,"support":support,"record":record}))
    obj,digest=cli.read_strict(p)
    assert len(digest)==64 and audit_aggregate(**obj)["all_checks_passed"]
    record["predictions"]=[.2]
    with pytest.raises(ValueError,match="schema"):
        audit_aggregate(record,support)
