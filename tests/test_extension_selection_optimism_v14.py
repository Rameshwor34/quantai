"""Known-truth adaptive search and repeated evaluation witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import selection_optimism as so


@pytest.fixture(scope="module")
def receipt():
    return so.run_selection_optimism()


def test_m527_nested_candidates_truth_and_phase_gap():
    small,truth=so.generate_paths(4,.8,"null",0)
    large,planted=so.generate_paths(64,.8,"planted",0)
    assert all(v.shape==(100,4) for v in small.values())
    for phase in so.PHASES:
        np.testing.assert_allclose(large[phase][:,:4]-planted[:4],small[phase],atol=1e-15)
    assert truth.sum()==0 and planted[0]==.25
    phases=list(so.schedule().values())
    for previous,next_phase in zip(phases,phases[1:],strict=False):
        assert next_phase["start"]-previous["end_exclusive"]==5
    with pytest.raises(ValueError,match="unknown"):
        so.generate_paths(128,0.,"null",0)


def test_m528_honest_selection_no_future_access():
    paths,truth=so.generate_paths(16,0.,"planted",1)
    original=so.audit_panel(paths,truth)
    changed=deepcopy(paths)
    changed["test"][:,3]+=100
    changed["holdout"][:,5]+=100
    altered=so.audit_panel(changed,truth)
    assert altered["honest_tune"]["candidate"]==original["honest_tune"]["candidate"]
    assert altered["invalid_test_selected"]["candidate"]==3
    assert altered["invalid_holdout_reselected"]["candidate"]==5
    assert not original["honest_tune"]["invalid_selection_protocol"]


def test_m529_known_truth_optimism_and_regret():
    paths,truth=so.generate_paths(16,.8,"planted",2)
    result=so.audit_panel(paths,truth)
    for r in result.values():
        assert r["optimism_vs_truth"]==pytest.approx(r["reported_score"]-r["true_effect"])
        assert r["optimism_vs_witness"]==pytest.approx(r["reported_score"]-r["witness_score"])
        assert r["selection_regret"]==pytest.approx(.25-r["true_effect"])
    assert result["invalid_test_selected"]["reported_score"]>=result["honest_tune"]["reported_score"]


def test_m530_paired_search_inflation_not_candidate_as_sample(receipt):
    assert len(receipt["cells"])==12
    rows=receipt["paired_search_inflation"]
    assert len(rows)==32
    selected=next(r for r in rows if r["pattern"]=="null" and r["correlation"]==0 and r["candidate_count"]==64 and r["arm"]=="invalid_test_selected")
    assert selected["paired_optimism_vs_witness_delta"]["replicates"]==64
    assert selected["paired_optimism_vs_witness_delta"]["mean"]>0


def test_m531_repeated_look_invalid_and_mc_uncertainty(receipt):
    x=np.zeros((100,4))
    x[:25,2]=4
    candidate,bars,reported=so.repeated_peek(x)
    assert (candidate,bars,reported)==(2,25,4)
    for cell in receipt["cells"]:
        assert sum(cell["invalid_look_counts"].values())==64
        for arm in so.ARMS:
            rate=cell["arms"][arm]["apparent_skill_rate"]
            assert rate["replicates"]==64 and rate["mc_ci_low"]<=rate["rate"]<=rate["mc_ci_high"]
    zero=so._rate([False]*64)
    assert zero["mc_ci_high"]==pytest.approx(1-.025**(1/64))


def test_m532_deterministic_receipt_tamper(receipt):
    assert so.verify_selection_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["candidate_count"]=99
    assert not so.verify_selection_receipt(changed)
    paths,truth=so.generate_paths(64,.8,"null",63)
    a=so.audit_panel(paths,truth)
    b=so.audit_panel(*so.generate_paths(64,.8,"null",63))
    assert a==b
