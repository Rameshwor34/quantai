"""Cross-runtime and product wiring checks for M111-M116."""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from quantai.portfolio.forecast import (
    coverage_diagnostics,
    drawdown_episodes,
    forecast_diagnostics,
    historical_loss_tail,
    rolling_loss_forecasts,
)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "apps" / "web" / "src"


def test_typescript_python_forecast_parity():
    if not shutil.which("node") or not (ROOT / "apps/web/node_modules/typescript").exists():
        pytest.skip("Node/TypeScript dependency not installed")
    result = subprocess.run(
        ["node", str(ROOT / "apps/web/tests/extension-web-v3.cjs"), "--parity"],
        check=True, capture_output=True, text=True, timeout=30,
    )
    witness = json.loads(result.stdout)
    fixture = witness["fixture"]
    series = pd.Series(fixture["returns"], index=fixture["dates"])
    alpha = witness["alpha"]
    forecasts = rolling_loss_forecasts(series, window=witness["window"], alpha=alpha)
    for row, (_, expected) in zip(witness["forecasts"], forecasts.iterrows(), strict=True):
        assert row["train_end"] == expected.train_end
        for key in ("var", "es", "loss"):
            assert row[key] == pytest.approx(expected[key], abs=1e-12)
        assert row["exceedance"] == expected.exceedance
        assert row["tie"] == expected.tie
    assert [r["date"] for r in witness["forecasts"]] == list(forecasts.index)
    for key, value in coverage_diagnostics(forecasts, alpha=alpha).items():
        assert witness["coverage"][key] == (pytest.approx(value, abs=1e-12) if isinstance(value, float) else value)
    for key, value in forecast_diagnostics(forecasts, alpha=alpha).items():
        assert witness["scores"][key] == pytest.approx(value, abs=1e-12)
    for row, expected in zip(witness["episodes"], drawdown_episodes(series).to_dict("records"), strict=True):
        for key, value in expected.items():
            if pd.isna(value):
                assert row[key] is None
            else:
                assert row[key] == (pytest.approx(value, abs=1e-12) if isinstance(value, float) else value)
    var, es = historical_loss_tail([0.01, 0.02, 0.03], alpha)
    assert witness["tail"] == pytest.approx({"var": var, "es": es}, abs=1e-12)


def test_diagnostics_use_static_panel_not_optimised_weights():
    source = (SRC / "components/RiskForecastDiagnostics.tsx").read_text(encoding="utf-8")
    assert "equalWeightSeries(panel,selected)" in source
    assert 'dataUrl(`returns/' in source
    assert "no full-sample optimized portfolio weights" in source
    assert "No fitted allocation" in source
    assert 'AbortController' in source


def test_forecast_controls_and_accessible_results():
    source = (SRC / "components/RiskForecastDiagnostics.tsx").read_text(encoding="utf-8")
    assert 'label="Forecast confidence"' in source
    assert 'label="Training window (observations)"' in source
    assert 'label="Observed signed loss' in source
    assert "prior-only forecast observations" in source
    assert "first-order hit transitions" in source
    assert "complete drawdown episodes" in source
    assert "right-censored" in source


def test_descriptive_scope_and_download_wiring():
    source = (SRC / "components/RiskForecastDiagnostics.tsx").read_text(encoding="utf-8")
    assert "not independence tests" in source
    assert "not a significance test" in source
    assert "not investment advice" in (SRC / "lib/riskForecast.ts").read_text(encoding="utf-8")
    assert "URL.createObjectURL(new Blob" in source
    assert "URL.revokeObjectURL" in source
    assert '<RiskForecastDiagnostics selected={currentSet}/>' in (SRC / "app/risk/page.tsx").read_text(encoding="utf-8")
