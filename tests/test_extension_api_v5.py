"""Malformed-input, concurrency, response and local readiness API regression."""
from __future__ import annotations

import asyncio
import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, resilience

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


@pytest.mark.parametrize("payload,kind", [
    (b'{"tariff":0.1,"tariff":0.2}', "duplicate_field"),
    (b'{"baseline":{"tariff":0.1,"tariff":0.2}}', "duplicate_field"),
    (b'{"tariff":NaN}', "finite_number_required"),
    (b'{"tariff":1e999}', "finite_number_required"),
    (b'{"tariff":-Infinity}', "finite_number_required"),
    (b'{"seed":123456789012345678901}', "numeric_limit"),
    (b'{"x":' + b'[' * 18 + b'0' + b']' * 18 + b'}', "structure_limit"),
    (b'{"x":[' + b'0,' * 2048 + b'0]}', "structure_limit"),
    (b'{"x":"' + b'a' * 1025 + b'"}', "string_limit"),
    (b'{"x":"\\ud800"}', "string_limit"),
    (b'{"x":"\xff"}', "invalid_json"),
    (b'[]', "object_required"),
])
def test_strict_json_rejection(client, payload, kind):
    response = client.post("/mine/simulate", content=payload, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == kind
    assert response.headers["x-quantai-error-code"] == "invalid_request"


@pytest.mark.parametrize("headers,body,status", [
    ({"Content-Length": "1"}, b"{}", 400),
    ({"Content-Length": "abc"}, b"{}", 400),
    ({"Content-Type": "text/plain"}, b"{}", 415),
    ({"Content-Encoding": "gzip"}, b"{}", 415),
    ({"Content-Type": "application/json; charset=utf-16"}, b"{}", 415),
    ({"Content-Type": "application/json; charset=UTF-8"}, b"{}", 200),
    ({"Content-Type": "application/vnd.quantai+json"}, b"{}", 200),
    ({}, b"{}", 200),
])
def test_request_framing_and_content_policy(client, headers, body, status):
    response = client.post("/mine/operating-cost", content=body, headers=headers)
    assert response.status_code == status


@pytest.mark.parametrize("query,status", [
    ("limit=1&limit=2", 400), ("limit=1&%6cimit=2", 400),
    ("q=%ZZ", 400), ("q=" + "a" * 4097, 414),
    ("limit=5", 200),
])
def test_bounded_query(client, query, status):
    assert client.get("/runs?" + query).status_code == status


def test_response_size_limit(client, monkeypatch):
    monkeypatch.setattr(resilience, "MAX_RESPONSE_BYTES", 256)
    response = client.get("/runs?limit=10")
    assert response.status_code == 503
    assert response.json() == {"detail": "response exceeds service limit"}
    assert "etag" not in response.headers
    assert response.headers["cache-control"] == "private, no-store"


def test_hidden_exception_and_recovery(client, monkeypatch):
    def broken(_):
        raise RuntimeError("internal path C:/secret/private.json")

    with monkeypatch.context() as m:
        m.setattr(main, "simulate_mine", broken)
        response = client.post("/mine/simulate", json={})
        assert response.status_code == 500
        assert response.json() == {"detail": "internal service error"}
        assert "secret" not in response.text
        assert response.headers["x-quantai-error-code"] == "internal_error"
    assert client.post("/mine/operating-cost", json={}).status_code == 200


def test_numerical_error_is_not_raw_exception(client, monkeypatch):
    def broken(_):
        raise ValueError("internal path C:/secret/private.json")

    monkeypatch.setattr(main, "simulate_mine", broken)
    response = client.post("/mine/simulate", json={})
    assert response.status_code == 422
    assert "secret" not in response.text
    assert response.headers["x-quantai-error-code"] == "invalid_request"


def test_concurrent_capacity_admission_and_release(client, monkeypatch):
    gate = threading.BoundedSemaphore(1)
    entered, release = threading.Event(), threading.Event()

    def blocking(_):
        entered.set()
        if not release.wait(5):
            raise RuntimeError("test timed out")
        return {"ok": True}

    monkeypatch.setattr(resilience, "_ADMISSION", gate)
    monkeypatch.setattr(main, "simulate_mine", blocking)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(client.post, "/mine/simulate", json={})
        try:
            assert entered.wait(2)
            busy = client.post("/mine/operating-cost", json={})
            assert busy.status_code == 429
            assert busy.headers["retry-after"] == "1"
            assert busy.headers["x-quantai-error-code"] == "capacity_busy"
            assert client.get("/health").status_code == 200  # reads unaffected
        finally:
            release.set()
        assert first.result(timeout=5).status_code == 200
    assert client.post("/mine/operating-cost", json={}).status_code == 200


def test_cache_and_version_policy(client):
    snapshot = client.get("/runs?limit=1")
    assert snapshot.headers["cache-control"] == "public, no-cache"
    unchanged = client.get("/runs?limit=1", headers={"If-None-Match": snapshot.headers["etag"]})
    assert unchanged.status_code == 304 and unchanged.headers["cache-control"] == "public, no-cache"
    for reply in (client.get("/health"), client.get("/health/dependencies"),
                  client.post("/mine/operating-cost", json={}),
                  client.post("/mine/operating-cost", json={"uptime": 2}), client.get("/missing")):
        assert reply.headers["cache-control"] == "private, no-store"
        assert reply.headers["x-content-type-options"] == "nosniff"
        assert reply.headers["x-quantai-api-version"] == main.__version__


def test_dependency_health_approved_panels_and_no_network(client):
    response = client.get("/api/health/dependencies")
    assert response.status_code == 200
    data = response.json()
    assert data["checks"] == {"numpy": True, "pandas": True, "scipy": True}
    assert all(data["approved_synthetic_panels"].values())
    assert "no network" in data["scope"]
    limits = client.get("/capabilities").json()["resilience"]
    assert limits["process_concurrent_posts"] == 4


def test_dependency_health_degrades_for_missing_panels(tmp_path):
    main.app.state.store = main.WebStore(tmp_path)
    try:
        with TestClient(main.app) as c:
            response = c.get("/health/dependencies")
            assert response.status_code == 503
            assert not any(response.json()["approved_synthetic_panels"].values())
            assert response.json()["status"] == "degraded"
    finally:
        del main.app.state.store


def test_seeded_small_malformed_payload_fuzz(client):
    rng = random.Random(225)
    for _ in range(30):
        payload = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 64)))
        response = client.post("/mine/simulate", content=payload, headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        assert response.headers["cache-control"] == "private, no-store"
        assert isinstance(response.json()["detail"], list)


def test_lambda_adapter_json_and_strict_duplicate():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        event = {
            "version": "2.0", "routeKey": "POST /mine/operating-cost",
            "rawPath": "/mine/operating-cost", "rawQueryString": "",
            "headers": {"content-type": "application/json", "host": "localhost"},
            "requestContext": {"http": {"method": "POST", "path": "/mine/operating-cost",
                                         "sourceIp": "127.0.0.1"}, "domainName": "localhost"},
            "body": "{}", "isBase64Encoded": False,
        }
        valid = main.handler(event, {})
        assert valid["statusCode"] == 200
        assert valid["headers"]["cache-control"] == "private, no-store"
        event["body"] = '{"uptime":1,"uptime":0}'
        invalid = main.handler(event, {})
        assert invalid["statusCode"] == 422
        assert json.loads(invalid["body"])["detail"][0]["type"] == "duplicate_field"
    finally:
        asyncio.set_event_loop(None)
        loop.close()
