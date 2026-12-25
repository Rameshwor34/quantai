from fractions import Fraction

import pytest

from quantai.btcx.ranking_prevalence import (
    compare,
    observed_prior,
    ranking,
    replica_histograms,
    run_generated_campaign,
)


def test_ties_exact_auc_and_ap():
    r=ranking([1,1],[1,1],Fraction(1,3))
    assert r["roc_auc"]==Fraction(1,2)
    assert r["average_precision"]==Fraction(1,3)
    assert r["curve"][-1]["precision"]==Fraction(1,3)
    perfect=ranking([2,0],[0,3],Fraction(1,20))
    assert perfect["roc_auc"]==perfect["average_precision"]==1
    reverse=ranking([0,2],[3,0],Fraction(1,20))
    assert reverse["roc_auc"]==0 and reverse["average_precision"]==Fraction(1,20)


def test_fail_closed_inputs():
    for p,n,q in (([0],[1],Fraction(1,2)),([1],[0],Fraction(1,2)),
                   ([1,0],[1],Fraction(1,2)),([True],[1],Fraction(1,2)),
                   ([1],[-1],Fraction(1,2)),([1],[1],0),([1],[1],.5)):
        with pytest.raises(ValueError):
            ranking(p,n,q)


def test_prior_transport_replication():
    p,n=[3,7,0],[0,1,4]
    q=Fraction(2,17)
    rp,rn=replica_histograms(p,n,q)
    assert observed_prior(rp,rn)==q
    assert ranking(p,n,q)==ranking(rp,rn,q)
    assert ranking(p,n,Fraction(1,2))["roc_auc"]==ranking(p,n,q)["roc_auc"]


def test_pure_prior_and_shape_attribution():
    pre=((8,2),(2,8))
    prior=compare(pre,((8,2),(38,152)))
    assert prior["standardized_ap_change"]==prior["auc_change"]==0
    assert prior["two_factor"]["attribution"]["class_conditional_shape"]==0
    assert prior["three_factor"]["attribution"]["negative_shape"]==0
    shape=compare(pre,((9,1),(1,9)))
    for key in ("two_factor","three_factor"):
        assert shape[key]["attribution"]["prevalence"]==0
        assert shape[key]["exact_residual"]==0


def test_sign_reversal_and_factorial_path_accounting():
    r=compare(((8,2),(2,8)),((9,1),(19,171)))
    assert r["ranking_sign_reversal"]
    assert r["observed_ap_change"]<0<r["standardized_ap_change"]
    assert r["auc_change"]>0
    assert r["three_factor"]["path_count"]==6
    assert sum(r["three_factor"]["attribution"].values())==r["observed_ap_change"]
    assert len(r["three_factor"]["factorial_ap"])==8
    assert len(r["two_factor"]["factorial_ap"])==4


def test_exhaustive_campaign():
    d=run_generated_campaign()
    assert d["exact_checks"]=={"histogram_pairs":676,"priors_per_pair":5,
                               "replication_checks":3380,"auc_invariance_checks":2704,
                               "ap_monotonicity_checks":2704,"violations":0}
    assert d["regimes"]["opposed_prior_shape"]["ranking_sign_reversal"]
