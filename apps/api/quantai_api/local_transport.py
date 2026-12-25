"""Exact, bounded local TestClient transport for reviewed research requests.

The caller supplies trusted in-process ASGI app/code. Python introspection is
not a sandbox against a malicious process; unsupported client internals fail
closed instead of falling back to an HTTP network transport.
"""
from __future__ import annotations

import re

import httpx
from starlette import testclient as starlette_testclient
from starlette.testclient import TestClient

from quantai_api.resilience import (
    MAX_QUERY_BYTES,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    _validate_header_fields,
)


class LocalTransportError(ValueError):
    pass


_DEFAULT_HEADERS = {
    b"accept": b"*/*", b"connection": b"keep-alive", b"user-agent": b"testclient",
}
_FORBIDDEN_RESPONSE = {
    b"set-cookie", b"cookie", b"authorization", b"proxy-authorization",
    b"www-authenticate", b"proxy-authenticate",
}


def admit_local_client(client) -> None:
    """Strict default TestClient only; no user-provided transport configuration."""
    try:
        if type(client) is not TestClient:
            raise LocalTransportError("unsupported local client type")
        url = client.base_url
        if (url.scheme not in {"http","https"} or url.host not in {"testserver","localhost","127.0.0.1","::1"}
                or url.username or url.password or url.raw_path != b"/" or url.query or url.fragment
                or client.params or client.auth is not None or client.cookies or client.is_closed
                or any(client.event_hooks.values()) or client._mounts
                or type(client._transport) is not getattr(starlette_testclient, "_TestClientTransport", None)
                or client._transport.root_path):
            raise LocalTransportError("unsafe local client configuration")
        # The built-in default negotiation headers are not merged into our
        # request. Reject even harmless-looking additional inherited fields.
        seen = set()
        for name, value in client.headers.raw:
            name = name.lower()
            if name in seen:
                raise LocalTransportError("duplicate local client defaults")
            seen.add(name)
            if name == b"accept-encoding":
                codings = [coding.strip() for coding in value.lower().split(b",")]
                if not codings or any(coding not in {b"gzip",b"deflate",b"br",b"zstd",b"identity"} for coding in codings):
                    raise LocalTransportError("unexpected local client default encoding")
            elif name not in _DEFAULT_HEADERS or _DEFAULT_HEADERS[name] != value:
                raise LocalTransportError("unexpected local client default header")
    except (AttributeError, TypeError, ValueError) as exc:
        if isinstance(exc, LocalTransportError):
            raise
        raise LocalTransportError("unsupported local client configuration") from None


def _explicit_request(client, method: str, target: str, body: bytes, headers: dict) -> httpx.Request:
    if (method not in ("GET","POST") or not isinstance(target,str) or not target.startswith("/")
            or target.startswith("//") or "#" in target or not isinstance(body,bytes)
            or len(body) > MAX_REQUEST_BYTES or (method == "GET" and body)
            or not isinstance(headers,dict)):
        raise LocalTransportError("invalid reviewed local request")
    try:
        raw_target = target.encode("ascii")
        if len(raw_target) > MAX_QUERY_BYTES + 256:
            raise LocalTransportError("local target exceeds bound")
        values = {key.lower(): value for key,value in headers.items()}
        if (len(values) != len(headers) or set(values)-{"accept","content-type","if-none-match"}
                or values.get("accept") not in ("application/json","text/csv")
                or (method == "GET" and "content-type" in values)
                or (method == "POST" and (not body or values.get("content-type") not in
                    ("application/json","application/vnd.quantai+json") or "if-none-match" in values))
                or ("if-none-match" in values and not re.fullmatch(r'"[0-9a-f]{64}"',values["if-none-match"]))):
            raise LocalTransportError("unexpected reviewed request metadata")
        expected = values | {"accept-encoding":"identity"}
        url = client.base_url.copy_with(raw_path=raw_target)
        request = httpx.Request(method,url,headers=expected,content=body if method == "POST" else None)
        if (request.url.raw_path != raw_target or request.url.host != client.base_url.host
                or request.url.port != client.base_url.port or request.url.scheme != client.base_url.scheme
                or request.content != body or request.method != method):
            raise LocalTransportError("prepared local request differs from reviewed wire")
        _validate_header_fields(request.headers.raw)
        actual = dict(request.headers)
        expected["host"] = request.url.netloc.decode("ascii")
        if method == "POST":
            expected["content-length"] = str(len(body))
        if actual != expected:
            raise LocalTransportError("prepared local request headers differ from reviewed wire")
        return request
    except (UnicodeError, AttributeError, TypeError, ValueError, httpx.InvalidURL) as exc:
        if isinstance(exc,LocalTransportError):
            raise
        raise LocalTransportError("could not prepare exact local request") from None


def send_local(client, method: str, target: str, body: bytes, headers: dict) -> tuple[int, bytes, dict]:
    """One exact local request, bounded raw identity-encoded response, no redirects."""
    admit_local_client(client)
    request = _explicit_request(client,method,target,body,headers)
    response = None
    try:
        response = client.send(request,stream=True,auth=None,follow_redirects=False)
        raw_headers = response.headers.raw
        _validate_header_fields(raw_headers)
        names = [key.lower() for key,_ in raw_headers]
        if len(names)!=len(set(names)) or set(names)&_FORBIDDEN_RESPONSE:
            raise LocalTransportError("duplicate or credential-related response headers")
        response_headers = {key.decode("ascii").lower():value.decode("latin-1") for key,value in raw_headers}
        if response_headers.get("content-encoding","identity").lower() != "identity":
            raise LocalTransportError("nonidentity local response encoding")
        declared = response_headers.get("content-length")
        if declared is not None and (not declared.isascii() or not declared.isdigit()
                or len(declared)>20 or int(declared)>MAX_RESPONSE_BYTES):
            raise LocalTransportError("local response length exceeds bound")
        payload = bytearray()
        for chunk in response.iter_raw():
            if len(chunk)>MAX_RESPONSE_BYTES-len(payload):
                raise LocalTransportError("local response exceeds byte bound")
            payload.extend(chunk)
        if response.status_code == 304:
            if payload:
                raise LocalTransportError("conditional response has body bytes")
        elif declared is not None and int(declared)!=len(payload):
            raise LocalTransportError("local response framing mismatch")
        return response.status_code,bytes(payload),response_headers
    except (httpx.HTTPError, ValueError, UnicodeError) as exc:
        if isinstance(exc,LocalTransportError):
            raise
        raise LocalTransportError("local response transport rejected") from None
    finally:
        # Initial jar was required empty. Clear cookies introduced by a rejected
        # response even if HTTPX processed headers before our raw checks.
        try:
            if response is not None:
                response.close()
        finally:
            if client.cookies:
                client.cookies.clear()
