"""Conditional request grammar, wire integrity and cache isolation witnesses."""
from __future__ import annotations

import asyncio
import hashlib

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, resilience

PAYLOAD = b'{"ok":true}'
DIGEST = hashlib.sha256(PAYLOAD).hexdigest().encode("ascii")
TAG = b'"' + DIGEST + b'"'
PUBLIC_HEADERS = [(b"etag",TAG),(b"x-quantai-representation-sha256",DIGEST),
                  (b"cache-control",b"public, no-cache")]


def test_entity_tag_grammar():
    assert resilience.conditional_tags([(b"if-none-match",b' , W/"a,b", "c",, ')]) == (b'"a,b"',b'"c"')
    assert resilience.conditional_tags([(b"if-none-match",b'"a"'),(b"If-None-Match",b'W/"b"')]) == (b'"a"',b'"b"')
    assert resilience.conditional_tags([(b"if-none-match",b" * ")]) == (b"*",)
    assert resilience.conditional_tags([(b"if-none-match",b", ,")]) == ()
    assert resilience.conditional_tags([(b"if-none-match",b'"a\\b"')]) == (b'"a\\b"',)


@pytest.mark.parametrize("condition",[
    b"W/*",b'*, "a"',b'"a" *',b'"a",*',b'W/"unclosed',b'"a b"',b'w/"a"',b'"a""b"',
    b'"a\x7f"', b'"'+b'a'*4096+b'"', b','*65,
])
def test_malformed_or_oversized_condition(condition):
    with pytest.raises(ValueError):
        resilience.conditional_tags([(b"if-none-match",condition)])


async def exercise(*,path="/runs",method="GET",request_headers=(),status=200,headers=(),data=PAYLOAD):
    invoked,emitted = [],[]
    async def app(scope,receive,send):
        invoked.append(True)
        await send({"type":"http.response.start","status":status,"headers":list(headers)})
        await send({"type":"http.response.body","body":data})
    async def receive():
        return {"type":"http.request","body":b"{}"}
    async def send(event):
        emitted.append(event)
    await resilience.ResilienceMiddleware(app)(
        {"type":"http","method":method,"path":path,"headers":list(request_headers)},receive,send)
    assert len(emitted) == 2
    return invoked, emitted[0]["status"], dict(emitted[0]["headers"]),emitted[1]["body"]


@pytest.mark.parametrize("headers",[
    [(b"if-none-match",b"W/*")],
    [(b"if-none-match",b'"a"'),(b"if-none-match",b"*")],
    [(b"x-bad",b"a\r\nb")],[(b"x bad",b"x")],
    [(b"x-many",b"a")]*129,[(b"x-big",b"a"*8193)],[(b"x-big",b"a"*8192)]*5,
])
def test_request_headers_reject_before_route(headers):
    invoked,status,out,_ = asyncio.run(exercise(request_headers=headers,headers=PUBLIC_HEADERS))
    assert not invoked and status == 400 and out[b"cache-control"] == b"private, no-store"


@pytest.mark.parametrize("kwargs",[
    {"headers":PUBLIC_HEADERS,"data":b'{"ok":false}'},
    {"headers":PUBLIC_HEADERS+[(b"etag",TAG)]},
    {"headers":PUBLIC_HEADERS+[(b"set-cookie",b"x=y")]},
    {"headers":[(b"etag",TAG),(b"cache-control",b"public, no-cache")]},
    {"headers":PUBLIC_HEADERS+[(b"x-injected",b"secret\r\nvalue")]},
    {"headers":PUBLIC_HEADERS+[(b"x-big",b"x"*8193)]},
    {"headers":PUBLIC_HEADERS,"path":"/health/live"},
    {"headers":PUBLIC_HEADERS,"status":304,"data":b""},
    {"headers":PUBLIC_HEADERS,"status":304,"data":b"","request_headers":[(b"if-none-match",b'"wrong"')]},
    {"headers":PUBLIC_HEADERS,"request_headers":[(b"if-none-match",TAG)]},
])
def test_invalid_public_response_no_partial_output(kwargs):
    invoked,status,out,data = asyncio.run(exercise(**kwargs))
    assert invoked and status == 500 and out[b"cache-control"] == b"private, no-store"
    assert b"etag" not in out and b"x-quantai-representation-sha256" not in out
    assert data == b'{"detail":"internal service error"}'


def test_valid_public_and_private_cache_transitions():
    _,status,h,data = asyncio.run(exercise(headers=PUBLIC_HEADERS))
    assert status == 200 and data == PAYLOAD and h[b"etag"] == TAG
    _,status,h,data = asyncio.run(exercise(status=304,data=b"",headers=PUBLIC_HEADERS,
                                            request_headers=[(b"if-none-match",b'"x,y", W/'+TAG)]))
    assert status == 304 and not data and h[b"etag"] == TAG
    _,status,h,data = asyncio.run(exercise(path="/health/live",headers=PUBLIC_HEADERS[:2]))
    assert status == 200 and data == PAYLOAD and h[b"cache-control"] == b"private, no-store"
    assert b"etag" not in h and b"x-quantai-representation-sha256" not in h


def test_actual_snapshot_exact_etags_and_repeated_fields():
    with TestClient(main.app) as client:
        ref = client.get("/runs?limit=2")
        assert ref.status_code == 200
        tag = ref.headers["etag"]
        assert tag == '"c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"'
        for headers in [
            [("If-None-Match",'W/'+tag)], [("If-None-Match",'*')],
            [("If-None-Match",'"a,b"'),("If-None-Match",tag)],
            [("If-None-Match",',,'+tag+',,')],
        ]:
            response = client.get("/api/runs?limit=2",headers=headers)
            assert response.status_code == 304 and response.content == b"" and response.headers["etag"] == tag
        assert client.get("/runs?limit=2",headers={"If-None-Match":'"a,b"'}).content == ref.content
        invalid = client.get("/runs?limit=2",headers={"If-None-Match":'*, '+tag})
        assert invalid.status_code == 400 and "etag" not in invalid.headers
        assert client.post("/mine/operating-cost",json={}).status_code == 200
        assert client.get("/health").status_code == 200


def test_snapshot_route_registry_matches_documented_cache_responses():
    schema = main.app.openapi()
    for method in ("get","post"):
        for route,ops in schema["paths"].items():
            if method not in ops:
                continue
            responses = ops[method]["responses"]
            assert resilience._snapshot_route(method.upper(),route) == ("304" in responses)

def test_local_mangum_conditional_transition():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        event = {
            "version":"2.0","routeKey":"GET /runs","rawPath":"/runs","rawQueryString":"limit=2",
            "headers":{"host":"localhost"},
            "requestContext":{"http":{"method":"GET","path":"/runs","sourceIp":"127.0.0.1"},
                              "domainName":"localhost"},
            "isBase64Encoded":False,
        }
        initial = main.handler(event,{})
        assert initial["statusCode"] == 200
        tag = initial["headers"]["etag"]
        event["headers"]["if-none-match"] = '"a,b", W/'+tag
        same = main.handler(event,{})
        assert same["statusCode"] == 304 and same["body"] == ""
        assert same["headers"]["etag"] == tag
        event["headers"]["if-none-match"] = 'W/*'
        malformed = main.handler(event,{})
        assert malformed["statusCode"] == 400 and "etag" not in malformed["headers"]
    finally:
        asyncio.set_event_loop(None)
        loop.close()
