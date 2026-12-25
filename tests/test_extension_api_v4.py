"""Integrated synthetic research route tests, checked against core modules."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from quantai.backtest.execution import ExecutionPolicy, execution_sensitivity
from quantai.mine.economic import (
    EconomicScenario,
    TariffChange,
    daily_ledger,
    paired_scenarios,
    summarize_ledger,
    synthetic_reward_witness,
)
from quantai.portfolio.tail_benchmarks import (
    exact_coverage_test,
    exact_hit_clustering,
    paired_joint_score_comparison,
    tail_model_forecasts,
)
from quantai_api.main import app
from quantai_api.store import SYNTHETIC_PANEL_SHA256, WebStore

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"
PANELS = sorted(SYNTHETIC_PANEL_SHA256)
START = "2028-02-28"
WITNESS = {"start": START, "days": 4, "paths": 32, "seed": 17}
BASE = {"tariff": [{"effective": START, "usd_kwh": 0.1}], "capex_usd": 50, "opening_cash_usd": 60}
VARIANT = BASE | {"tariff": BASE["tariff"] + [{"effective": "2028-02-29", "usd_kwh": 0.2}]}
PAIR = {"witness": WITNESS, "baseline": BASE, "variant": VARIANT}


@pytest.fixture
def client():
    app.state.store = WebStore(PUBLIC)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        del app.state.store


@pytest.mark.parametrize("panel", PANELS)
def test_tail_compare_parity(client, panel):
    req = {"returns_set": panel, "window": 80, "alpha": .95, "n_boot": 100, "decay": .9}
    response = client.post("/api/portfolio/tail-compare", json=req)
    assert response.status_code == 200
    data = response.json()
    frame, sha = WebStore(PUBLIC).synthetic_panel(panel)
    r = frame.mean(axis=1)
    a = tail_model_forecasts(r, window=80, alpha=.95)
    b = tail_model_forecasts(r, window=80, alpha=.95, method="ewma_normal", decay=.9)
    assert data["basis"]["canonical_json_sha256"] == sha
    assert data["support"]["historical"]["ties"] == int((a.loss == a["var"]).sum())
    assert data["comparison_available"] is True
    assert data["comparison"] == paired_joint_score_comparison(a, b, alpha=.95, n_boot=100)
    assert response.content == client.post("/portfolio/tail-compare", json=req).content


@pytest.mark.parametrize("panel", PANELS)
def test_coverage_and_stress_parity(client, panel):
    frame, _ = WebStore(PUBLIC).synthetic_panel(panel)
    shocks = {asset: -.1 if i == 0 else -.2 for i, asset in enumerate(frame.columns)}
    request = {"returns_set": panel, "window": 80, "notional": 1000, "shocks": {"down": shocks}}
    response = client.post("/portfolio/coverage-stress", json=request)
    assert response.status_code == 200
    data = response.json()
    f = tail_model_forecasts(frame.mean(axis=1), window=80, alpha=.95)
    expected = exact_coverage_test(f, alpha=.95)
    expected["iid_interval"] = list(expected["iid_interval"])
    assert data["coverage"] == expected
    assert data["clustering"] == exact_hit_clustering(f, alpha=.95)
    stress = data["stress"][0]
    assert stress["pnl"] == pytest.approx(1000 * sum(shocks.values()) / len(shocks))
    assert stress["pnl"] == pytest.approx(sum(stress["components_usd"].values()))
    assert stress["signed_loss"] == -stress["pnl"]


@pytest.mark.parametrize("panel", PANELS)
def test_execution_capacity_parity(client, panel):
    req = {"returns_set": panel, "offset": 2, "observations": 12,
           "participation_limits": [0.2, 0], "hypothetical_adv_usd": 1000}
    response = client.post("/execution/capacity", json=req)
    assert response.status_code == 200
    data = response.json()
    full, digest = WebStore(PUBLIC).synthetic_panel(panel)
    r = full.iloc[2:14]
    make = lambda v: pd.DataFrame(v, index=r.index, columns=r.columns)  # noqa: E731
    policy = ExecutionPolicy(initial_cash=100_000)
    expected = execution_sensitivity(make(1/len(r.columns)), r, make(1000), make(.02), make(True),
                                     policy, participation_limits=[.2, 0])
    assert data["scenarios"] == expected
    assert data["canonical_json_sha256"] == digest
    assert data["scenarios"][0]["filled_notional"] == 0
    assert data["scenarios"][0]["terminal_nav"] == 100_000
    assert data["scenarios"][1]["reconciles"]


def test_economic_witness_direct_parity(client):
    response = client.post("/mine/economics", json={"witness": WITNESS, "scenario": BASE})
    assert response.status_code == 200
    data = response.json()
    reward = synthetic_reward_witness(days=4, paths=32, seed=17)
    start = date.fromisoformat(START)
    scenario = EconomicScenario(tariff=(TariffChange(start, .1),), capex_usd=50, opening_cash_usd=60)
    ledger = daily_ledger(start, reward, scenario)
    assert data["summary"] == summarize_ledger(ledger)
    assert data["basis"]["reward_matrix_sha256_f64le_c_order"] == hashlib.sha256(
        reward.astype("<f8").tobytes(order="C")
    ).hexdigest()
    assert data["energy_kwh_total"] == pytest.approx(4 * 84.24)
    assert data["electricity_cost_usd_total"] == pytest.approx(4 * 8.424)


def test_economic_pair_and_export_direct_parity(client):
    response = client.post("/api/mine/economics/compare", json=PAIR)
    assert response.status_code == 200
    data = response.json()
    reward = synthetic_reward_witness(days=4, paths=32, seed=17)
    start = date.fromisoformat(START)
    baseline = EconomicScenario(tariff=(TariffChange(start, .1),), capex_usd=50, opening_cash_usd=60)
    variant = EconomicScenario(tariff=(TariffChange(start, .1), TariffChange(date(2028, 2, 29), .2)),
                               capex_usd=50, opening_cash_usd=60)
    expected = paired_scenarios(start, reward, baseline, variant)
    assert {k: data[k] for k in expected} == expected
    assert data["paired_npv_delta_usd"]["mean"] == pytest.approx(-3 * 8.424)
    assert response.content == client.post("/mine/economics/compare", json=PAIR).content
    csv_reply = client.post("/api/mine/economics/export", json=PAIR)
    assert csv_reply.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_reply.text)))
    assert len(rows) == 1
    assert rows[0]["configuration_sha256"] == data["basis"]["configuration_sha256"]
    assert rows[0]["reward_matrix_sha256_f64le_c_order"] == data["basis"]["reward_matrix_sha256_f64le_c_order"]
    assert float(rows[0]["paired_npv_delta_mean_usd"]) == data["paired_npv_delta_usd"]["mean"]
    assert csv_reply.headers["content-disposition"] == 'attachment; filename="quantai-economic-comparison.csv"'
    assert csv_reply.content == client.post("/mine/economics/export", json=PAIR).content


@pytest.mark.parametrize("path,req", [
    ("/portfolio/tail-compare", {"returns_set": "multi_asset", "decay": 1}),
    ("/portfolio/tail-compare", {"returns_set": "multi_asset", "n_boot": 1001}),
    ("/portfolio/coverage-stress", {"returns_set": "multi_asset", "shocks": {"case": {"wrong": -.1}}}),
    ("/portfolio/coverage-stress", {"returns_set": "multi_asset", "shocks": {"case": {"wrong": -1.1}}}),
    ("/execution/capacity", {"returns_set": "multi_asset", "observations": 91}),
    ("/execution/capacity", {"returns_set": "multi_asset", "offset": 1000, "observations": 90}),
    ("/execution/capacity", {"returns_set": "multi_asset", "participation_limits": [.1, .1]}),
    ("/execution/capacity", {"returns_set": "multi_asset", "hypothetical_adv_usd": True}),
    ("/mine/economics", {"witness": WITNESS | {"days": 366}, "scenario": BASE}),
    ("/mine/economics", {"witness": WITNESS | {"paths": 513}, "scenario": BASE}),
    ("/mine/economics", {"witness": WITNESS | {"start": "2028-02-30"}, "scenario": BASE}),
    ("/mine/economics", {"witness": WITNESS, "scenario": BASE | {"uptime": True}}),
    ("/mine/economics", {"witness": WITNESS, "scenario": BASE | {"tariff": []}}),
    ("/mine/economics", {"witness": WITNESS, "scenario": BASE | {"tariff": BASE["tariff"] * 2}}),
    ("/mine/economics", {"witness": WITNESS | {"rewards": [[1]]}, "scenario": BASE}),
    ("/mine/economics/compare", PAIR | {"variant": VARIANT | {"seed": 10}}),
    ("/mine/economics/export", PAIR | {"variant": VARIANT | {"capex_usd": -1}}),
])
def test_limits_and_hidden_failure(client, path, req):
    response = client.post(path, json=req)
    assert response.status_code == 422, (path, response.text)
    assert "C:\\Users" not in response.text


@pytest.mark.parametrize("path,req", [
    ("/portfolio/tail-compare", {"returns_set": "multi_asset", "n_boot": 100}),
    ("/portfolio/coverage-stress", {"returns_set": "multi_asset", "shocks": {"case": {"wrong": -.1}}}),
    ("/execution/capacity", {"returns_set": "multi_asset"}),
])
def test_unapproved_panel_cannot_be_exposed(tmp_path, path, req):
    (tmp_path / "returns").mkdir()
    raw = json.loads((PUBLIC / "returns/multi_asset.json").read_text(encoding="utf8"))
    raw["returns"][raw["assets"][0]][0] = .5
    (tmp_path / "returns/multi_asset.json").write_text(json.dumps(raw), encoding="utf8")
    app.state.store = WebStore(tmp_path)
    try:
        with TestClient(app) as c:
            result = c.post(path, json=req)
            assert result.status_code == 503
            assert result.json() == {"detail": "public demo data is unavailable or invalid"}
    finally:
        del app.state.store
