import copy
import importlib.util
import json
from pathlib import Path

import pytest

from quantai.btcx.paired_threshold_bounds import (
    exhaustive_synthetic_witness,
    generated_strata,
    paired_policy_bounds,
)

spec=importlib.util.spec_from_file_location("paired_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_btcx_paired_threshold_bounds.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_exhaustive_pooled_and_macro_shared_assignments():
    r=exhaustive_synthetic_witness()
    assert r["nodes"]==12 and r["unknown"]==8
    assert r["feasible_assignments"]==182
    assert r["metric_envelope_checks"]==32 and r["violations"]==0
    assert r["aggregate_receipt"]["pooled"]["feasible_assignments"]==182
    assert r["aggregate_receipt"]["stratified_macro"]["feasible_assignments"]==182


def test_identical_policy_exact_delta_tighter_than_naive():
    strata=generated_strata([0,1,0,1],[0,1,0,1],[0,1,-1,-1],["x"]*4)
    x=paired_policy_bounds(strata)
    f=x["pooled"]["paired_delta_b_minus_a"]["f1"]
    assert f["min"]==f["max"]==0
    lo,hi=f["naive_independent_difference_interval"]
    assert lo<0<hi
    assert not f["both_delta_signs_possible"]


def test_nested_policy_overlap_and_confusion_monotonicity():
    strata=generated_strata([0,0,1,0],[1,0,1,0],[1,0,-1,-1],["x"]*4)
    r=paired_policy_bounds(strata,nesting="a_subset_b")
    assert r["fixed_predicted_positive_delta_b_minus_a"]==1
    assert r["pooled"]["confusion_delta_b_minus_a"]["tp"]["min"]==1
    assert r["pooled"]["confusion_delta_b_minus_a"]["fp"]["min"]==0
    with pytest.raises(ValueError,match="contradict"):
        paired_policy_bounds(strata,nesting="b_subset_a")


def test_undefined_support_is_counted_not_zero_filled():
    strata=generated_strata([0,0],[0,0],[-1,-1],["x"]*2)
    r=paired_policy_bounds(strata)
    precision=r["pooled"]["paired_delta_b_minus_a"]["precision"]
    assert precision["min"] is None and precision["undefined_assignments"]==4
    balanced=r["pooled"]["paired_delta_b_minus_a"]["balanced_accuracy"]
    assert balanced["min"]==balanced["max"]==0
    assert balanced["defined_assignments"]==2 and balanced["undefined_assignments"]==2
    assert r["stratified_macro"]["macro_paired_delta_b_minus_a"]["balanced_accuracy"]["defined_assignments"]==2


def test_shared_global_count_constraint_local_ranges_and_macro_undefined():
    strata=generated_strata([0,1,0,0,1],[1,0,0,0,1],[-1]*5,["a"]*3+["b"]*2)
    r=paired_policy_bounds(strata,positive_count_range=[4,4])
    assert r["pooled"]["feasible_assignments"]==5
    assert [x["local_feasible_count_range"] for x in r["strata"]]==[[2,3],[1,2]]
    # Both strata cannot have both classes when only one negative exists globally.
    b=r["stratified_macro"]["macro_paired_delta_b_minus_a"]["balanced_accuracy"]
    assert b["min"] is None and b["defined_assignments"]==0 and b["undefined_assignments"]==5


def test_malformed_overlap_budget_and_count_range():
    s=generated_strata([1,0],[1,0],[-1,1],["x","x"])
    bad=copy.deepcopy(s)
    bad[0]["cells"][0]["unknown"]=-1
    with pytest.raises(ValueError,match="count"):
        paired_policy_bounds(bad)
    bad=copy.deepcopy(s)
    bad[0]["cells"][0]["unknown"]=41
    with pytest.raises(ValueError,match="budget"):
        paired_policy_bounds(bad)
    bad=copy.deepcopy(s)
    bad[0]["cells"][1]["a"]=0
    bad[0]["cells"][1]["b"]=0
    with pytest.raises(ValueError,match="duplicate"):
        paired_policy_bounds(bad)
    with pytest.raises(ValueError,match="outside support"):
        paired_policy_bounds(s,positive_count_range=[0,2])


def test_strict_aggregate_cli_schema(tmp_path):
    p=tmp_path/"aggregate.json"
    strata=generated_strata([1,0],[1,0],[-1,1],["x","x"])
    p.write_text(json.dumps({"strata":strata,"positive_count_range":None,"nesting":None}))
    obj,digest=cli.read_input(p)
    assert len(digest)==64 and paired_policy_bounds(**obj)["n"]==2
    p.write_text('{"strata":[],"strata":[],"positive_count_range":null,"nesting":null}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_input(p)
    p.write_text('{"strata":[],"positive_count_range":NaN,"nesting":null}')
    with pytest.raises(ValueError,match="non-finite"):
        cli.read_input(p)
