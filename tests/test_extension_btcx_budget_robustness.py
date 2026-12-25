import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from quantai.btcx.aggregate_budget_robustness import (
    allocation_bounds,
    budget_frontier,
    compare_allocations,
    enumerate_allocations,
    exhaustive_synthetic_witness,
    synthetic_scenario,
    tie_weights,
    validate_scenario,
)

spec=importlib.util.spec_from_file_location("budget_cli",Path(__file__).resolve().parents[1]/"scripts"/"audit_btcx_budget_robustness.py")
cli=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


def test_uniform_boundary_tie_expectations():
    groups=[{"known_positive":1,"known_negative":1,"unknown":2},{"known_positive":0,"known_negative":2,"unknown":1}]
    assert tie_weights(groups,2)==[.5,0.]
    assert tie_weights(groups,5)==[1.,1/3]
    step=[{"name":"toy","cap":4,"unknown_positive_range":[0,3],"groups":groups}]
    r=allocation_bounds(step,[2],budget=2,positive_count_range=[2,2])
    assert r["per_step"][0]["expected_known_positive"]==.5
    assert r["per_step"][0]["expected_unknown"]==1
    assert r["bounds"]["latent_expected_positive_yield_bounds"]==[1.,1.5]
    assert r["bounds"]["latent_expected_recall_bounds"]==pytest.approx([1/3,.5])


def test_exhaustive_allocation_frontier_and_shared_labels():
    r=exhaustive_synthetic_witness()
    assert r["violations"]==0
    assert r["unknown_label_assignments"]>0
    assert r["envelope_checks"]==r["allocations"]*3+1
    rows=r["frontier"]["all_allocations"]
    for objective,extreme in r["frontier"]["objective_extrema"].items():
        assert extreme["value"]==max(a[objective] for a in rows)
        assert all(any(a["allocation"]==x and a[objective]==pytest.approx(extreme["value"]) for a in rows)
                   for x in extreme["tied_allocations"])
    for p in r["frontier"]["nondominated_allocations"]:
        assert not any(all(q[k]>=p[k]-1e-12 for k in ("worst_case_yield","best_case_yield","known_positive_expected_review")) and
                       any(q[k]>p[k]+1e-12 for k in ("worst_case_yield","best_case_yield","known_positive_expected_review"))
                       for q in rows)


def test_shared_label_delta_tighter_than_independently_subtracted():
    steps=synthetic_scenario()
    r=compare_allocations(steps,[2,2,0],[2,2,0],budget=4,positive_count_range=[3,4])
    assert r["delta_candidate_minus_reference"]["latent_expected_positive_yield_bounds"]==[0.,0.]
    lo,hi=r["naive_independent_yield_difference_interval"]
    assert lo<0<hi
    x=compare_allocations(steps,[2,2,0],[1,1,2],budget=4,positive_count_range=[3,4])
    lo,hi=x["naive_independent_yield_difference_interval"]
    a,b=x["delta_candidate_minus_reference"]["latent_expected_positive_yield_bounds"]
    assert lo<=a<=b<=hi


def test_recall_undefined_when_no_latent_positives():
    s=[{"name":"empty-positive","cap":1,"unknown_positive_range":[0,1],
        "groups":[{"known_positive":0,"known_negative":1,"unknown":1}]}]
    a=allocation_bounds(s,[1],budget=1,positive_count_range=[0,0])
    assert a["bounds"]["latent_expected_recall_bounds"] is None
    assert a["bounds"]["recall_undefined_count_values"]==[0]
    b=allocation_bounds(s,[1],budget=1)
    assert b["bounds"]["latent_expected_recall_bounds"]==[.5,.5]
    assert b["bounds"]["recall_undefined_count_values"]==[0]


def test_infeasible_constraints_caps_and_allocation_budget():
    steps=synthetic_scenario()
    with pytest.raises(ValueError,match="incompatible"):
        validate_scenario(steps,budget=4,positive_count_range=[0,0])
    with pytest.raises(ValueError,match="combined caps"):
        validate_scenario(steps,budget=9)
    with pytest.raises(ValueError,match="exact fixed"):
        allocation_bounds(steps,[1,1,1],budget=4)
    bad=copy.deepcopy(steps)
    bad[0]["groups"][0]["unknown"]=61
    with pytest.raises(ValueError,match="resource"):
        validate_scenario(bad,budget=4)
    with pytest.raises(ValueError,match="candidate allocation budget"):
        enumerate_allocations([30]*6,30)


def test_no_unknown_bounds_collapse():
    s=[{"name":"known-only","cap":2,"unknown_positive_range":[0,0],
        "groups":[{"known_positive":1,"known_negative":1,"unknown":0}]}]
    r=budget_frontier(s,budget=1)
    assert r["candidate_allocations"]==1
    a=allocation_bounds(s,[1],budget=1)["bounds"]
    np.testing.assert_allclose(a["latent_expected_positive_yield_bounds"],[.5,.5])


def test_external_cli_strict_json(tmp_path):
    p=tmp_path/"aggregate.json"
    obj={"steps":synthetic_scenario(),"budget":4,"positive_count_range":[3,4],"contrast":None}
    p.write_text(json.dumps(obj))
    parsed,digest=cli.read_input(p)
    assert len(digest)==64 and parsed==obj
    p.write_text('{"steps":[],"budget":4,"budget":5,"positive_count_range":null,"contrast":null}')
    with pytest.raises(ValueError,match="duplicate"):
        cli.read_input(p)
    p.write_text('{"steps":[],"budget":NaN,"positive_count_range":null,"contrast":null}')
    with pytest.raises(ValueError,match="non-finite"):
        cli.read_input(p)
