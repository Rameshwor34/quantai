"""FastAPI service tests with a temporary precomputed web-data directory."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from quantai_api.main import app
from quantai_api.store import WebStore

RUN_ID = "eq-ridge-pwf-c05-s42"


@pytest.fixture
def web_dir(tmp_path):
    web = tmp_path / "web"
    (web / "runs").mkdir(parents=True)
    (web / "returns").mkdir()
    (web / "index.json").write_text(
        json.dumps(
            {
                "runs": [
                    {
                        "run_id": RUN_ID,
                        "config": {"universe": "equities", "model": "ridge", "splitter": "pwf", "cost_bps": 5, "seed": 42},
                        "net_sharpe": 1.2,
                    }
                ],
                "protocol": {"trials_logged": 432},
                "markets": {"equities": {"eval_days": 1161}},
            }
        ),
        encoding="utf-8",
    )
    (web / "runs" / f"{RUN_ID}.json").write_text(
        json.dumps({"run_id": RUN_ID, "metrics": {"net_sharpe": 1.2}, "config": {"universe": "equities"}}),
        encoding="utf-8",
    )
    # A small synthetic returns set for POST /portfolio/optimise.
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2022-01-03", periods=160)
    frame = pd.DataFrame(
        {
            "A": rng.normal(0.0004, 0.008, 160),
            "B": rng.normal(0.0003, 0.010, 160),
            "C": rng.normal(0.0002, 0.012, 160),
        },
        index=dates,
    )
    (web / "returns" / "equity_sectors.json").write_text(
        json.dumps(
            {
                "id": "equity_sectors",
                "assets": ["A", "B", "C"],
                "dates": [d.date().isoformat() for d in dates],
                "returns": {c: [round(float(v), 6) for v in frame[c]] for c in frame.columns},
                "periods_per_year": 252,
            }
        ),
        encoding="utf-8",
    )
    return web


@pytest.fixture
def client(web_dir):
    app.state.store = WebStore(web_dir)
    with TestClient(app) as c:
        yield c
    if hasattr(app.state, "store"):
        delattr(app.state, "store")


def test_health_and_api_prefix(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["runs"] == 1
    assert body["trials"] == 432
    assert "Not financial advice" in body["disclaimer"]
    r2 = client.get("/api/health")
    assert r2.status_code == 200 and r2.json()["status"] == "ok"


def test_create_run_returns_precomputed_run_id(client):
    r = client.post("/runs", json={"universe": "equities", "model": "ridge", "splitter": "pwf", "cost_bps": 5, "seed": 42})
    assert r.status_code == 200
    assert r.json() == {"run_id": RUN_ID}
    # long-form splitter name is normalised
    r2 = client.post(
        "/runs",
        json={"universe": "equities", "model": "ridge", "splitter": "purged_walk_forward", "cost_bps": 5, "seed": 42},
    )
    assert r2.status_code == 200 and r2.json()["run_id"] == RUN_ID
    # /api prefix also mounted
    r3 = client.post("/api/runs", json={"universe": "equities", "model": "ridge", "splitter": "pwf", "cost_bps": 5, "seed": 42})
    assert r3.status_code == 200


def test_create_run_rejects_invalid_and_unknown(client):
    bad = client.post("/runs", json={"universe": "equities", "model": "ridge", "splitter": "pwf", "cost_bps": 3, "seed": 42})
    assert bad.status_code == 422
    bad2 = client.post("/runs", json={"universe": "bonds", "model": "ridge", "cost_bps": 5, "seed": 42})
    assert bad2.status_code == 422
    missing = client.post("/runs", json={"universe": "crypto", "model": "lstm", "splitter": "kfold", "cost_bps": 20, "seed": 44})
    assert missing.status_code == 404
    assert "precomputed" in missing.json()["detail"]


def test_get_run(client):
    r = client.get(f"/runs/{RUN_ID}")
    assert r.status_code == 200
    assert r.json()["run_id"] == RUN_ID
    assert r.json()["metrics"]["net_sharpe"] == 1.2
    assert client.get("/runs/does-not-exist").status_code == 404
    # Encoded separator is rejected by the strict pre-route boundary.
    assert client.get("/runs/..%2Findex").status_code == 400


def test_mine_simulate_matches_guide(client):
    r = client.post(
        "/mine/simulate",
        json={"price": 47400.0, "difficulty": 134.68e12, "tariff": 0.06, "rig": "s21_pro", "n_paths": 200, "seed": 42},
    )
    assert r.status_code == 200
    body = r.json()
    assert {"margin", "breakeven", "loss_probability", "quantiles", "halving"} <= set(body)
    assert body["breakeven"] == pytest.approx(0.0615, abs=5e-4)
    from quantai.mine.simulator import miner_margin

    expected_margin = miner_margin(47400.0, 134.68e12, 0.06, "s21_pro")["margin_usd_day"]
    assert body["margin"]["margin_usd_day"] == pytest.approx(expected_margin, abs=1e-6)
    assert 0.0 <= body["loss_probability"] <= 1.0
    bad = client.post("/mine/simulate", json={"price": -5, "difficulty": 1e12, "tariff": 0.06, "rig": "s21_pro"})
    assert bad.status_code == 422


def test_portfolio_optimise_hrp_and_unknown_set(client):
    r = client.post("/portfolio/optimise", json={"returns_set": "equity_sectors", "method": "hrp", "alpha": 0.95, "bounds": [0, 1]})
    assert r.status_code == 200
    body = r.json()
    assert set(body["weights"]) == {"A", "B", "C"}
    assert sum(body["weights"].values()) == pytest.approx(1.0, abs=1e-3)
    assert body["VaR"] >= 0 and body["CVaR"] >= 0
    assert body["config"]["method"] == "hrp"
    missing = client.post("/portfolio/optimise", json={"returns_set": "multi_asset", "method": "hrp"})
    assert missing.status_code == 404
    bad_bounds = client.post(
        "/portfolio/optimise", json={"returns_set": "equity_sectors", "method": "hrp", "bounds": [0.8, 0.2]}
    )
    assert bad_bounds.status_code == 422


def test_optional_artifacts_404_until_built(client, web_dir):
    assert client.get("/btcx/metrics").status_code == 404
    assert client.get("/hypotheses").status_code == 404
    assert client.get("/readings").status_code == 404
    (web_dir / "btcx_metrics.json").write_text(json.dumps({"leaderboard": [], "h3": {}}), encoding="utf-8")
    (web_dir / "hypotheses.json").write_text(json.dumps({"H1": {}}), encoding="utf-8")
    (web_dir / "readings.json").write_text(json.dumps({"readings_ab": {}}), encoding="utf-8")
    assert client.get("/btcx/metrics").status_code == 200
    assert client.get("/hypotheses").status_code == 200
    assert client.get("/readings").status_code == 200
    assert client.get("/api/btcx/metrics").status_code == 200
