"""Regression tests for production-like public-demo API boundaries."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import store as store_module
from quantai_api.main import MAX_REQUEST_BYTES, app
from quantai_api.store import StoreDataError, WebStore

RUN = "eq-ridge-pwf-c05-s42"
CFG = {"universe": "equities", "model": "ridge", "splitter": "pwf", "cost_bps": 5, "seed": 42}


def _write(path, value):
    path.write_text(json.dumps(value, allow_nan=False), encoding="utf-8")


@pytest.fixture
def bundle(tmp_path):
    (tmp_path / "runs").mkdir()
    (tmp_path / "returns").mkdir()
    _write(tmp_path / "index.json", {
        "runs": [{"run_id": RUN, "config": CFG}],
        "protocol": {"trials_logged": 432}, "n_runs": 1,
    })
    _write(tmp_path / "runs" / f"{RUN}.json", {"run_id": RUN, "config": CFG, "metrics": {}})
    return tmp_path


@pytest.fixture
def client(bundle):
    app.state.store = WebStore(bundle)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        del app.state.store


# M25: strict request contracts, including an actionable error location.
@pytest.mark.parametrize("path,data", [
    ("/runs", CFG | {"seed": "42"}),
    ("/runs", CFG | {"cost_bps": False}),
    ("/runs", CFG | {"spiltter": "kfold"}),
    ("/portfolio/optimise", {"returns_set": "multi_asset", "alpha": "0.95"}),
    ("/portfolio/optimise", {"returns_set": "multi_asset", "bounds": [False, 1]}),
    ("/mine/simulate", {"n_paths": "100"}),
    ("/mine/simulate", {"tariff": True}),
    ("/mine/simulate", {"unknown": 42}),
])
def test_requests_reject_coercion_and_unknown_fields(client, path, data):
    response = client.post(path, json=data)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"]


# M26: reject unsafe/corrupt artifacts and prevent cache poisoning.
@pytest.mark.parametrize("payload", [
    '{"leaderboard": [], "leaderboard": []}',
    '{"value": NaN}',
    '{"value": Infinity}',
    '{"value": 1e999}',
    "[1, 2, 3]",
    "{not-json",
])
def test_strict_artifact_decoding(client, bundle, payload):
    (bundle / "btcx_metrics.json").write_text(payload, encoding="utf-8")
    response = client.get("/api/btcx/metrics")
    assert response.status_code == 503
    assert response.json() == {"detail": "public demo data is unavailable or invalid"}


def test_containment_and_run_id_newline(client, bundle):
    _write(bundle.parent / "outside.json", {"private": True})
    with pytest.raises(StoreDataError, match="leaves public"):
        WebStore(bundle)._cached("../outside.json")
    # Encoded controls now fail at the wire boundary, before any store lookup.
    assert client.get(f"/runs/{RUN}%0A").status_code == 400


def test_cache_snapshot_cannot_be_mutated(client, bundle):
    store = WebStore(bundle)
    store.index()["runs"].clear()
    store.get_run(RUN)["metrics"]["injected"] = 5
    assert store.index()["runs"]
    assert client.get(f"/runs/{RUN}").json()["metrics"] == {}


def test_oversized_artifact_is_rejected_before_parse(client, bundle, monkeypatch):
    monkeypatch.setattr(store_module, "MAX_JSON_BYTES", 128)
    (bundle / "btcx_metrics.json").write_bytes(b" " * 129)
    assert client.get("/btcx/metrics").status_code == 503


# M27: catalogue/artifact identity consistency and unique configurations.
@pytest.mark.parametrize("mutation", ["duplicate_id", "duplicate_config", "count", "invalid_identifier"])
def test_catalogue_fails_closed(client, bundle, mutation):
    index = json.loads((bundle / "index.json").read_text())
    if mutation in {"duplicate_id", "duplicate_config"}:
        row = copy.deepcopy(index["runs"][0])
        if mutation == "duplicate_config":
            row["run_id"] = "other-run"
        else:
            row["config"]["seed"] = 43
        index["runs"].append(row)
        index["n_runs"] = 2
    elif mutation == "count":
        index["n_runs"] = 2
    else:
        index["runs"][0]["run_id"] += "\n"
    _write(bundle / "index.json", index)
    assert client.post("/runs", json=CFG).status_code == 503
    assert client.get("/health").status_code == 503


@pytest.mark.parametrize("mutation", ["missing", "wrong_id", "wrong_seed"])
def test_run_catalogue_never_returns_dangling_or_mismatched_id(client, bundle, mutation):
    path = bundle / "runs" / f"{RUN}.json"
    if mutation == "missing":
        path.unlink()
    else:
        payload = json.loads(path.read_text())
        if mutation == "wrong_id":
            payload["run_id"] = "unrelated-run"
        else:
            payload["config"]["seed"] = 43
        _write(path, payload)
    assert client.get(f"/runs/{RUN}").status_code == 503
    assert client.post("/api/runs", json=CFG).status_code == 503


def test_unindexed_run_remains_inaccessible(client, bundle):
    _write(bundle / "runs" / "orphan-run.json", {"run_id": "orphan-run", "config": CFG})
    assert client.get("/api/runs/orphan-run").status_code == 404


# M28: return data must pass provenance, dimensional and chronological validation.
@pytest.mark.parametrize("mutation", [
    "wrong_id", "wrong_ppy", "duplicate_date", "descending_date", "bad_date",
    "duplicate_asset", "missing_column", "extra_column", "missing_value",
    "wrong_length", "non_numeric", "false_value", "count",
])
def test_returns_artifact_requires_finite_aligned_daily_panel(client, bundle, mutation):
    data = {
        "id": "equity_sectors", "assets": ["A", "B"], "dates": ["2025-01-02", "2025-01-03"],
        "returns": {"A": [0.01, -0.01], "B": [0.02, -0.02]},
        "periods_per_year": 252, "n_obs": 2,
    }
    if mutation == "wrong_id":
        data["id"] = "crypto_majors"
    elif mutation == "wrong_ppy":
        data["periods_per_year"] = 365
    elif mutation == "duplicate_date":
        data["dates"][1] = data["dates"][0]
    elif mutation == "descending_date":
        data["dates"].reverse()
    elif mutation == "bad_date":
        data["dates"][0] = "2025-02-31"
    elif mutation == "duplicate_asset":
        data["assets"][1] = "A"
    elif mutation == "missing_column":
        del data["returns"]["B"]
    elif mutation == "extra_column":
        data["returns"]["C"] = [0, 0]
    elif mutation == "wrong_length":
        data["returns"]["B"].pop()
    elif mutation == "missing_value":
        data["returns"]["B"][0] = None
    elif mutation == "non_numeric":
        data["returns"]["B"][0] = "0.02"
    elif mutation == "false_value":
        data["returns"]["B"][0] = False
    else:
        data["n_obs"] = 1
    _write(bundle / "returns" / "equity_sectors.json", data)
    response = client.post("/portfolio/optimise", json={"returns_set": "equity_sectors"})
    assert response.status_code == 503
    assert response.json()["detail"] == "public demo data is unavailable or invalid"


# M29: readiness must distinguish corrupted catalogue from a missing optional artifact.
@pytest.mark.parametrize("bad_index", [None, "{not-json", '{"runs":[],"protocol":{}}'])
def test_health_reports_degraded(client, bundle, bad_index):
    path = bundle / "index.json"
    if bad_index is None:
        path.unlink()
    else:
        path.write_text(bad_index, encoding="utf-8")
    for health in ("/health", "/api/health"):
        response = client.get(health)
        assert response.status_code == 503
        assert response.json()["status"] == "degraded"
        assert response.json()["data"] == "unavailable"
    assert client.get("/btcx/metrics").status_code == 404


def test_user_validation_nan_returns_finite_json_error(client):
    response = client.post("/mine/simulate", content='{"tariff":NaN}', headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == "tariff"


# M30: HTTP request limit, including streamed bodies.
def test_body_limit_checks_declared_and_actual_size(client):
    response = client.post("/runs", content=b" " * (MAX_REQUEST_BYTES + 1))
    assert response.status_code == 413
    response = client.post("/api/runs", content=iter([b" " * MAX_REQUEST_BYTES, b"X"]))
    assert response.status_code == 413
    response = client.post("/runs", content=b" " * (MAX_REQUEST_BYTES + 1), headers={"Content-Length": "1"})
    assert response.status_code == 413
    assert client.post("/runs", json=CFG).json() == {"run_id": RUN}


def test_checked_in_bundle_is_still_readable():
    root = Path(__file__).resolve().parents[1] / "apps" / "web" / "public" / "data"
    store = WebStore(root)
    index = store.index()
    assert len(index["runs"]) == 288
    # Check every catalogued run file, not just the default demo.
    for row in index["runs"]:
        assert store._run(row)["run_id"] == row["run_id"]
    for name in ("equity_sectors", "crypto_majors", "multi_asset"):
        assert store.returns_set(name).shape[0] >= 2
