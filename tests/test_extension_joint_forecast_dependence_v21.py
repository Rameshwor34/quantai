"""Known joint covariance and portfolio tail dependence witnesses."""
from copy import deepcopy

import numpy as np
import pytest
from scipy.stats import multivariate_normal

from quantai.validate import joint_forecast_dependence as jd


@pytest.fixture(scope="module")
def receipt():
    return jd.run_joint_dependence()


def test_m807_identical_marginal_covariance_and_fixed_truth():
    for rho in jd.FORECAST_RHOS:
        cov=jd.equicorrelation(rho)
        np.testing.assert_array_equal(np.diag(cov),np.ones(4))
        assert cov[0,1]==rho
    with pytest.raises(ValueError,match="positive"):
        jd.equicorrelation(1.)
    panel=jd.evaluate_panel(.6,0)
    coverage=[m["marginal_coverage"] for m in panel["methods"].values()]
    assert all(c==coverage[0] for c in coverage)


def test_m808_analytic_nll_kl_and_singular_rejection():
    x=np.array([[.1,.2,.3,.4],[1.,0.,-.5,.2]])
    cov=jd.equicorrelation(.6)
    np.testing.assert_allclose(jd.gaussian_nll(x,cov),-multivariate_normal.logpdf(x,cov=cov))
    assert jd.gaussian_kl(cov,cov)==pytest.approx(0,abs=1e-14)
    assert jd.gaussian_kl(cov,np.eye(4))>0
    with pytest.raises(ValueError,match="positive"):
        jd.gaussian_nll(x,np.ones((4,4)))


def test_m809_fair_energy_diagonal_and_variogram():
    y=np.zeros((1,4))
    members=np.array([[0.,0.,0.,0.],[2.,0.,0.,0.]])
    score=jd.energy_scores(y,members)
    assert score["fair"][0]==pytest.approx(0)
    assert score["naive"][0]==pytest.approx(.5)
    assert score["diagonal_bias"]==pytest.approx(.5)
    with pytest.raises(ValueError,match="at least two"):
        jd.energy_scores(y,members[:1])
    true=jd.equicorrelation(.6)
    assert jd.expected_variogram_regret(true,true)==0
    assert jd.expected_variogram_regret(true,np.eye(4))>0


def test_m810_opposite_portfolio_dependence_tail_risk():
    y=np.random.default_rng(12).normal(size=(256,4))
    true=jd.equicorrelation(.6)
    wrong=np.eye(4)
    long=jd.portfolio_tail(y,true,wrong,np.array(jd.PORTFOLIOS["equal_weight"]))
    contrast=jd.portfolio_tail(y,true,wrong,np.array(jd.PORTFOLIOS["zero_net_contrast"]))
    assert long["forecast_var"]<long["true_var"] and long["known_breach_probability"]>jd.TAIL
    assert contrast["forecast_var"]>contrast["true_var"] and contrast["known_breach_probability"]<jd.TAIL
    assert long["es_error"]<0<contrast["es_error"]


def test_m811_complete_mc_and_ensemble_bias(receipt):
    assert len(receipt["cells"])==2
    for cell in receipt["cells"]:
        true=cell["forecasts"][str(cell["true_rho"])]
        assert true["known_kl_regret"]["mean"]==pytest.approx(0,abs=1e-14)
        for forecast in cell["forecasts"].values():
            assert forecast["marginal_coverage"]==true["marginal_coverage"]
            assert forecast["mean_joint_nll"]["defined_panels"]==32
            assert forecast["energy"]["16"]["diagonal_bias"]["mean"]>forecast["energy"]["64"]["diagonal_bias"]["mean"]
            for energy in forecast["energy"].values():
                assert energy["naive"]["mean"]-energy["fair"]["mean"]==pytest.approx(energy["diagonal_bias"]["mean"])


def test_m812_deterministic_receipt_and_tamper(receipt):
    assert jd.verify_joint_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["true_rho"]=.9
    assert not jd.verify_joint_receipt(changed)
    assert jd.evaluate_panel(.6,31)==jd.evaluate_panel(.6,31)
