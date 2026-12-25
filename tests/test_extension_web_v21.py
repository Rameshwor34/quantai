"""Analytic two-asset source parity and verified synthetic UI."""
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.covariance_stability import certified_minimum_variance

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


@pytest.mark.parametrize(("bounds", "weight", "variance"), [
    ((0., 1.), .8, .8),
    ((.3, .7), .7, .85),
])
def test_two_asset_python_reference(bounds, weight, variance):
    c = pd.DataFrame([[1., 0.], [0., 4.]])
    w, cert = certified_minimum_variance(c, bounds=bounds)
    assert w.iloc[0] == pytest.approx(weight, abs=1e-9)
    assert cert["variance"] == pytest.approx(variance, abs=1e-9)


def test_covariance_witness_ui_and_scope():
    model = (ROOT / "lib/twoAssetCovarianceWitness.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/TwoAssetCovarianceWorkbench.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/risk/page.tsx").read_text(encoding="utf-8")
    assert "<TwoAssetCovarianceWorkbench" in page
    assert "fetchVerifiedReturnPanel" in component and "controller.abort()" in component
    assert "slice(0,120)" in model and "slice(120)" in model
    assert "supporting_plane_lower_bound" in model
    assert "Materially non-PSD" in model
    assert "spectral_groups" in model and "scalar_matrix_residual" in model
    assert "not the full M800 SLSQP/Ledoit-Wolf study" in component
    assert "no result or download before verification" in component
    assert "no raw returns" in component
