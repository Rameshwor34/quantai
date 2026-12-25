"""Bounded ASGI lifecycle witnesses without external transport."""
from __future__ import annotations

import asyncio
import json
import threading

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, resilience
from quantai_api.metrics import ProcessMetrics


async def _exercise(events, *, headers=(), response=None, method="POST", send_failure=False):
    consumed, invoked, emitted = [], [], []
    events = iter(events)

    async def receive():
        consumed.append(1)
        value = next(events, None)
        if value is None:
            await asyncio.sleep(60)
        return value

    async def app(scope, receive, send):
        invoked.append(1)
        if method == "POST":
            assert await receive() == {"type": "http.request", "body": b"{}", "more_body": False}
        for event in response if response is not None else [
            {"type": "http.response.start", "status": 200, "headers": [(b"content-length", b"2")]},
            {"type": "http.response.body", "body": b"{}"},
        ]:
            await send(event)

    async def send(event):
        emitted.append(event)
        if send_failure and event["type"] == "http.response.body":
            raise OSError("private transport diagnostic")

    scope = {"type": "http", "method": method, "path": "/local", "headers": list(headers)}
    try:
        await resilience.ResilienceMiddleware(app)(scope, receive, send)
    except OSError:
        assert send_failure
    return consumed, invoked, emitted


def request(body=b"{}", more=False):
    return {"type": "http.request", "body": body, "more_body": more}


def start(status=200, length=None):
    return {"type": "http.response.start", "status": status,
            "headers": [] if length is None else [(b"content-length", length)]}


def body(data=b"", more=False):
    return {"type": "http.response.body", "body": data, "more_body": more}


def status(events):
    assert len(events) == 2
    return events[0]["status"]


@pytest.mark.parametrize("headers,expected", [
    ([(b"content-length", b"2"), (b"transfer-encoding", b"chunked")], 400),
    ([(b"content-length", b"x")], 400),
    ([(b"content-type", b"text/plain")], 415),
    ([(b"content-encoding", b"gzip")], 415),
    ([(b"content-type", b"application/json; charset=utf-16")], 415),
])
def test_preflight_never_reads_body(headers, expected):
    consumed, invoked, emitted = asyncio.run(_exercise([], headers=headers))
    assert consumed == invoked == []
    assert status(emitted) == expected


def test_empty_chunk_limit_and_exact_boundary(monkeypatch):
    monkeypatch.setattr(resilience, "MAX_REQUEST_FRAMES", 3)
    consumed, invoked, emitted = asyncio.run(_exercise([request(b"", True)] * 4))
    assert len(consumed) == 4 and not invoked and status(emitted) == 413
    consumed, invoked, emitted = asyncio.run(_exercise([request(b"", True)] * 2 + [request()]))
    assert len(consumed) == 3 and invoked and status(emitted) == 200


def test_deadline_and_disconnect_no_route(monkeypatch):
    metrics = ProcessMetrics()
    monkeypatch.setattr(resilience, "METRICS", metrics)
    monkeypatch.setattr(resilience, "BODY_READ_SECONDS", .02)
    consumed, invoked, emitted = asyncio.run(_exercise([request(b"{", True)]))
    assert len(consumed) == 2 and not invoked and status(emitted) == 400
    assert json.loads(emitted[1]["body"]) == {"detail": "request body read deadline exceeded"}
    consumed, invoked, emitted = asyncio.run(_exercise([request(b"{", True), {"type": "http.disconnect"}]))
    assert len(consumed) == 2 and not invoked and not emitted
    report = metrics.snapshot()
    assert report["inflight"] == 0
    assert report["counters"]["completed"] == report["counters"]["incomplete"] == 1


@pytest.mark.parametrize("event", [
    request("bad"), request(b"{}", 0), {"type": "http.response.body"}, {}, "bad",
])
def test_malformed_request_frame_no_downstream(event):
    _, invoked, emitted = asyncio.run(_exercise([event]))
    assert not invoked and status(emitted) == 400


@pytest.mark.parametrize("response", [
    [], [start()], [body(b"{}")], [start(), start(), body(b"{}")],
    [start(length=b"1"), body(b"{}")], [start(length=b"2"), body(b"{", True)],
    [start(length=b"x"), body(b"{}")], [start(), body("bad")],
    [start(), body(b"{}"), body(b"forbidden")],
    [start(304), body(b"forbidden")], [start(204, b"0"), body()],
])
def test_malformed_response_never_leaks_partial_body(response):
    _, invoked, emitted = asyncio.run(_exercise([request()], response=response))
    assert invoked and status(emitted) == 500
    assert json.loads(emitted[1]["body"]) == {"detail": "internal service error"}
    assert dict(emitted[0]["headers"])[b"cache-control"] == b"private, no-store"


@pytest.mark.parametrize("method,response,expected,expected_body", [
    ("GET", [start(304, b"4"), body()], 304, b""),
    ("GET", [start(204), body()], 204, b""),
    ("HEAD", [start(length=b"2"), body(b"{}")], 200, b""),
    ("GET", [start(length=b"2"), body(b"{", True), body(b"}")], 200, b"{}"),
])
def test_valid_bodyless_and_multiframe_response(method, response, expected, expected_body):
    _, _, emitted = asyncio.run(_exercise([], method=method, response=response))
    assert status(emitted) == expected
    assert emitted[1]["body"] == expected_body


def test_transport_failure_release_and_metrics(monkeypatch):
    gate = threading.BoundedSemaphore(1)
    metrics = ProcessMetrics()
    monkeypatch.setattr(resilience, "_ADMISSION", gate)
    monkeypatch.setattr(resilience, "METRICS", metrics)
    _, _, emitted = asyncio.run(_exercise([request()], send_failure=True))
    assert status(emitted) == 200  # attempted transmission, not completion
    assert metrics.snapshot()["counters"]["incomplete"] == 1
    _, _, recovered = asyncio.run(_exercise([request()]))
    assert status(recovered) == 200
    assert metrics.snapshot()["inflight"] == 0
    assert metrics.snapshot()["counters"]["completed"] == 1


def test_real_fastapi_canonical_alias_and_etag():
    with TestClient(main.app) as client:
        ref = client.get("/runs?limit=1")
        alias = client.get("/api/runs?limit=1")
        assert ref.status_code == alias.status_code == 200
        assert ref.content == alias.content and ref.headers["etag"] == alias.headers["etag"]
        cached = client.get("/runs?limit=1", headers={"If-None-Match": ref.headers["etag"]})
        assert cached.status_code == 304 and cached.content == b""
        bad = client.post("/mine/operating-cost", content=b"{}", headers={"Content-Type": "text/plain"})
        assert bad.status_code == 415
        good = client.post("/mine/operating-cost", json={})
        assert good.status_code == 200


def test_response_frame_limit(monkeypatch):
    monkeypatch.setattr(resilience, "MAX_RESPONSE_FRAMES", 3)
    _, _, emitted = asyncio.run(_exercise([request()], response=[
        start(), body(b"", True), body(b"", True), body(b"{}"),
    ]))
    assert status(emitted) == 503
    assert json.loads(emitted[1]["body"]) == {"detail": "response exceeds service limit"}


def test_cancellation_after_admission_releases_gate(monkeypatch):
    gate = threading.BoundedSemaphore(1)
    metrics = ProcessMetrics()
    monkeypatch.setattr(resilience, "_ADMISSION", gate)
    monkeypatch.setattr(resilience, "METRICS", metrics)

    async def scenario():
        entered = asyncio.Event()
        emitted = []

        async def app(scope, receive, send):
            await receive()
            await send(start())
            entered.set()
            await asyncio.sleep(60)

        async def receive():
            return request()

        async def send(event):
            emitted.append(event)

        task = asyncio.create_task(resilience.ResilienceMiddleware(app)(
            {"type": "http", "method": "POST", "path": "/test"}, receive, send,
        ))
        await asyncio.wait_for(entered.wait(), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not emitted

    asyncio.run(scenario())
    assert metrics.snapshot()["counters"]["incomplete"] == 1
    assert gate.acquire(blocking=False)
    gate.release()
    assert metrics.snapshot()["inflight"] == 0
