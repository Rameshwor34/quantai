"""Parser boundary regressions: reject ambiguous input before research work."""
from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, resilience


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


@pytest.mark.parametrize("query", [
    "limit", "limit=1&", "&limit=1", "limit=1&&offset=0", "=1", "limit=1&%6cimit=2",
    "limit=%00", "limit=%7F", "limit=%C2%80", "limit=%FF", "limit=%ZZ", "limit=1&unknown=2",
])
def test_strict_query_wire(client, query):
    assert client.get("/runs?" + query).status_code == 400


@pytest.mark.parametrize("query", ["limit=1.0", "limit=01", "limit=%2B1", "limit=1e0", "limit=%201", "offset="])
def test_noncanonical_pagination_rejected(client, query):
    assert client.get("/api/runs?" + query).status_code == 422


@pytest.mark.parametrize("method,path", [
    ("GET", "/health?unrecognised=1"), ("GET", "/api/readings?ignored=1"),
    ("GET", "/runs/compare?left=ab&right=cd&ignored=1"),
    ("POST", "/mine/operating-cost?uptime=0.1"), ("POST", "/api/runs?cost_bps=0"),
])
def test_unknown_query_not_ignored(client, method, path):
    assert client.request(method, path, json={} if method == "POST" else None).status_code == 400


@pytest.mark.parametrize("media", [
    "application/json; charset=\"utf-8", "application/json; charset=utf-8\"",
    "application/ +json", "application/+json", "application/vnd.example +json",
    "application/json; charset=utf-8; charset=utf-8", "application/json; charset",
    "application/json; invalid", "application/json; x=", "application/json; x=a; X=b",
])
def test_ambiguous_media_rejected(client, media):
    result = client.post("/mine/operating-cost", content=b"{}", headers={"Content-Type":media})
    assert result.status_code == 415


@pytest.mark.parametrize("media", [
    "application/json", "Application/JSON; Charset=UTF-8",
    'application/vnd.quantai+json; charset="utf-8"', "application/json; profile=research",
])
def test_valid_media_preserves_bytes(client, media):
    expected = client.post("/mine/operating-cost", json={})
    actual = client.post("/api/mine/operating-cost", content=b"{}", headers={"Content-Type":media})
    assert actual.status_code == 200 and actual.content == expected.content


def test_canonical_unreserved_url_equivalence(client):
    ref = client.get("/runs?limit=2&offset=0")
    equivalent = client.get("/api/%72uns?%6cimit=%32&offset=0")
    assert ref.status_code == equivalent.status_code == 200
    assert ref.content == equivalent.content and ref.headers["etag"] == equivalent.headers["etag"]
    assert client.get("/api%2Fruns?limit=2").status_code == 400
    assert client.get("/%2572uns").status_code == 400


@pytest.mark.parametrize("path,raw", [
    ("/runs", b"/other"), ("/runs", b"/%ZZuns"), ("/api/runs", b"/api%2fruns"),
    ("/runs%20", None), ("/runs\\private", None), ("/runs/../health", None),
])
def test_raw_path_rejection_before_route_or_body(path, raw):
    entered, messages = [], []

    async def app(scope, receive, send):
        entered.append("route")

    async def receive():
        entered.append("receive")
        return {"type":"http.request","body":b"{}"}

    async def send(event):
        messages.append(event)

    asyncio.run(resilience.ResilienceMiddleware(app)(
        {"type":"http","method":"POST","path":path,"raw_path":raw}, receive, send))
    assert not entered and messages[0]["status"] == 400


def test_redact_unknown_and_dynamic_json_labels(client):
    secret = "privateTokenABC"
    result = client.post("/mine/operating-cost", json={secret:9})
    assert result.status_code == 422 and secret not in result.text
    assert result.json()["detail"][0]["loc"] == ["body","<field>"]
    result = client.post("/mine/operating-cost", content='{"'+secret+'":NaN}',
                         headers={"Content-Type":"application/json"})
    assert result.status_code == 422 and secret not in result.text
    result = client.post("/mine/sensitivity", json={"variants":{secret:{"tariff":"bad"}}})
    assert result.status_code == 422 and secret not in result.text
    assert "<field>" in result.json()["detail"][0]["loc"]
    known = client.post("/mine/operating-cost", json={"uptime":2})
    assert known.status_code == 422 and known.json()["detail"][0]["loc"] == ["body","uptime"]


def test_query_rejection_precedes_research_call(client, monkeypatch):
    def never(*args):
        pytest.fail("malformed request reached calculation")
    monkeypatch.setattr(main, "operating", never)
    assert client.post("/mine/operating-cost?tariff=0.1", json={}).status_code == 400
    assert client.post("/mine/operating-cost", json={"uptime":2}).status_code == 422


def test_covered_registered_route_query_inventory():
    inventory = main.contract_inventory(main.app.openapi())
    for row in inventory["operations"]:
        method, path = row["method"], row["path"]
        if method == "POST":
            assert path in resilience._POST_ONLY
        elif method == "GET":
            assert path in resilience._GET_ONLY or path in resilience._QUERY_KEYS or path == "/runs/{run_id}"
