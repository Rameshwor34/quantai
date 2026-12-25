"""Known structural and conditional attribution witnesses."""
from copy import deepcopy

import numpy as np
import pytest

from quantai.validate import feature_attribution_controls as fa


@pytest.fixture(scope="module")
def receipt():
    return fa.run_feature_attribution()


def test_m1007_structural_dgp_and_base_mse():
    panel=fa.generate_panel(.9,0)
    np.testing.assert_allclose(panel["z"],.9*panel["x"]+np.sqrt(1-.9**2)*panel["u"])
    np.testing.assert_allclose(panel["y"],panel["x"]+.5*panel["eps"])
    assert fa.base_mse(1,0,.9)==pytest.approx(.25)
    assert fa.base_mse(0,.9,.9)==pytest.approx(.44)
    assert fa.base_mse(0,.9,0)==pytest.approx(2.06)


def test_m1008_analytic_marginal_conditional_and_negative_importance():
    assert fa.analytic_importance(1,0,.9,"x","marginal")==2
    assert fa.analytic_importance(1,0,.9,"x","conditional")==pytest.approx(.38)
    assert fa.analytic_importance(0,.9,.9,"z","marginal")==pytest.approx(1.62)
    assert fa.analytic_importance(0,.9,.9,"z","conditional")==0
    assert fa.analytic_importance(1.2,.6,.9,"z","marginal")<0
    with pytest.raises(ValueError):
        fa.analytic_importance(1,0,1.,"x","conditional")


def test_m1009_model_reliance_distinct_from_structural_effect():
    p=fa.generate_panel(.9,0)
    result=fa.structural_intervention(p,.9,0,.9,"z",1.)
    assert result["outcome_change"]==0
    assert result["prediction_change"]==pytest.approx(.9)
    x_effect=fa.structural_intervention(p,.9,0,.9,"x",1.)
    assert x_effect["outcome_change"]==pytest.approx(1)
    assert x_effect["prediction_change"]==pytest.approx(.81)
    assert fa.analytic_reliance(0,.9,.9,"z","marginal")==pytest.approx(1.62)
    assert fa.analytic_reliance(0,.9,.9,"z","conditional")==pytest.approx(.3078)
    assert fa.analytic_importance(0,.9,.9,"z","conditional")==0


def test_m1010_preserved_covariance_and_association_shift(receipt):
    assert len(receipt["cells"])==2
    shifted=receipt["association_shift"]
    assert shifted["causal_only"]["paired_mse_increase_rho09_to_0"]["mean"]==pytest.approx(0,abs=1e-14)
    assert shifted["proxy_only"]["known_mse_increase"]==pytest.approx(1.62)
    assert shifted["proxy_only"]["paired_mse_increase_rho09_to_0"]["mean"]>1.5
    correlated=receipt["cells"][1]["models"]["proxy_only"]["perturbations"]
    assert abs(correlated["z_marginal"]["perturbed_feature_correlation"]["mean"])<.05
    assert correlated["z_conditional"]["perturbed_feature_correlation"]["mean"]==pytest.approx(.9,abs=.03)


def test_m1011_mc_analytic_targets_and_defined_panels(receipt):
    for cell in receipt["cells"]:
        for model in cell["models"].values():
            assert model["base_mse"]["replicates"]==48
            assert model["base_mse"]["mean"]==pytest.approx(model["known_base_mse"],abs=.05)
            for perturbed in model["perturbations"].values():
                assert perturbed["mse_increase"]["replicates"]==48
                assert perturbed["mse_increase"]["mean"]==pytest.approx(perturbed["known_mse_increase"],abs=.1)
                assert perturbed["squared_output_reliance"]["mean"]==pytest.approx(perturbed["known_squared_output_reliance"],abs=.07)


def test_m1012_deterministic_and_tamper(receipt):
    assert fa.verify_attribution_receipt(receipt)
    changed=deepcopy(receipt)
    changed["cells"][0]["rho"]=.5
    assert not fa.verify_attribution_receipt(changed)
    assert fa.evaluate_panel(.9,47)==fa.evaluate_panel(.9,47)
