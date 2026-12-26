"""Generated-only API/SDK exact local parity; never sends private source bytes."""
import base64
import json
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.testclient import TestClient

from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest
from quantai_api import generated_validation as api
from quantai_api import generated_validation_client as client

FIX = Path(__file__).parent/"fixtures"
SCHEMA = FIX/"generated_validation_openapi_v1.json"
SCHEMA_PIN = "eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af"


@pytest.fixture
def local():
    app = api.create_generated_validation_app(FIX)
    with TestClient(app) as transport:
        yield app, transport


def payload(family="strategy"):
    return api.request_for(api.load_fixture(FIX, family)).model_dump(mode="json")


def test_exact_reviewed_machine_readable_schema(local):
    app, transport = local
    assert SCHEMA.read_bytes() == canonical(app.openapi())
    assert digest(SCHEMA.read_bytes()) == SCHEMA_PIN
    assert client.admit_schema(transport, SCHEMA_PIN) == SCHEMA_PIN
    doc = json.loads(SCHEMA.read_bytes())
    assert set(doc["paths"]) == {api.ROUTE}
    assert len(doc["paths"][api.ROUTE]["post"]["requestBody"]["content"]["application/json"]["schema"]["oneOf"]) == 4
    for name in ("StrategyGeneratedRequest", "ForecastGeneratedRequest", "PortfolioGeneratedRequest", "FillGeneratedRequest"):
        props = doc["components"]["schemas"][name]["properties"]
        assert "source_sha256" in props and "metadata_sha256" in props
        assert not set(props) & {"source", "source_path", "raw_data", "url"}


@pytest.mark.parametrize("family", api.FIXTURES)
def test_native_sdk_and_api_exact_parity(local, family):
    _, transport = local
    fixture = api.load_fixture(FIX, family)
    diagnostic, result = api.generated_sdk_result(fixture)
    response = transport.post(api.ROUTE, json=payload(family))
    assert response.status_code == 200
    value = response.json()
    assert value["source_sha256"] == fixture.source.expected_sha256
    assert value["metadata_sha256"] == fixture.metadata.expected_sha256
    assert value["units"] == api.UNITS[family] and value["native_status"] == result.status
    assert base64.b64decode(value["native_receipt_base64"], validate=True) == result.receipt
    assert base64.b64decode(value["preflight_base64"], validate=True) == diagnostic.receipt
    assert base64.b64decode(value["redacted_summary_base64"], validate=True) == result.redacted_summary()
    # existing independent native SDK helper verifies the same native engine bytes
    from runpy import run_path
    req, native, _, verify = run_path(str(Path(__file__).parent/"test_local_validation_sdk.py"))["generated"](family)
    from quantai import local_validation_sdk as sdk
    assert native == result.receipt
    assert verify(req, sdk.PinnedBytes(native, digest(native))).receipt == result.receipt
    actual = client.execute_generated(transport, FIX, family, SCHEMA_PIN)
    assert actual.native_receipt_sha256 == result.receipt_sha256
    assert actual.preflight_sha256 == diagnostic.receipt_sha256
    assert actual.exact_native_bytes_verified and actual.exact_preflight_bytes_verified and actual.exact_summary_bytes_verified
    assert actual.actual_independent_validation is False


@pytest.mark.parametrize("updates,status", [
    ({"source_sha256": "0"*64}, 409),
    ({"metadata_sha256": "0"*64}, 409),
    ({"units": "percent"}, 422),
    ({"family": "forecast"}, 422),
    ({"fixture_id": "forecast-synthetic-v1"}, 422),
    ({"basis": "gross"}, 409),
    ({"clock": "business_daily"}, 409),
    ({"schema_version": "v2"}, 422),
    ({"raw_source": "PRIVATE_SECRET_VALUE"}, 422),
])
def test_hostile_request_scope_shape_and_pin(local, updates, status):
    _, transport = local
    response = transport.post(api.ROUTE, json={**payload(), **updates})
    assert response.status_code == status
    assert "PRIVATE_SECRET_VALUE" not in response.text
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("updates", [
    {"horizon_minutes": True}, {"block_length_issue_clusters": "2"},
    {"as_of_utc": "2024-01-17T02:00:00+00:00"},
])
def test_strict_forecast_declaration_types(local, updates):
    _, transport = local
    assert transport.post(api.ROUTE, json={**payload("forecast"), **updates}).status_code == 422


def test_duplicate_json_and_nonfinite(local):
    _, transport = local
    raw = canonical(payload()).replace(b'"clock":', b'"clock":"PRIVATE_SECRET_VALUE","clock":', 1)
    response = transport.post(api.ROUTE, content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 422 and "PRIVATE_SECRET_VALUE" not in response.text
    response = transport.post(api.ROUTE, content=b'{"a":NaN}', headers={"content-type": "application/json"})
    assert response.status_code == 422


def test_guard_size_query_credentials_content_type(local):
    _, transport = local
    assert transport.post(api.ROUTE, content=b"x"*(api.MAX_BODY+1),
                          headers={"content-type": "application/json"}).status_code == 413
    assert transport.post(api.ROUTE+"?x=private", json=payload()).status_code == 400
    r = transport.post(api.ROUTE, json=payload(), headers={"authorization": "PRIVATE_SECRET_VALUE"})
    assert r.status_code == 400 and "PRIVATE_SECRET_VALUE" not in r.text
    assert transport.post(api.ROUTE, content=canonical(payload()),
                          headers={"content-type": "text/plain"}).status_code == 415
    assert transport.get(api.ROUTE).status_code == 405
    assert transport.get("/health").status_code == 404


def test_no_network_or_external_testclient(local, monkeypatch):
    import socket
    app, transport = local
    def refuse(*a, **kw):
        pytest.fail("unexpected external network")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    assert client.execute_generated(transport, FIX, "fill", SCHEMA_PIN).exact_native_bytes_verified
    external = TestClient(app, base_url="https://example.com")
    try:
        with pytest.raises(ValueError):
            client.execute_generated(external, FIX, "fill", SCHEMA_PIN)
    finally:
        external.close()
    with httpx.Client() as unsupported:
        with pytest.raises(ValueError):
            client.execute_generated(unsupported, FIX, "fill", SCHEMA_PIN)


def test_fixture_pin_admission_blocks_arbitrary_source(tmp_path):
    name = api.FIXTURES["strategy"][0]
    (tmp_path/name).write_bytes(b"PRIVATE_RAW_SOURCE")
    meta = "import_preflight_strategy_metadata_synthetic.json"
    (tmp_path/meta).write_bytes((FIX/meta).read_bytes())
    with pytest.raises(ValueError):
        api.create_generated_validation_app(tmp_path)


def test_wrong_openapi_pin_before_validation(local):
    _, transport = local
    with pytest.raises(ValueError):
        client.execute_generated(transport, FIX, "strategy", "0"*64)


@pytest.mark.parametrize("field", ["units", "native_receipt", "preflight", "redacted_summary", "metadata_sha256"])
def test_valid_openapi_but_forged_response_refused(field):
    original = api.expected_response(api.load_fixture(FIX, "strategy")).model_dump(mode="json")
    if field in ("native_receipt", "preflight", "redacted_summary"):
        # Explicit synthetic hostile envelope; recompute its digest but it
        # still must fail independent native byte comparison.
        data = base64.b64decode(original[field+"_base64"])+b" "
        original[field+"_base64"] = base64.b64encode(data).decode()
        original[field+"_sha256"] = digest(data)
    elif field == "units":
        original[field] = "binary_event_probability"
    else:
        original[field] = "0"*64
    fake = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    headers = {"cache-control": "private, no-store", "x-quantai-generated-contract": api.VERSION}
    @fake.get(api.OPENAPI)
    def schema():
        return JSONResponse(json.loads(SCHEMA.read_bytes()), headers=headers)
    @fake.post(api.ROUTE)
    def forged():
        return JSONResponse(original, headers=headers)
    with TestClient(fake) as transport:
        with pytest.raises(ValueError):
            client.execute_generated(transport, FIX, "strategy", SCHEMA_PIN)


def test_separate_app_not_mounted_to_public_demo():
    from quantai_api.main import app as public_app
    assert api.ROUTE not in {getattr(r, "path", None) for r in public_app.routes}
    assert not hasattr(api, "app")


def test_noncanonical_url_and_nonobject_rejected(local):
    _, transport = local
    assert transport.post("/generated-validation/v1/%72un", json=payload()).status_code == 400
    assert transport.post(api.ROUTE, json=[]).status_code == 422


def test_factory_host_guard_not_even_loopback_server():
    app = api.create_generated_validation_app(FIX)
    with TestClient(app, base_url="http://localhost") as transport:
        assert transport.get(api.OPENAPI).status_code == 403
        with pytest.raises(ValueError):
            client.execute_generated(transport, FIX, "strategy", SCHEMA_PIN)
