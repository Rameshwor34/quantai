"""Calibration-only selective risk and abstention witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import selective_abstention as sa


@pytest.fixture(scope="module")
def receipt():
    return sa.run_selective_study()


def test_m727_fixed_shift_and_known_truth():
    a=sa.generate_cohorts("stationary",0)
    b=sa.generate_cohorts("covariate_shift",0)
    c=sa.generate_cohorts("concept_ranking_shift",0)
    for key in a["calibration"]:
        np.testing.assert_array_equal(a["calibration"][key],b["calibration"][key])
        np.testing.assert_array_equal(a["calibration"][key],c["calibration"][key])
    np.testing.assert_allclose(b["test"]["x"]-a["test"]["x"],1.2)
    np.testing.assert_array_equal(c["test"]["forecast"],a["test"]["forecast"])
    group=c["test"]["group"]==1
    np.testing.assert_allclose(c["test"]["true_p"][group],1-a["test"]["true_p"][group])


def test_m728_calibration_only_cp_and_abstain_all():
    assert sa.cp_upper(0,100,.01)==pytest.approx(1-.01**(1/100))
    data=sa.generate_cohorts("concept_ranking_shift",0)
    fit=sa.fit_thresholds(data["calibration"])
    changed=deepcopy(data["test"])
    changed["y"]=1-changed["y"]
    for cutoff in fit["thresholds"].values():
        np.testing.assert_array_equal(sa.issue_acceptance(data["test"]["forecast"],cutoff),
                                      sa.issue_acceptance(changed["forecast"],cutoff))
    forced=sa.fit_thresholds({"forecast":np.ones(100)*.95,"y":np.zeros(100)})
    assert forced["thresholds"]["risk_calibration_control"] is None
    assert forced["risk_upper_bound"] is None
    assert not sa.issue_acceptance(np.array([.99]),None).any()


def test_m729_known_risk_and_abstention_cost_identity():
    q=np.array([.8,.2,.6,.4])
    p=np.array([.9,.1,.5,.7])
    y=np.array([1,0,0,1])
    accepted=np.array([True,True,False,False])
    out=sa.selective_metrics(q,p,y,accepted)
    assert out["known_expected_accepted_risk"]==pytest.approx(.1)
    assert out["observed_accepted_risk"]==0
    assert out["known_expected_selective_loss"]==pytest.approx(.125)
    assert out["expected_loss_identity_error"]==pytest.approx(0)
    none=sa.selective_metrics(q,p,y,np.zeros(4,dtype=bool))
    assert none["known_expected_accepted_risk"] is None
    assert none["known_expected_selective_loss"]==pytest.approx(.15)


def test_m730_exact_matched_count_and_oracle_expected_risk():
    data=sa.generate_cohorts("concept_ranking_shift",2)["test"]
    q,p,y=data["forecast"],data["true_p"],data["y"]
    accepted=sa.issue_acceptance(q,.8)
    methods=sa.matched_comparators(q,p,accepted,5)
    assert all(mask.sum()==accepted.sum() for mask in methods.values())
    scores={m:sa.selective_metrics(q,p,y,mask) for m,mask in methods.items()}
    assert scores["oracle_matched_count"]["known_expected_accepted_risk"]<=scores["confidence"]["known_expected_accepted_risk"]
    assert scores["oracle_matched_count"]["known_expected_accepted_risk"]<=scores["random_matched_count"]["known_expected_accepted_risk"]


def test_m731_complete_shift_and_panel_mc(receipt):
    assert len(receipt["cells"])==3
    for cell in receipt["cells"]:
        for policy in cell["policies"].values():
            counts=[r["overall"]["accepted_total_descriptive"] for r in policy.values()]
            assert len(set(counts))==1
            for method in policy.values():
                r=method["overall"]
                assert r["max_expected_loss_identity_error"]<1e-12
                assert r["coverage"]["defined_panels"]==32
                assert r["abstain_all_rate"]["panels"]==32
    stationary=receipt["cells"][0]["policies"]["risk_calibration_control"]["confidence"]["overall"]
    shifted=receipt["cells"][2]["policies"]["risk_calibration_control"]["confidence"]["overall"]
    assert shifted["known_expected_accepted_risk"]["mean"]>stationary["known_expected_accepted_risk"]["mean"]


def test_m732_receipt_and_repeatable_panel(receipt):
    assert sa.verify_selective_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["regime"]="wrong"
    assert not sa.verify_selective_receipt(changed)
    assert sa.evaluate_panel("stationary",0)==sa.evaluate_panel("stationary",0)
