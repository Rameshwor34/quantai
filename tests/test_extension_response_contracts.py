"""Runtime parity for documented response models and HTTP representation metadata."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from pydantic import ValidationError

from quantai_api import main, recipe_cli, schemas
from quantai_api import response_contracts as models
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.contract_audit import audit_contracts, snapshot_from_schema
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import draft_document, import_document, local_contract, review_document

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"
WITNESS = {"start": "2028-02-28", "days": 3, "paths": 8}
SCENARIO = {"tariff": [{"effective": "2028-02-28", "usd_kwh": 0.1}]}
PAIR = {"witness": WITNESS, "baseline": SCENARIO, "variant": SCENARIO}


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


# All 18 typed JSON operations, not just selected examples.
CASES = [
    ("GET", "/health", None, None),
    ("GET", "/health/dependencies", None, None),
    ("GET", "/health/live", None, None),
    ("GET", "/metrics", None, None),
    ("GET", "/contract", None, None),
    ("GET", "/capabilities", None, None),
    ("GET", "/runs", {"limit": 2}, None),
    ("GET", "/runs/compare", {"left": "cr-buy_and_hold-kfold-c00-s42", "right": "cr-buy_and_hold-kfold-c05-s42"}, None),
    ("GET", "/evidence/provenance", None, None),
    ("GET", "/portfolio/returns-sets", None, None),
    ("POST", "/runs", None, {"universe": "crypto", "model": "ridge"}),
    ("POST", "/portfolio/forecast", None, {"returns_set": "multi_asset"}),
    ("POST", "/portfolio/forecast/bootstrap", None, {"returns_set": "multi_asset", "n_boot": 100}),
    ("POST", "/portfolio/drawdowns", None, {"returns_set": "multi_asset"}),
    ("POST", "/mine/operating-cost", None, {"uptime": 0}),
    ("POST", "/execution/capacity", None, {"returns_set": "multi_asset", "observations": 5}),
    ("POST", "/mine/economics", None, {"witness": WITNESS, "scenario": SCENARIO}),
    ("POST", "/mine/economics/compare", None, PAIR),
]


@pytest.mark.parametrize("method,path,params,body", CASES)
def test_actual_payload_matches_declared_response_model(client, method, path, params, body):
    response = client.request(method, path, params=params, json=body) if method == "POST" else client.get(path, params=params)
    assert response.status_code == 200
    schema = main.app.openapi()
    operation = schema["paths"][path][method.lower()]
    documented = operation["responses"]["200"]
    ref = documented["content"]["application/json"]["schema"]["$ref"]
    name = ref.rsplit("/", 1)[-1]
    model = getattr(models, name, None) or getattr(schemas, name)
    payload = response.json()
    model.model_validate(payload, strict=True)
    required = schema["components"]["schemas"][name].get("required", [])
    assert set(required) <= set(payload)
    for name, header in documented["headers"].items():
        header = schema["components"]["headers"][header["$ref"].rsplit("/", 1)[-1]]
        assert name.lower() in response.headers
        if "const" in header["schema"]:
            assert response.headers[name] == header["schema"]["const"]
    alias = schema["paths"]["/api" + path][method.lower()]
    assert alias["responses"] == operation["responses"]
    if "etag" in response.headers:
        assert response.headers["x-quantai-representation-sha256"] == hashlib.sha256(response.content).hexdigest()


@pytest.mark.parametrize("path,body", [
    ("/portfolio/forecast/export", {"returns_set": "multi_asset"}),
    ("/mine/economics/export", PAIR),
])
def test_csv_documented_media_and_attachment(client, path, body):
    response = client.post(path, json=body)
    assert response.status_code == 200
    docs = main.app.openapi()["paths"][path]["post"]["responses"]["200"]
    assert docs["content"]["text/csv"]["schema"]["type"] == "string"
    ref = docs["headers"]["Content-Disposition"]["$ref"].rsplit("/", 1)[-1]
    assert main.app.openapi()["components"]["headers"][ref]["required"]
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]


def test_response_shape_rejection_no_leak_and_no_stripping(client, monkeypatch):
    req = {"returns_set": "multi_asset"}
    payload = client.post("/portfolio/forecast", json=req).json()
    extra = copy.deepcopy(payload) | {"future_extension": {"value": 1}}
    monkeypatch.setattr(main, "forecast_summary", lambda *args: extra)
    response = client.post("/portfolio/forecast", json=req)
    assert response.status_code == 200 and response.content == JSONResponse(extra).body
    invalid = copy.deepcopy(payload)
    invalid["basis"].pop("canonical_json_sha256")
    invalid["scores"]["n"] = "SENSITIVE_FIXTURE_VALUE"
    monkeypatch.setattr(main, "forecast_summary", lambda *args: invalid)
    response = client.post("/portfolio/forecast", json=req)
    assert response.status_code == 500
    assert response.json() == {"detail": "internal service error"}
    assert "SENSITIVE_FIXTURE_VALUE" not in response.text
    assert "etag" not in response.headers


def test_snapshot_validator_preserves_original_bytes_and_conditional_metadata(client, monkeypatch):
    original = client.get("/runs?limit=1")
    extra = original.json() | {"future_extension": [1, 2]}
    monkeypatch.setattr(main, "catalogue", lambda *args: extra)
    same = client.get("/runs?limit=1")
    assert same.content == JSONResponse(extra).body
    digest = hashlib.sha256(same.content).hexdigest()
    assert same.headers["etag"] == '"' + digest + '"'
    conditional = client.get("/api/runs?limit=1", headers={"If-None-Match": same.headers["etag"]})
    assert conditional.status_code == 304 and conditional.content == b""
    schema = main.app.openapi()
    docs = schema["paths"]["/runs"]["get"]["responses"]["304"]
    if "$ref" in docs:
        docs = schema["components"]["responses"][docs["$ref"].rsplit("/", 1)[-1]]
    assert "content" not in docs
    ref = docs["headers"]["ETag"]["$ref"].rsplit("/", 1)[-1]
    assert main.app.openapi()["components"]["headers"][ref]["required"]
    assert conditional.headers["x-quantai-representation-sha256"] == digest


@pytest.mark.parametrize("model,payload", [
    (models.LivePayload, {"status": "alive", "api_version": "0.1.0"}),  # missing scope
    (models.ContractPayload, {"contract_version": "old"}),             # missing digest/operations
    (models.DrawdownsPayload, {"basis": {}, "episode_count": True}),   # wrong count/missing fields
    (models.OperatingPayload, {"version": "operating-cost-v1", "margin_usd_day": float("inf")}),
])
def test_malformed_fixtures_fail_closed(model, payload):
    with pytest.raises(models.ResponseShapeError):
        models.validate_payload(model, payload)
    with pytest.raises(ValidationError):
        model.model_validate(payload, strict=True)


def test_health_and_dependency_degraded_shapes(tmp_path):
    main.app.state.store = main.WebStore(tmp_path)
    try:
        with TestClient(main.app) as client:
            health = client.get("/health")
            assert health.status_code == 503
            schemas.HealthResponse.model_validate(health.json(), strict=True)
            assert health.content == JSONResponse({"status": "degraded", "runs": 0, "trials": 0,
                                                   "data": "unavailable", "disclaimer": main.DISCLAIMER}).body
            deps = client.get("/health/dependencies")
            assert deps.status_code == 503
            models.DependencyPayload.model_validate(deps.json(), strict=True)
            assert deps.headers["x-quantai-error-code"] == "service_unavailable"
    finally:
        del main.app.state.store


def test_schema_pin_and_static_audit_categorizes_documentation_changes():
    schema = copy.deepcopy(main.app.openapi())
    current = snapshot_from_schema(schema, "b"*40)
    prior_schema = copy.deepcopy(schema)
    for prefix in ("", "/api"):
        old = prior_schema["paths"][prefix+"/portfolio/forecast"]["post"]["responses"]["200"]
        old.pop("headers")
        old["content"]["application/json"]["schema"] = {}
    prior = snapshot_from_schema(prior_schema, "a"*40)
    report = audit_contracts(prior, current)
    assert report["alias_parity_validated"]
    assert report["normalized_operation_changes"]["breaking"] == 0
    assert {f["code"] for f in report["findings"]} >= {
        "declared_response_metadata_changed", "declared_response_schema_or_provenance_changed",
    }
    assert report["verdict"] == "manual_review_required"
    contract = local_contract()
    recipe = draft_document(contract, {"method": "GET", "route": "/health"})
    recipe["contract_sha256"] = prior["inventory"]["canonical_schema_sha256"]
    with pytest.raises(ClientContractError):
        import_document(contract, recipe)
    assert review_document(contract, draft_document(contract, {"method": "GET", "route": "/health"}))["validated"]


def test_coverage_report_and_command(capsys):
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    coverage = models.response_coverage(schema)
    assert inventory["operation_count"] == 2 * coverage["canonical_operations"] == 60
    assert len(canonical_json(schema)) < 256 * 1024
    assert coverage["counts"] == {"typed_json": 18, "typed_csv": 2, "dynamic_or_untyped": 10}
    assert all(row["declared_success_headers"] >= 5 for row in coverage["operations"])
    assert recipe_cli.main(["response-contract-coverage"]) == 0
    actual = json.loads(capsys.readouterr().out)
    assert actual["canonical_schema_sha256"] == hashlib.sha256(canonical_json(schema)).hexdigest()
    assert actual["counts"] == coverage["counts"]
