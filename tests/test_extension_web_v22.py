"""Population-known Gaussian source parity and browser witness boundaries."""
from pathlib import Path

import numpy as np
import pytest

from quantai.validate.joint_forecast_dependence import equicorrelation, portfolio_tail

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


@pytest.mark.parametrize(("weights", "true_var", "forecast_var"), [
    ([.25, .25, .25, .25], .7, .25),
    ([.5, -.5, 0., 0.], .2, .5),
])
def test_source_analytic_portfolio_variance(weights, true_var, forecast_var):
    # The source function requires an observation matrix; only analytic fields are checked.
    w = np.array(weights)
    actual = portfolio_tail(np.zeros((1, 4)), equicorrelation(.6), equicorrelation(0.), w)
    z = 1.6448536269514722
    assert (actual["true_var"] / z) ** 2 == pytest.approx(true_var, abs=1e-12, rel=0)
    assert (actual["forecast_var"] / z) ** 2 == pytest.approx(forecast_var, abs=1e-12, rel=0)


def test_joint_witness_source_and_analytic_scope():
    model = (ROOT / "lib/jointDependenceWitness.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/JointDependenceWitness.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    assert "<JointDependenceWitness/>" in page
    assert "99157942d3a76a435b659b1dd82efc937dfa0730" in model
    assert "normalSurvival" in model and "normalQuantile95" in model
    assert "known_kl_regret" in model and "known_variogram_regret" in model
    assert "observed_breach_rate" not in model
    assert "not the separate M840 finite-ensemble simulation" in component
    assert "Analytic probability under stipulated true covariance" in component
    assert "No weight optimization" in component
