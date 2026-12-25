"""End-to-end offline research recipe admission, protocol validation and receipts."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import (
    ClientContractError,
    admit_contract,
    build_recipe,
    execute_local,
    response_receipt,
    retry_advice,
    validate_response,
)

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


@pytest.fixture
def contract(client):
    raw = client.get("/contract/schema").content
    inventory = client.get("/contract").json()
    return admit_contract(raw, inventory, expected_sha256=hashlib.sha256(raw).hexdigest())


def test_contract_admission(client, contract):
    assert contract.api_version == main.__version__
    assert contract.operation_id("POST", "/portfolio/forecast") == "portfolio_forecast_portfolio_forecast_post"
    assert contract.operation_id("GET", "/runs") == "list_runs_runs_get"
    recipe = build_recipe(contract, "GET", "/contract/schema")
    verified, body = execute_local(client, recipe)
    assert verified.body_sha256 == contract.schema_sha256
    assert body == client.get("/openapi.json").json() or json.loads(body) == client.get("/openapi.json").json()


@pytest.mark.parametrize("mutation", ["hash", "pretty", "inventory", "version", "reference", "schema", "noncanonical"])
def test_reject_unadmitted_contract(client, mutation):
    raw = client.get("/contract/schema").content
    inventory = client.get("/contract").json()
    digest = hashlib.sha256(raw).hexdigest()
    version = main.__version__
    if mutation == "hash":
        digest = "0" * 64
    elif mutation == "pretty":
        raw = json.dumps(json.loads(raw), indent=2).encode()
        digest = hashlib.sha256(raw).hexdigest()
    elif mutation == "inventory":
        inventory["operation_count"] = -1
    elif mutation == "version":
        version = "99.99"
    elif mutation == "reference":
        schema = json.loads(raw)
        schema["paths"]["/runs"]["post"]["requestBody"]["content"]["application/json"]["schema"]["$ref"] = "#/absent"
        raw = canonical_json(schema)
        digest = hashlib.sha256(raw).hexdigest()
    elif mutation == "schema":
        schema = json.loads(raw)
        for prefix in ("", "/api"):
            schema["paths"][prefix+"/runs"]["post"]["requestBody"]["content"]["application/json"]["schema"]["$ref"] = (
                "#/components/schemas/MineRequest"
            )
        raw = canonical_json(schema)
        digest = hashlib.sha256(raw).hexdigest()
        inventory = contract_inventory(schema)
    else:
        raw = b'{"x":1,"x":2}'
        digest = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ClientContractError):
        admit_contract(raw, inventory, expected_sha256=digest, expected_api_version=version)


def test_deterministic_recipes_and_query_encoding(contract):
    a = build_recipe(contract, "GET", "/runs", query={"seed": 42, "limit": 5, "model": "ridge"})
    b = build_recipe(contract, "GET", "/runs", query={"model": "ridge", "limit": 5, "seed": 42})
    assert a == b
    assert a.target == "/runs?limit=5&model=ridge&seed=42"
    direct = build_recipe(contract, "GET", "/runs/{run_id}", path_params={"run_id": "cr-ridge-pwf-c05-s42"})
    assert direct.target == "/runs/cr-ridge-pwf-c05-s42"
    req = {"universe": "crypto", "model": "ridge", "splitter": "purged_walk_forward"}
    p = build_recipe(contract, "POST", "/runs", body=req)
    assert json.loads(p.body)["splitter"] == "pwf"
    assert p == build_recipe(contract, "POST", "/runs", body=dict(reversed(list(req.items()))))
    assert "purged_walk_forward" not in repr(p)


@pytest.mark.parametrize("method,route,kwargs", [
    ("GET", "https://external.test/runs", {}),
    ("GET", "/api/runs", {}),
    ("DELETE", "/runs", {}),
    ("GET", "/metrics", {}),
    ("GET", "/runs", {"query": {"limit": "2"}}),
    ("GET", "/runs", {"query": {"cost_bps": True}}),
    ("GET", "/runs", {"query": {"limit": 101}}),
    ("GET", "/runs", {"query": {"model": "ridge&seed=44"}}),
    ("GET", "/runs", {"body": {}}),
    ("GET", "/runs/{run_id}", {"path_params": {"run_id": "../secret"}}),
    ("GET", "/runs/{run_id}", {"path_params": {"run_id": "x%2Fy"}}),
    ("GET", "/runs/compare", {"query": {"left": "abc"}}),
    ("GET", "/health", {"query": {"x": 1}}),
    ("POST", "/mine/simulate", {"body": {"n_paths": "100"}}),
    ("POST", "/mine/simulate", {"body": {"tariff": float("nan")}}),
    ("POST", "/mine/simulate", {"body": {"unknown": "sensitive"}}),
    ("POST", "/mine/simulate", {"body": {1: 2}}),
    ("POST", "/mine/simulate", {"body": {}, "query": {"x": 1}}),
    ("POST", "/mine/simulate", {"body": {}, "if_none_match": '"' + "a" * 64 + '"'}),
    ("GET", "/runs", {"if_none_match": "arbitrary"}),
])
def test_reject_invalid_recipe(contract, method, route, kwargs):
    with pytest.raises(ClientContractError):
        build_recipe(contract, method, route, **kwargs)


def test_modified_recipe_and_credential_rejected(client, contract):
    recipe = build_recipe(contract, "GET", "/health")
    for modified in (replace(recipe, target="/docs"),
                     replace(recipe, target="//external.test"),
                     replace(recipe, method="DELETE"),
                     replace(recipe, recipe_sha256="f"*64)):
        with pytest.raises(ClientContractError):
            execute_local(client, modified)
    with TestClient(main.app, headers={"Authorization": "Bearer secret"}) as credentialed:
        with pytest.raises(ClientContractError):
            execute_local(credentialed, recipe)


def test_snapshot_conditional_receipt(client, contract):
    recipe = build_recipe(contract, "GET", "/runs", query={"limit": 2})
    first, data = execute_local(client, recipe)
    assert first.status_code == 200 and first.etag == '"' + hashlib.sha256(data).hexdigest() + '"'
    receipt = response_receipt(recipe, first)
    assert receipt["response_sha256"] == hashlib.sha256(data).hexdigest()
    assert "limit" not in json.dumps(receipt)
    conditional = build_recipe(contract, "GET", "/runs", query={"limit": 2}, if_none_match=first.etag)
    second, empty = execute_local(client, conditional)
    assert second.status_code == 304 and empty == b""
    assert dict(second.provenance)["representation_sha256"] == first.body_sha256
    assert second.request_id != first.request_id
    with pytest.raises(ClientContractError):
        response_receipt(conditional, first)


@pytest.mark.parametrize("mutation", ["etag", "hash", "version", "request_id", "body", "cache", "length"])
def test_snapshot_response_metadata_tampering(client, contract, mutation):
    recipe = build_recipe(contract, "GET", "/runs", query={"limit": 1})
    raw = client.get(recipe.target)
    h = dict(raw.headers)
    payload = raw.content
    if mutation == "etag":
        h["etag"] = '"'+ "f"*64 + '"'
    elif mutation == "hash":
        h["x-quantai-representation-sha256"] = "f"*64
    elif mutation == "version":
        h["x-quantai-api-version"] = "99"
    elif mutation == "request_id":
        h["x-request-id"] = "user-value"
    elif mutation == "body":
        payload = payload[:-1] + b" "
    elif mutation == "cache":
        h["cache-control"] = "public,max-age=100"
    else:
        h["content-length"] = "1"
    with pytest.raises(ClientContractError):
        validate_response(recipe, status=200, headers=h, body=payload)


@pytest.mark.parametrize("route", ["/portfolio/forecast", "/portfolio/forecast/export", "/portfolio/drawdowns",
                                  "/portfolio/tail-compare", "/execution/capacity"])
def test_synthetic_provenance_receipt(client, contract, route):
    req = {"returns_set": "multi_asset"}
    if route == "/portfolio/tail-compare":
        req["n_boot"] = 100
    if route == "/execution/capacity":
        req["observations"] = 5
    recipe = build_recipe(contract, "POST", route, body=req)
    verified, content = execute_local(client, recipe)
    receipt = response_receipt(recipe, verified)
    assert receipt["status_code"] == 200
    assert receipt["provenance"]["synthetic_panel_sha256"] == main.WebStore(PUBLIC).synthetic_panel("multi_asset")[1]
    assert receipt["response_bytes"] == len(content)
    assert "multi_asset" not in json.dumps(receipt)
    assert "returns_set" not in json.dumps(receipt)


def test_economic_pair_csv_receipt_and_configuration(client, contract):
    request = {"witness": {"start": "2028-02-28", "days": 3, "paths": 8},
               "baseline": {"tariff": [{"effective": "2028-02-28", "usd_kwh": .1}]},
               "variant": {"tariff": [{"effective": "2028-02-28", "usd_kwh": .2}]}}
    values = []
    for route in ("/mine/economics/compare", "/mine/economics/export"):
        recipe = build_recipe(contract, "POST", route, body=request)
        result, _ = execute_local(client, recipe)
        values.append(dict(result.provenance))
    assert values[0] == values[1]
    assert "declared_reward_matrix_sha256" in values[0]


def test_variant_nested_defaults_are_not_injected(client, contract):
    recipe = build_recipe(contract, "POST", "/mine/sensitivity", body={
        "baseline": {"horizon_months": 3, "n_paths": 100},
        "variants": {"one": {"tariff": 0.1}},
    })
    assert json.loads(recipe.body)["variants"] == {"one": {"tariff": .1}}
    assert execute_local(client, recipe)[0].status_code == 200


def test_retry_advice_bounded_and_receipt_binding(client, contract, monkeypatch):
    recipe = build_recipe(contract, "POST", "/mine/operating-cost", body={})
    from quantai_api import resilience

    class Busy:
        def acquire(self, *, blocking):
            return False

    monkeypatch.setattr(resilience, "_ADMISSION", Busy())
    response, _ = execute_local(client, recipe)
    assert response.status_code == 429
    assert retry_advice(recipe, response, attempt=1)["delay_seconds"] == 1
    assert not retry_advice(recipe, response, attempt=2)["retry_permitted"]
    other = build_recipe(contract, "POST", "/mine/operating-cost", body={"uptime": .5})
    with pytest.raises(ClientContractError):
        retry_advice(other, response, attempt=1)


def test_tampered_panel_provenance_rejected(client, contract):
    recipe = build_recipe(contract, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"})
    actual = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    result = actual.json()
    result["basis"]["canonical_json_sha256"] = "0"*64
    body = canonical_json(result)
    headers = dict(actual.headers) | {"content-length": str(len(body))}
    with pytest.raises(ClientContractError):
        validate_response(recipe, status=200, headers=headers, body=body)
