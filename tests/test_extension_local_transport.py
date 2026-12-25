"""Exact local transport: inherited metadata cannot alter reviewed wire."""
from __future__ import annotations

import gzip
import hashlib
from contextlib import closing

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from quantai_api import main
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.local_transport import LocalTransportError, admit_local_client, send_local
from quantai_api.offline_client import ClientContractError, admit_contract, build_recipe, execute_local


def no_network(*args,**kwargs):
    pytest.fail("network transport must not execute")


@pytest.mark.parametrize("options",[
    {"headers":{"If-None-Match":'"'+"a"*64+'"'}},
    {"headers":{"x-unreviewed":"hidden"}},
    {"headers":{"Authorization":"Bearer hidden"}},
    {"base_url":"http://testserver/prefix"},
    {"base_url":"http://user:pass@testserver"},
    {"base_url":"http://testserver/?x=1"},
    {"base_url":"http://not-local.invalid"},
    {"root_path":"/alternate"},
])
def test_inherited_client_options_rejected(options,monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    with TestClient(FastAPI(),**options) as client:
        with pytest.raises(LocalTransportError):
            send_local(client,"GET","/runs",b"",{"Accept":"application/json"})


@pytest.mark.parametrize("kind",["params","hooks","cookies","mount","alternate_transport"])
def test_client_mutable_configuration_refused(kind,monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    seen = []
    with TestClient(FastAPI()) as client:
        def hook(*args):
            seen.append("hook")
        if kind=="params":
            client.params = {"limit":9}
        elif kind=="hooks":
            client.event_hooks = {"request":[hook],"response":[]}
        elif kind=="cookies":
            client.cookies.set("hidden","secret")
        elif kind=="mount":
            client._mounts[httpx._utils.URLPattern("http://testserver")] = httpx.MockTransport(no_network)
        else:
            monkeypatch.setattr(client,"_transport",httpx.MockTransport(no_network))
        with pytest.raises(LocalTransportError):
            admit_local_client(client)
        assert not seen


def test_subclass_not_admitted():
    class ModifiedClient(TestClient):
        pass
    with ModifiedClient(FastAPI()) as client:
        with pytest.raises(LocalTransportError):
            admit_local_client(client)


def test_exact_prepared_local_wire_and_identity_response(monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    witnessed = []
    async def app(scope,receive,send):
        request = await receive()
        witnessed.append((scope["raw_path"],scope["query_string"],dict(scope["headers"]),request["body"]))
        await send({"type":"http.response.start","status":200,"headers":[(b"content-type",b"application/json")]})
        await send({"type":"http.response.body","body":b'{"ok":true}'})
    with closing(TestClient(app)) as client:
        got = send_local(client,"GET","/runs?limit=%32",b"",{"Accept":"application/json"})
        assert got[:2] == (200,b'{"ok":true}')
        got = send_local(client,"POST","/mine/operating-cost",b'{"uptime":0.8}',{"Accept":"application/json","Content-Type":"application/json"})
        assert got[:2] == (200,b'{"ok":true}')
    assert witnessed[0][0] == b"/runs" and witnessed[0][1] == b"limit=%32"
    assert witnessed[1][0] == b"/mine/operating-cost" and witnessed[1][3] == b'{"uptime":0.8}'
    for _,_,headers,_ in witnessed:
        assert headers[b"accept-encoding"] == b"identity"
        assert b"user-agent" not in headers and b"cookie" not in headers


@pytest.mark.parametrize("headers,data",[
    ([(b"etag",b'"a"'),(b"etag",b'"a"')],b"{}"),
    ([(b"content-type",b"application/json"),(b"content-type",b"application/json")],b"{}"),
    ([(b"content-encoding",b"gzip")],gzip.compress(b"{}",mtime=0)),
    ([(b"set-cookie",b"private=hidden")],b"{}"),
    ([(b"content-length",b"100")],b"{}"),
    ([(b"content-length",b"99999999")],b"{}"),
    ([(b"x-test",b"a\r\nb")],b"{}"),
], ids=["duplicate-etag", "duplicate-content-type", "gzip", "cookie", "wrong-length", "oversized-length", "header-control"])
def test_invalid_raw_response_rejected_without_cookie_retention(headers,data,monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    async def app(scope,receive,send):
        await send({"type":"http.response.start","status":200,"headers":headers})
        await send({"type":"http.response.body","body":data})
    with closing(TestClient(app)) as client:
        with pytest.raises(LocalTransportError):
            send_local(client,"GET","/runs",b"",{"Accept":"application/json"})
        assert not client.cookies


def test_response_raw_size_and_conditional_body_limit(monkeypatch):
    from quantai_api import local_transport
    monkeypatch.setattr(local_transport,"MAX_RESPONSE_BYTES",8)
    async def app(scope,receive,send):
        await send({"type":"http.response.start","status":200,"headers":[]})
        await send({"type":"http.response.body","body":b"123456789"})
    with closing(TestClient(app)) as client:
        with pytest.raises(LocalTransportError,match="bound"):
            send_local(client,"GET","/runs",b"",{"Accept":"application/json"})


def test_actual_recipe_canonical_bytes_conditional_and_rejected_inherited_params(monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    contract = admit_contract(canonical_json(schema),inventory,expected_sha256=inventory["canonical_schema_sha256"])
    recipe = build_recipe(contract,"GET","/runs",query={"limit":2})
    with TestClient(main.app) as client:
        verified,body = execute_local(client,recipe)
        assert verified.status_code==200
        assert hashlib.sha256(body).hexdigest()=="c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"
        conditional = build_recipe(contract,"GET","/runs",query={"limit":2},if_none_match=verified.etag)
        unchanged,empty = execute_local(client,conditional)
        assert unchanged.status_code==304 and empty==b"" and unchanged.etag==verified.etag
        for route, settings, digest in (
            ("/runs", {"universe":"crypto","model":"ridge"},
             "a71aa54ba67e1d270e87b025b9c8ffd6b4a31115d7572b2f2fb9ec8fb873c6bf"),
            ("/mine/operating-cost", {"uptime":.8},
             "13832fbb4ad3fa1188eb98d48b62e3fd503e0e2f5795c8233c4e728cdf8fabf8"),
        ):
            outcome, raw = execute_local(client,build_recipe(contract,"POST",route,body=settings))
            assert outcome.status_code==200 and hashlib.sha256(raw).hexdigest()==digest
        client.params={"limit":1}
        with pytest.raises(ClientContractError):
            execute_local(client,recipe)


def test_redirect_is_not_followed(monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",no_network)
    calls = []
    async def app(scope,receive,send):
        calls.append(scope["path"])
        await send({"type":"http.response.start","status":302,"headers":[(b"location",b"https://outside.invalid/")]})
        await send({"type":"http.response.body","body":b""})
    with closing(TestClient(app)) as client:
        assert send_local(client,"GET","/runs",b"",{"Accept":"application/json"})[0] == 302
    assert calls == ["/runs"]
