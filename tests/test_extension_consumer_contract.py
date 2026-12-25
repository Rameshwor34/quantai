"""Offline consumer admission, independent declared response checks and route drift."""
from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from quantai_api import main, recipe_cli, resilience
from quantai_api.consumer_contract import (
    admit_consumer,
    consumer_inventory,
    execute_local_declared,
    recipe_impact,
    verify_consumer_report,
    verify_declared_response,
)
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.contract_audit import snapshot_from_schema
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import conditional_document, draft_document, import_document

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"


@pytest.fixture(scope="module")
def consumer():
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    return admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


def _doc(consumer, method, route, **kwargs):
    return draft_document(consumer.admitted, {"method": method, "route": route, **kwargs})


def _execute(client, consumer, doc):
    return execute_local_declared(client, consumer, import_document(consumer.admitted, doc))


def test_consumer_exact_admission_inventory(consumer):
    inventory = consumer_inventory(consumer)
    assert inventory["status_rule_count"] == 245
    assert inventory["success_counts"] == {
        "typed_known_fields": 17, "aggregate_csv": 2, "dynamic_json": 10, "no_body": 0,
    }
    assert "not certified" in inventory["scope"]


@pytest.mark.parametrize("mutation", ["hash", "known_model_type", "nested_model", "unknown_model", "header_pattern"])
def test_consumer_admission_rejects_schema_drift(mutation):
    original = copy.deepcopy(main.app.openapi())
    if mutation == "known_model_type":
        original["components"]["schemas"]["HealthResponse"]["properties"]["runs"]["type"] = "string"
    elif mutation == "nested_model":
        original["components"]["schemas"]["ScorePayload"]["properties"]["n"]["type"] = "string"
    elif mutation == "unknown_model":
        original["components"]["schemas"]["UnsupportedPayload"] = {"type": "object"}
        for prefix in ("", "/api"):
            original["paths"][prefix + "/health"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = (
                "#/components/schemas/UnsupportedPayload"
            )
    elif mutation == "header_pattern":
        original["components"]["headers"]["RequestId"]["schema"]["pattern"] = ".*"
    inventory = contract_inventory(original)
    digest = "0"*64 if mutation == "hash" else inventory["canonical_schema_sha256"]
    with pytest.raises(ClientContractError):
        admit_consumer(canonical_json(original), inventory, expected_sha256=digest)


@pytest.mark.parametrize("method,route,kwargs,level", [
    ("GET", "/health", {}, "typed_known_fields"),
    ("GET", "/health/dependencies", {}, "typed_known_fields"),
    ("GET", "/contract", {}, "typed_known_fields"),
    ("GET", "/runs", {"query": {"limit": 1}}, "typed_known_fields"),
    ("GET", "/readings", {}, "dynamic_json"),
    ("POST", "/portfolio/forecast", {"body": {"returns_set": "multi_asset"}}, "typed_known_fields"),
    ("POST", "/portfolio/forecast/export", {"body": {"returns_set": "multi_asset"}}, "aggregate_csv"),
    ("POST", "/mine/operating-cost", {"body": {}}, "typed_known_fields"),
    ("POST", "/mine/economics/export", {"body": {
        "witness": {"start": "2028-02-28", "days": 3, "paths": 4},
        "baseline": {"tariff": [{"effective": "2028-02-28", "usd_kwh": .1}]},
        "variant": {"tariff": [{"effective": "2028-02-28", "usd_kwh": .2}]},
    }}, "aggregate_csv"),
])
def test_actual_declared_response_and_aggregate_receipt(client, consumer, method, route, kwargs, level):
    doc = _doc(consumer, method, route, **kwargs)
    report = _execute(client, consumer, doc)
    assert report["receipt"]["status_code"] == 200
    assert report["evidence_level"] == level
    assert report["validated_header_count"] == report["declared_header_count"]
    assert report["receipt"]["response_bytes"] > 0
    assert "multi_asset" not in json.dumps(report)
    verified = verify_consumer_report(consumer, doc, report)
    assert verified["metadata_integrity_verified"] and not verified["raw_response_reverified"]


def test_health_degraded_union_documented(consumer, tmp_path):
    main.app.state.store = main.WebStore(tmp_path)
    try:
        with TestClient(main.app) as c:
            doc = _doc(consumer, "GET", "/health")
            report = _execute(c, consumer, doc)
            assert report["receipt"]["status_code"] == 503
            assert report["matched_models"] == ["HealthResponse"]
    finally:
        del main.app.state.store


@pytest.mark.parametrize("mutation", ["missing_field", "wrong_type", "null_required"])
def test_independent_known_response_shape_validation(client, consumer, mutation):
    doc = _doc(consumer, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"})
    recipe = import_document(consumer.admitted, doc)
    real = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    payload = real.json()
    if mutation == "missing_field":
        del payload["scores"]["mean_pinball"]
    elif mutation == "wrong_type":
        payload["scores"]["n"] = "190"
    else:
        payload["scores"]["mean_pinball"] = None
    raw = canonical_json(payload)
    h = dict(real.headers) | {"content-length": str(len(raw))}
    with pytest.raises(ClientContractError):
        verify_declared_response(consumer, recipe, status=200, headers=h, body=raw)


def test_extension_preserved_and_report_hash_contains_exact_bytes(client, consumer):
    doc = _doc(consumer, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"})
    recipe = import_document(consumer.admitted, doc)
    real = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    payload = real.json() | {"future_extension": "private-marker"}
    raw = canonical_json(payload)
    report = verify_declared_response(consumer, recipe, status=200,
                                      headers=dict(real.headers) | {"content-length": str(len(raw))}, body=raw)
    assert report["receipt"]["response_sha256"] == hashlib.sha256(raw).hexdigest()
    assert "private-marker" not in json.dumps(report)


@pytest.mark.parametrize("mutation", ["missing_nosniff", "wrong_nosniff", "cookie", "oversize", "media"])
def test_schema_driven_header_policy(client, consumer, mutation):
    doc = _doc(consumer, "POST", "/mine/operating-cost", body={})
    recipe = import_document(consumer.admitted, doc)
    actual = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    hs = dict(actual.headers)
    if mutation == "missing_nosniff":
        del hs["x-content-type-options"]
    elif mutation == "wrong_nosniff":
        hs["x-content-type-options"] = "unsafe"
    elif mutation == "cookie":
        hs["set-cookie"] = "private-value"
    elif mutation == "oversize":
        hs["extra"] = "x"*2049
    else:
        hs["content-type"] = "text/plain"
    with pytest.raises(ClientContractError):
        verify_declared_response(consumer, recipe, status=200, headers=hs, body=actual.content)


@pytest.mark.parametrize("mutation", ["formula", "column", "filename"])
def test_csv_aggregate_shape_and_attachment_rejected(client, consumer, mutation):
    doc = _doc(consumer, "POST", "/portfolio/forecast/export", body={"returns_set": "multi_asset"})
    recipe = import_document(consumer.admitted, doc)
    actual = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    rows = list(csv.reader(io.StringIO(actual.text)))
    headers = dict(actual.headers)
    if mutation == "formula":
        rows[1][rows[0].index("mean_pinball")] = "=1+1"
    elif mutation == "column":
        rows[0][rows[0].index("mean_pinball")] = "wrong_column"
    else:
        headers["content-disposition"] = 'attachment; filename="../unsafe.csv"'
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerows(rows)
    raw = output.getvalue().encode()
    headers["content-length"] = str(len(raw))
    with pytest.raises(ClientContractError):
        verify_declared_response(consumer, recipe, status=200, headers=headers, body=raw)


def test_actual_conditional_no_body(client, consumer):
    original = _doc(consumer, "GET", "/runs", query={"limit": 1})
    first = _execute(client, consumer, original)
    conditional = conditional_document(consumer.admitted, original, first["receipt"])
    result = _execute(client, consumer, conditional)
    assert result["receipt"]["status_code"] == 304
    assert result["evidence_level"] == "no_body"
    assert result["receipt"]["response_bytes"] == 0
    assert verify_consumer_report(consumer, conditional, result)["metadata_integrity_verified"]


def test_429_required_header_and_one_attempt(client, consumer, monkeypatch):
    class Busy:
        calls = 0

        def acquire(self, *, blocking):
            self.calls += 1
            return False

    busy = Busy()
    monkeypatch.setattr(resilience, "_ADMISSION", busy)
    doc = _doc(consumer, "POST", "/mine/operating-cost", body={})
    result = _execute(client, consumer, doc)
    assert result["receipt"]["status_code"] == 429 and busy.calls == 1
    recipe = import_document(consumer.admitted, doc)
    actual = client.post(recipe.target, content=recipe.body, headers=recipe.headers)
    headers = dict(actual.headers)
    del headers["retry-after"]
    with pytest.raises(ClientContractError):
        verify_declared_response(consumer, recipe, status=429, headers=headers, body=actual.content)
    assert busy.calls == 2


def test_report_tamper_and_stale_recipe_block(client, consumer):
    doc = _doc(consumer, "GET", "/health")
    report = _execute(client, consumer, doc)
    with pytest.raises(ClientContractError):
        verify_consumer_report(consumer, doc, report | {"consumer_report_sha256": "0"*64})
    other = _doc(consumer, "GET", "/health/live")
    with pytest.raises(ClientContractError):
        verify_consumer_report(consumer, other, report)


@pytest.mark.parametrize("mutation,verdict", [
    ("same", "no_normalized_route_change"), ("unrelated", "no_normalized_route_change"),
    ("additive", "compatible_additive_static"), ("bound", "breaking_or_removed"),
    ("response", "manual_review_required"),
])
def test_recipe_specific_static_drift(consumer, mutation, verdict):
    original = copy.deepcopy(main.app.openapi())
    current = copy.deepcopy(original)
    doc = _doc(consumer, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"})
    if mutation == "unrelated":
        current["info"]["description"] += " new description"
    elif mutation == "additive":
        current["components"]["schemas"]["ForecastRequest"]["properties"]["optional_new"] = {"type": "string"}
    elif mutation == "bound":
        current["components"]["schemas"]["ForecastRequest"]["properties"]["window"]["maximum"] = 100
    elif mutation == "response":
        current["components"]["schemas"]["ForecastPayload"]["properties"]["new_metadata"] = {"type": "string"}
    prior = snapshot_from_schema(original, "a"*40)
    newer = snapshot_from_schema(current, "b"*40)
    report = recipe_impact(prior, newer, doc)
    assert report["verdict"] == verdict
    assert report["explicit_rebuild_required"] == (mutation != "same")
    assert report == recipe_impact(prior, newer, doc)
    assert "multi_asset" not in json.dumps(report)


def test_cli_local_consumer_witness_no_network_or_files(monkeypatch, capsys, tmp_path, consumer):
    def forbidden(*args, **kwargs):
        raise AssertionError("external HTTP transport called")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
    monkeypatch.chdir(tmp_path)
    doc = _doc(consumer, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"})
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json(doc))))
    assert recipe_cli.main(["consumer-execute", "--execute-local"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["receipt"]["status_code"] == 200
    assert "multi_asset" not in json.dumps(report)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json({"document": doc, "report": report}))))
    assert recipe_cli.main(["consumer-verify"]) == 0
    proof = json.loads(capsys.readouterr().out)
    assert proof["metadata_integrity_verified"] and not proof["raw_response_reverified"]
    assert list(tmp_path.iterdir()) == []
