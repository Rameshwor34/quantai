"""Known-truth split/weighted conformal finite-sample witnesses."""
from copy import deepcopy

import numpy as np
import pytest
from scipy.stats import norm

from quantai.validate import conformal_shift as cs


@pytest.fixture(scope="module")
def receipt():
    return cs.run_conformal_shift()


def test_m767_known_shift_and_no_test_label_fit():
    stationary=cs.generate_cohorts("stationary",0)
    covariate=cs.generate_cohorts("covariate_shift",0)
    concept=cs.generate_cohorts("concept_shift",0)
    for key in stationary["calibration"]:
        np.testing.assert_array_equal(stationary["calibration"][key],covariate["calibration"][key])
        np.testing.assert_array_equal(stationary["calibration"][key],concept["calibration"][key])
    np.testing.assert_allclose(covariate["test"]["x"]-stationary["test"]["x"],1.4)
    np.testing.assert_allclose(concept["test"]["true_mean"]-concept["test"]["center"],1.5)
    before=cs.issue_radii(concept["calibration"],concept["test"],"concept_shift")
    changed=deepcopy(concept["test"])
    changed["y"]+=100
    changed["true_mean"]-=100
    after=cs.issue_radii(concept["calibration"],changed,"concept_shift")
    for method in before:
        np.testing.assert_array_equal(before[method],after[method])


def test_m768_exact_finite_sample_quantile_and_infinity():
    assert cs.split_radius(np.arange(9,dtype=float))==8
    assert np.isinf(cs.split_radius(np.arange(8,dtype=float)))
    assert np.isinf(cs.split_radius(np.array([])))
    assert cs.split_radius(np.array([0.,1.,1.,1.]),alpha=.4)==1
    with pytest.raises(ValueError):
        cs.split_radius(np.array([-1.]))


def test_m769_mondrian_tiny_group_infinite():
    rng=np.random.default_rng(1)
    calibration={"x":rng.normal(size=20),"center":np.zeros(20),"sigma":np.ones(20),"group":np.r_[np.zeros(19),1],
                 "y":rng.normal(size=20)}
    test={"x":np.array([0.,1.]),"sigma":np.ones(2),"group":np.array([0,1])}
    radius=cs.issue_radii(calibration,test,"stationary")["mondrian_group"]
    assert np.isfinite(radius[0]) and np.isinf(radius[1])


def test_m770_weighted_test_mass_and_equal_weight_identity():
    s=np.arange(9,dtype=float)
    np.testing.assert_allclose(cs.weighted_radius(s,np.ones(9),np.ones(2)),cs.split_radius(s))
    weighted=cs.weighted_radius(s,np.ones(9),np.array([1.,20.]))
    assert weighted[0]==8 and np.isinf(weighted[1])
    assert cs.density_ratio(np.array([0.]),1.4)[0]==pytest.approx(np.exp(-1.4**2/2))
    with pytest.raises(ValueError):
        cs.weighted_radius(s,np.ones(9),np.array([0.]))
    # Inputs are individually finite, but their sum (or calibration+test mass) may overflow.
    with pytest.raises(ValueError,match="accumulation overflow"):
        cs.weighted_radius(np.array([1.,2.]),np.array([1e308,1e308]),np.array([1.]))
    with pytest.raises(ValueError,match="accumulation overflow"):
        cs.weighted_radius(np.array([1.]),np.array([1e308]),np.array([1e308]))


def test_m771_expected_coverage_and_finite_width_semantics(receipt):
    center=np.zeros(2)
    result=cs.coverage_metrics(center,np.array([1.,np.inf]),np.array([.5,20.]),center,np.ones(2))
    assert result["empirical_coverage"]==1
    assert result["expected_predictor_conditional_coverage"]==pytest.approx((2*norm.cdf(1))/2)
    assert result["infinite_rate"]==.5 and result["mean_finite_width"]==2
    all_inf=cs.coverage_metrics(center,np.array([np.inf,np.inf]),center,center,np.ones(2))
    assert all_inf["mean_finite_width"] is None and all_inf["infinite_rate"]==1
    for cell in receipt["cells"]:
        for method in cell["methods"].values():
            assert method["overall"]["empirical_coverage"]["defined_panels"]==32
            assert sum(g["observations_descriptive"] for g in method["groups"].values())==32*512
    assert receipt["cells"][1]["known_ratio_covariate_shift_condition"]
    assert not receipt["cells"][2]["known_ratio_covariate_shift_condition"]


def test_m772_receipt_and_reproducibility(receipt):
    assert cs.verify_conformal_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["regime"]="unknown"
    assert not cs.verify_conformal_receipt(changed)
    assert cs.evaluate_panel("covariate_shift",31)==cs.evaluate_panel("covariate_shift",31)
