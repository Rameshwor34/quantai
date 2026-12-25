"""Synthetic rank reliability and group-neutral tie witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import rank_reliability as rr


@pytest.fixture(scope="module")
def receipt():
    return rr.run_rank_reliability()


def test_m847_fixed_dgp_and_next_bar_alignment():
    a=rr.generate_panel("null",0)
    b=rr.generate_panel("within_signal",0)
    rr.validate_panel(a)
    np.testing.assert_allclose(b["realized_return"]-a["realized_return"],b["expected_return"],atol=1e-14)
    assert np.array_equal(b["target"],b["issue"]+1)
    bad=deepcopy(b)
    bad["target"][1]+=1
    with pytest.raises(ValueError,match="next-bar"):
        rr.validate_panel(bad)
    bad=deepcopy(b)
    bad["issue"][1]=bad["issue"][0]
    with pytest.raises(ValueError,match="ordered"):
        rr.validate_panel(bad)


def test_m848_tie_aware_rank_and_undefined_group():
    scores=np.array([[1.,2.,2.,4.],[1.,1.,1.,1.]])
    returns=np.array([[1.,2.,2.,4.],[1.,2.,3.,4.]])
    ic=rr.daily_spearman(scores,returns)
    assert ic[0]==pytest.approx(1)
    assert np.isnan(ic[1])
    panel=rr.generate_panel("group_only",0)
    within,counts=rr.group_rank_ic(panel["scores"]["group_factor"],panel["realized_return"],panel["groups"])
    assert np.isnan(within).all() and (counts==0).all()


def test_m849_fractional_ties_permutation_neutrality():
    x=np.array([[0.,1.,1.,1.,2.,2.,2.,3.]])
    w=rr.fractional_long_short(x)
    order=np.array([6,1,0,7,2,5,4,3])
    np.testing.assert_allclose(rr.fractional_long_short(x[:,order]),w[:,order])
    assert w.sum()==pytest.approx(0)
    assert np.abs(w).sum()==pytest.approx(1)
    panel=rr.generate_panel("group_only",0)
    neutral=rr.issue_weights(panel,"group_factor","group_neutral")
    assert (neutral==0).all()
    global_w=rr.issue_weights(panel,"group_factor","global")
    assert np.allclose(np.abs(global_w).sum(axis=1),1)


def test_m850_future_label_mutation_and_oracle_regret():
    panel=rr.generate_panel("within_signal",1)
    w=rr.issue_weights(panel,"combined","global")
    changed=deepcopy(panel)
    changed["realized_return"]+=100
    changed["expected_return"]-=50
    np.testing.assert_array_equal(w,rr.issue_weights(changed,"combined","global"))
    result=rr.evaluate_panel("group_only",0)["arms"]["group_factor"]["policies"]
    assert result["global"]["expected_mean_spread"]>0
    assert result["group_neutral"]["expected_mean_spread"]==0
    assert result["group_neutral"]["max_absolute_group_net"]==0
    assert result["global"]["expected_regret"]>=-1e-12


def test_m851_synchronous_block_undefined_and_complete_mc(receipt):
    x=np.array([np.nan,1.,2.,3.])
    indices=np.array([[0,0,0,0],[1,2,3,0],[1,1,2,2]])
    result=rr.block_interval(x,indices)
    assert result["defined_dates"]==3 and result["valid_draws"]==2
    with pytest.raises(ValueError,match="resampling"):
        rr.block_interval(x,indices.astype(float))
    undefined=rr.block_interval(np.full(4,np.nan),indices)
    assert undefined["valid_draws"]==0 and undefined["ci_low"] is None
    assert len(receipt["cells"])==3
    group_only=receipt["cells"][2]["arms"]["group_factor"]
    assert group_only["within_ic"]["defined_panels"]==0
    assert group_only["defined_within_dates"]["mean"]==0
    assert group_only["policies"]["group_neutral"]["zero_exposure_dates"]["mean"]==96


def test_m852_repeatable_receipt_and_tamper(receipt):
    assert rr.verify_rank_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["regime"]="unknown"
    assert not rr.verify_rank_receipt(changed)
    assert rr.evaluate_panel("null",0)==rr.evaluate_panel("null",0)
