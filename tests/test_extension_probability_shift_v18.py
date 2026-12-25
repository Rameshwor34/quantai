"""Controlled proper probability score and distribution shift witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import probability_shift as ps


@pytest.fixture(scope="module")
def receipt():
    return ps.run_probability_shift()


def test_m687_fixed_cohorts_and_known_shift():
    stationary=ps.generate_cohorts("stationary",0)
    covariate=ps.generate_cohorts("covariate_shift",0)
    concept=ps.generate_cohorts("concept_shift",0)
    for phase in ("train","calibrate"):
        for key in stationary[phase]:
            np.testing.assert_array_equal(stationary[phase][key],concept[phase][key])
            np.testing.assert_array_equal(stationary[phase][key],covariate[phase][key])
    np.testing.assert_allclose(covariate["test"]["x"]-stationary["test"]["x"],1.5)
    np.testing.assert_array_equal(concept["test"]["x"],stationary["test"]["x"])
    assert np.all(concept["test"]["truth_p"]>stationary["test"]["truth_p"])


def test_m688_calibration_only_test_label_mutation():
    data=ps.generate_cohorts("concept_shift",1)
    fit=ps.fit_calibration(data["train"],data["calibrate"])
    forecast=ps.issue_probabilities(fit,data["test"])
    changed=deepcopy(data["test"])
    changed["y"]=1-changed["y"]
    changed["truth_p"]=np.zeros_like(changed["truth_p"])
    altered=ps.issue_probabilities(fit,changed)
    for method in forecast:
        np.testing.assert_array_equal(forecast[method],altered[method])
    assert fit["platt_slope"]>0


def test_m689_exact_expected_loss_decomposition_endpoints():
    q=np.array([0.,.2,.8,1.])
    p=np.array([0.,.4,.6,1.])
    y=np.array([0,0,1,1])
    score=ps.proper_scores(q,p,y)
    assert score["brier_regret"]==pytest.approx(np.mean((q-p)**2))
    assert score["log_regret_kl"]>=0
    assert abs(score["brier_identity_error"])<1e-14
    assert abs(score["log_identity_error"])<1e-14
    assert score["log_clipped_forecasts"]==2
    oracle=ps.proper_scores(p,p,y)
    assert oracle["brier_regret"]==0 and oracle["log_regret_kl"]==pytest.approx(0,abs=1e-10)


def test_m690_fixed_reliability_bins_empty_and_known_rate():
    q=np.array([.05,.05,.95])
    p=np.array([.10,.10,.90])
    y=np.array([0,1,1])
    r=ps.reliability(q,p,y)
    assert sum(b["count"] for b in r["bins"])==3
    assert r["bins"][1]["count"]==0
    assert r["bins"][1]["observed_rate"] is None
    assert r["known_expected_weighted_gap"]==pytest.approx(.05)


def test_m691_complete_shift_results_and_oracle(receipt):
    assert len(receipt["cells"])==3
    for cell in receipt["cells"]:
        assert cell["test_observations"]==32*512
        assert sum(cell["methods"]["raw"]["bin_counts"])==cell["test_observations"]
        assert cell["methods"]["oracle"]["proper"]["brier_regret"]["mean"]==0
        for method in cell["methods"].values():
            assert method["maximum_brier_identity_error"]<1e-12
            assert method["maximum_log_identity_error"]<1e-12
            assert sum(g["observations"] for g in method["subgroups"].values())==cell["test_observations"]
            assert sum(b["count"] for b in method["bins"])==cell["test_observations"]
            for subgroup in method["subgroups"].values():
                assert sum(b["count"] for b in subgroup["bins"])==subgroup["observations"]
    stationary=receipt["cells"][0]
    assert stationary["paired_raw_minus_platt"]["brier_regret"]["mean"]>0


def test_m692_receipt_hash_and_deterministic_panel(receipt):
    assert ps.verify_probability_receipt(receipt)
    altered=deepcopy(receipt)
    altered["cells"][0]["regime"]="wrong"
    assert not ps.verify_probability_receipt(altered)
    assert ps.evaluate_panel("stationary",0)==ps.evaluate_panel("stationary",0)
