"""Public API research diagnostics: synthetic admission, bounded requests and oracle parity."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from quantai.mine.diagnostics import operating_cost_scenario, sensitivity_sweep
from quantai.portfolio.forecast import (
    bootstrap_forecast_diagnostics,
    coverage_diagnostics,
    drawdown_episodes,
    forecast_diagnostics,
    rolling_loss_forecasts,
)
from quantai_api.main import app
from quantai_api.schemas import MineRequest
from quantai_api.store import SYNTHETIC_PANEL_SHA256, WebStore

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"
PANELS = sorted(SYNTHETIC_PANEL_SHA256)


@pytest.fixture
def client():
    app.state.store = WebStore(PUBLIC)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        del app.state.store


@pytest.mark.parametrize("panel", PANELS)
def test_forecast_diagnostics_against_oracle(client, panel):
    req = {"returns_set": panel, "window": 80, "alpha": 0.9}
    response = client.post("/api/portfolio/forecast", json=req)
    assert response.status_code == 200
    data = response.json()
    df, digest = WebStore(PUBLIC).synthetic_panel(panel)
    expected = rolling_loss_forecasts(df.mean(axis=1), window=80, alpha=0.9)
    assert data["basis"]["canonical_json_sha256"] == digest
    assert data["basis"]["synthetic"] is True
    assert data["basis"]["evaluation_start"] == expected.index[0].date().isoformat()
    assert data["basis"]["evaluation_end"] == expected.index[-1].date().isoformat()
    assert data["basis"]["n_obs"] == len(df)
    assert data["coverage"] == coverage_diagnostics(expected, alpha=0.9)
    assert data["scores"] == forecast_diagnostics(expected, alpha=0.9)
    assert set(data) == {"basis", "coverage", "scores", "note"}
    assert response.content == client.post("/portfolio/forecast", json=req).content


@pytest.mark.parametrize("panel", PANELS)
def test_bootstrap_diagnostics_against_oracle(client, panel):
    req = {"returns_set": panel, "window": 100, "alpha": 0.95, "n_boot": 100, "block_len": 5, "seed": 7}
    response = client.post("/portfolio/forecast/bootstrap", json=req)
    assert response.status_code == 200
    data = response.json()
    df, _ = WebStore(PUBLIC).synthetic_panel(panel)
    forecast = rolling_loss_forecasts(df.mean(axis=1), window=100, alpha=0.95)
    result = bootstrap_forecast_diagnostics(forecast, alpha=0.95, n_boot=100, block_len=5, seed=7)
    assert data["bootstrap"] == result
    assert data["bootstrap"]["conditional_on_forecasts"] is True
    assert response.content == client.post("/portfolio/forecast/bootstrap", json=req).content


@pytest.mark.parametrize("panel", PANELS)
def test_drawdown_episode_aggregate_parity(client, panel):
    response = client.post("/portfolio/drawdowns", json={"returns_set": panel})
    assert response.status_code == 200
    data = response.json()
    df, _ = WebStore(PUBLIC).synthetic_panel(panel)
    expected = drawdown_episodes(df.mean(axis=1))
    assert data["episode_count"] == len(expected)
    assert data["recovered_count"] == int(expected["recovered"].sum())
    records = expected.to_dict("records")
    for actual, target in zip(data["episodes"], records, strict=True):
        for date_field in ("peak", "start", "trough", "recovery"):
            assert actual[date_field] == (None if pd.isna(target[date_field]) else target[date_field].date().isoformat())
        assert actual["depth"] == target["depth"]
        assert actual["duration_observations"] == target["duration_observations"]
        assert actual["recovered"] == target["recovered"]


@pytest.mark.parametrize("path,req", [
    ("/portfolio/forecast", {"returns_set": "multi_asset", "window": 367}),
    ("/portfolio/forecast", {"returns_set": "multi_asset", "alpha": 1}),
    ("/portfolio/forecast", {"returns_set": "multi_asset", "window": "120"}),
    ("/portfolio/forecast", {"returns_set": "multi_asset", "alpha": True}),
    ("/portfolio/forecast", {"returns_set": "../private"}),
    ("/portfolio/forecast", {"returns_set": "multi_asset", "raw": [1, 2]}),
    ("/portfolio/forecast/bootstrap", {"returns_set": "multi_asset", "n_boot": 1001}),
    ("/portfolio/forecast/bootstrap", {"returns_set": "multi_asset", "block_len": 121}),
    ("/portfolio/forecast/bootstrap", {"returns_set": "multi_asset", "seed": False}),
    ("/portfolio/drawdowns", {"returns_set": "multi_asset", "weights": [1]}),
    ("/mine/operating-cost", {"uptime": 1.1}),
    ("/mine/operating-cost", {"auxiliary_power_fraction": False}),
    ("/mine/operating-cost", {"fixed_cost_usd_day": -1}),
    ("/mine/sensitivity", {"variants": {"a": {"seed": 1}}}),
    ("/mine/sensitivity", {"variants": {"a": {"n_paths": 100}}}),
    ("/mine/sensitivity", {"variants": {"a": {"tariff": None}}}),
    ("/mine/sensitivity", {"variants": {"a": {}}}),
    ("/mine/sensitivity", {"variants": {"=a": {"tariff": 0.1}}}),
    ("/mine/sensitivity", {"variants": {str(i): {"tariff": 0.1} for i in range(7)}}),
    ("/mine/sensitivity", {
        "baseline": {"n_paths": 5000, "horizon_months": 60},
        "variants": {name: {"tariff": 0.1} for name in "abcd"},
    }),
])
def test_diagnostic_input_rejections(client, path, req):
    assert client.post(path, json=req).status_code == 422


@pytest.mark.parametrize("route", [
    "/portfolio/forecast", "/portfolio/forecast/bootstrap", "/portfolio/drawdowns", "/portfolio/forecast/export",
])
def test_modified_panel_rejected_even_if_claiming_synthetic(tmp_path, route):
    (tmp_path / "returns").mkdir()
    source = PUBLIC / "returns/multi_asset.json"
    data = json.loads(source.read_text(encoding="utf8"))
    asset = data["assets"][0]
    data["returns"][asset][0] = 0.42
    (tmp_path / "returns/multi_asset.json").write_text(json.dumps(data), encoding="utf8")
    app.state.store = WebStore(tmp_path)
    try:
        with TestClient(app) as c:
            reply = c.post(route, json={"returns_set": "multi_asset"})
            assert reply.status_code == 503
            assert reply.json() == {"detail": "public demo data is unavailable or invalid"}
    finally:
        del app.state.store


def test_operating_cost_components(client):
    req = {"uptime": 0.8, "auxiliary_power_fraction": 0.25, "fixed_cost_usd_day": 1.2}
    response = client.post("/mine/operating-cost", json=req)
    assert response.status_code == 200
    data = response.json()
    oracle = operating_cost_scenario(**data["assumptions"])
    assert {k: data[k] for k in oracle} == oracle
    assert data["margin_usd_day"] == pytest.approx(
        data["revenue_usd_day"] - data["power_cost_usd_day"] - data["fixed_cost_usd_day"]
    )
    idle = client.post("/mine/operating-cost", json=req | {"uptime": 0}).json()
    assert idle["margin_usd_day"] == -1.2
    assert idle["breakeven_tariff_usd_kwh"] is None


def test_sensitivity_common_seed_against_oracle(client):
    baseline = {"n_paths": 100, "horizon_months": 6, "seed": 11}
    variants = {"high_tariff": {"tariff": 0.12}, "same_tariff": {"tariff": 0.06}}
    req = {"baseline": baseline, "variants": variants}
    response = client.post("/api/mine/sensitivity", json=req)
    assert response.status_code == 200
    data = response.json()
    expected = sensitivity_sweep(baseline=MineRequest(**baseline).model_dump(), variants=variants)
    assert {k: data[k] for k in expected} == expected
    assert all(v == 0 for v in data["variants"]["same_tariff"]["difference_vs_baseline"].values())
    assert data["path_months"] == 1800
    assert data["seed"] == 11
    assert response.content == client.post("/mine/sensitivity", json=req).content


@pytest.mark.parametrize("panel", PANELS)
def test_export_matches_json_aggregate(client, panel):
    req = {"returns_set": panel}
    response = client.post("/api/portfolio/forecast/export", json=req)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="quantai-forecast-summary.csv"'
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 1
    row = rows[0]
    summary = client.post("/portfolio/forecast", json=req).json()
    assert row["canonical_json_sha256"] == summary["basis"]["canonical_json_sha256"]
    assert row["strict_hits"] == str(summary["coverage"]["strict_hits"])
    assert float(row["mean_pinball"]) == summary["scores"]["mean_pinball"]
    assert "raw" not in row and "synthetic" in row["scope"]
    assert response.content == client.post("/portfolio/forecast/export", json=req).content
