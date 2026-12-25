"""Contract compatibility, correlation, process metrics and local reliability tests."""
from __future__ import annotations

import copy
import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, resilience
from quantai_api.contract import CONTRACT_VERSION, ContractError, canonical_json, contract_inventory
from quantai_api.metrics import ProcessMetrics

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"

# Baseline operation names and body-ref names from the preceding contract.
LEGACY = [
    ("get", "/health", "health", None),
    ("get", "/health/dependencies", "dependency_health", None),
    ("post", "/runs", "create_run", "RunRequest"),
    ("get", "/runs", "list_runs", None),
    ("get", "/capabilities", "capabilities", None),
    ("get", "/runs/compare", "compare_runs", None),
    ("get", "/evidence/provenance", "evidence_provenance", None),
    ("get", "/portfolio/returns-sets", "portfolio_returns_sets", None),
    ("get", "/runs/{run_id}", "get_run", None),
    ("post", "/portfolio/optimise", "portfolio_optimise", "PortfolioRequest"),
    ("post", "/mine/simulate", "mine_simulate", "MineRequest"),
    ("post", "/portfolio/forecast", "portfolio_forecast", "ForecastRequest"),
    ("post", "/portfolio/forecast/bootstrap", "portfolio_forecast_bootstrap", "ForecastBootstrapRequest"),
    ("post", "/portfolio/drawdowns", "drawdowns", "DrawdownRequest"),
    ("post", "/portfolio/forecast/export", "forecast_export", "ForecastRequest"),
    ("post", "/mine/operating-cost", "mine_operating_cost", "MineOperatingRequest"),
    ("post", "/mine/sensitivity", "mine_sensitivity", "MineSensitivityRequest"),
    ("post", "/portfolio/tail-compare", "portfolio_tail_compare", "TailComparisonRequest"),
    ("post", "/portfolio/coverage-stress", "portfolio_coverage_stress", "CoverageStressRequest"),
    ("post", "/execution/capacity", "capacity", "ExecutionCapacityRequest"),
    ("post", "/mine/economics", "mining_economics", "MineEconomicRequest"),
    ("post", "/mine/economics/compare", "mining_economics_compare", "MinePairedEconomicRequest"),
    ("post", "/mine/economics/export", "mining_economics_export", "MinePairedEconomicRequest"),
    ("get", "/btcx/metrics", "btcx_metrics", None),
    ("get", "/hypotheses", "hypotheses", None),
    ("get", "/readings", "readings", None),
]


@pytest.fixture
def client(monkeypatch):
    local = ProcessMetrics()
    monkeypatch.setattr(main, "METRICS", local)
    monkeypatch.setattr(resilience, "METRICS", local)
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


def test_contract_inventory_exact_aliases_and_canonical_digest(client):
    inventory = client.get("/contract")
    alias = client.get("/api/contract")
    schema = client.get("/contract/schema")
    schema_alias = client.get("/api/contract/schema")
    assert inventory.status_code == schema.status_code == 200
    assert inventory.content == alias.content
    assert schema.content == schema_alias.content
    data = inventory.json()
    assert data["contract_version"] == CONTRACT_VERSION
    assert data["canonical_operation_count"] == 30
    assert data["operation_count"] == 60
    assert data["canonical_schema_sha256"] == hashlib.sha256(schema.content).hexdigest()
    assert data == contract_inventory(schema.json())
    assert schema.content == canonical_json(client.get("/openapi.json").json())
    ids = {row[k] for row in data["operations"] for k in ("operation_id", "alias_operation_id")}
    assert len(ids) == 60
    assert data["operations"] == sorted(data["operations"], key=lambda item: (item["path"], item["method"]))


def test_legacy_operation_ids_request_models_and_query_contract(client):
    schema = client.get("/contract/schema").json()
    for method, path, name, model in LEGACY:
        for prefix in ("", "/api"):
            operation = schema["paths"][prefix + path][method]
            assert operation["operationId"] == re.sub(r"\W", "_", name + prefix + path) + "_" + method
            if model is not None:
                body = operation["requestBody"]["content"]["application/json"]["schema"]
                assert body["$ref"] == "#/components/schemas/" + model
    assert {p["name"] for p in schema["paths"]["/runs"]["get"]["parameters"]} == {
        "universe", "model", "splitter", "cost_bps", "seed", "offset", "limit",
    }
    assert schema["components"]["schemas"]["RunRequest"]["additionalProperties"] is False
    assert schema["components"]["schemas"]["HealthResponse"]["properties"]["runs"]["type"] == "integer"


@pytest.mark.parametrize("mutation", ["duplicate_id", "missing_alias", "orphan_alias", "different_schema", "bad_ref", "remote_ref"])
def test_contract_fails_closed_on_schema_inconsistency(mutation):
    schema = copy.deepcopy(main.app.openapi())
    if mutation == "duplicate_id":
        schema["paths"]["/api/health"]["get"]["operationId"] = schema["paths"]["/health"]["get"]["operationId"]
    elif mutation == "missing_alias":
        del schema["paths"]["/api/health"]
    elif mutation == "orphan_alias":
        del schema["paths"]["/health"]
    elif mutation == "different_schema":
        schema["paths"]["/api/health"]["get"]["summary"] = "changed"
    else:
        schema["paths"]["/health"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = (
            "#/components/schemas/Absent" if mutation == "bad_ref" else "https://invalid.example/schema"
        )
    with pytest.raises(ContractError):
        contract_inventory(schema)


@pytest.mark.parametrize("path", ["/contract", "/contract/schema", "/runs?limit=2",
                                  "/evidence/provenance", "/portfolio/returns-sets", "/readings"])
def test_snapshot_provenance_and_alias_conditional(client, path):
    first = client.get(path)
    alias = client.get("/api" + path)
    assert first.status_code == alias.status_code == 200
    digest = hashlib.sha256(first.content).hexdigest()
    assert first.content == alias.content
    assert first.headers["x-quantai-representation-sha256"] == alias.headers["x-quantai-representation-sha256"] == digest
    assert first.headers["etag"] == '"' + digest + '"'
    conditional = client.get("/api" + path, headers={"If-None-Match": first.headers["etag"]})
    assert conditional.status_code == 304
    assert conditional.content == b""
    assert conditional.headers["x-quantai-representation-sha256"] == digest


def test_server_correlation_and_no_raw_log(client, monkeypatch, caplog):
    supplied = "not-trusted-sensitive-caller-value"
    first = client.get("/health/live", headers={"X-Request-ID": supplied, "Origin": "http://localhost:8001"})
    request_id = first.headers["x-request-id"]
    assert re.fullmatch("[0-9a-f]{32}", request_id)
    assert request_id != supplied
    assert first.headers["x-quantai-contract-version"] == CONTRACT_VERSION
    assert "X-Request-ID" in first.headers["access-control-expose-headers"]

    def broken(_):
        raise RuntimeError("secret raw user value")

    monkeypatch.setattr(main, "simulate_mine", broken)
    reply = client.post("/mine/simulate", json={}, headers={"X-Request-ID": supplied})
    assert reply.status_code == 500
    assert reply.headers["x-request-id"] != request_id
    assert reply.headers["x-request-id"] in caplog.text
    assert supplied not in caplog.text and "secret raw user value" not in caplog.text
    assert reply.headers["x-quantai-error-code"] == "internal_error"
    assert "x-quantai-representation-sha256" not in reply.headers


def test_metrics_fixed_cardinality_and_accounting(client):
    first = client.get("/metrics")
    assert first.headers["cache-control"] == "private, no-store"
    assert first.json()["counters"]["completed"] == 0
    one = client.get("/health/live")
    two = client.post("/mine/operating-cost", content=b"{}")
    three = client.post("/mine/simulate", content=b'{"tariff":NaN}')
    four = client.get("/unknown-user-data")
    expected_bytes = sum(len(x.content) for x in (one, two, three, four))
    data = client.get("/api/metrics").json()
    c = data["counters"]
    assert c["completed"] == 4 and c["incomplete"] == 0
    assert c["get"] == c["post"] == 2
    assert c["2xx"] == c["4xx"] == 2
    assert c["request_bytes"] == len(b"{}") + len(b'{"tariff":NaN}')
    assert c["response_bytes"] == expected_bytes
    assert sum(data["latency_histogram_ms"]["counts"]) == 4
    assert data["inflight"] == 0
    assert client.get("/metrics").json() == data  # observer itself is excluded
    assert "unknown-user-data" not in str(data)
    assert len(first.content) < 2048


def test_liveness_does_not_require_readiness(tmp_path):
    main.app.state.store = main.WebStore(tmp_path)
    try:
        with TestClient(main.app) as c:
            assert c.get("/health/live").status_code == 200
            assert c.get("/health").status_code == 503
            assert c.get("/health/dependencies").status_code == 503
    finally:
        del main.app.state.store


def test_concurrent_small_local_witness_preserves_response_and_counts(client):
    # Four requests, no saturation attempt, all local deterministic calculations.
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as workers:
        replies = list(workers.map(lambda _: client.post("/mine/operating-cost", json={"uptime": 0.8}), range(4)))
    elapsed = time.perf_counter() - start
    assert all(r.status_code == 200 for r in replies)
    assert len({r.content for r in replies}) == 1
    assert len({r.headers["x-request-id"] for r in replies}) == 4
    assert all(len(r.content) < 4096 for r in replies)
    data = client.get("/metrics").json()
    assert data["counters"]["completed"] == 4
    assert data["counters"]["response_bytes"] == sum(len(r.content) for r in replies)
    assert data["latency_histogram_ms"]["counts"] and elapsed >= 0
    assert data["inflight"] == 0


def test_deterministic_local_endpoint_latency_size_smoke(client):
    for path in ("/health/live", "/contract", "/contract/schema", "/runs?limit=5", "/evidence/provenance"):
        start = time.perf_counter_ns()
        first = client.get(path)
        elapsed_ms = (time.perf_counter_ns() - start) / 1e6
        assert first.status_code == 200 and 0 < len(first.content) < 1024 * 1024
        assert elapsed_ms >= 0
        assert first.content == client.get(path).content
    data = client.get("/metrics").json()
    assert data["counters"]["completed"] == 10
    assert data["counters"]["duration_ms"] >= 0
    assert sum(data["latency_histogram_ms"]["counts"]) == 10
