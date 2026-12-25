"""Local ASGI request/response resilience for JSON-only research endpoints.

No external quota, identity, rate-limit or authentication service is implied.
The process-local admission cap avoids unbounded simultaneous calculations.
"""
from __future__ import annotations

import json
import logging
import math
import re
import threading
import uuid
from urllib.parse import parse_qsl

from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from quantai_api import __version__
from quantai_api.contract import CONTRACT_VERSION
from quantai_api.metrics import METRICS

MAX_REQUEST_BYTES = 16 * 1024
MAX_QUERY_BYTES = 4096
MAX_JSON_DEPTH = 16
MAX_JSON_NODES = 2048
MAX_JSON_STRING = 1024
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_CONCURRENT_POSTS = 4

logger = logging.getLogger(__name__)
_ADMISSION = threading.BoundedSemaphore(MAX_CONCURRENT_POSTS)


class ResponseLimitExceeded(RuntimeError):
    pass


class InvalidJSON(ValueError):
    def __init__(self, kind: str, message: str, loc: tuple = ("body",)) -> None:
        self.kind, self.message, self.loc = kind, message, loc
        super().__init__(message)


def _pairs(items: list[tuple]) -> dict:
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidJSON("duplicate_field", "duplicate JSON object field")
        result[key] = value
    return result


def _parse_int(token: str) -> int:
    if len(token.lstrip("-")) > 20:
        raise InvalidJSON("numeric_limit", "integer exceeds API numeric length limit")
    return int(token)


def safe_location(loc) -> list[str | int]:
    # Never echo arbitrary user-provided keys or path-like field labels.
    return [x if type(x) is int or isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", x)
            else "<field>" for x in loc]


def _strict_json(body: bytes) -> None:
    try:
        value = json.loads(body.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_int=_parse_int, parse_constant=float)
    except InvalidJSON:
        raise
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise InvalidJSON("invalid_json", "invalid UTF-8 JSON body") from exc
    if not isinstance(value, dict):
        raise InvalidJSON("object_required", "JSON request must be an object")
    stack = [(value, 0, ("body",))]
    count = 0
    while stack:
        current, depth, loc = stack.pop()
        count += 1
        if count > MAX_JSON_NODES or depth > MAX_JSON_DEPTH:
            raise InvalidJSON("structure_limit", "JSON structure exceeds API limits")
        if isinstance(current, dict):
            for key, item in current.items():
                if len(key) > MAX_JSON_STRING or any(0xD800 <= ord(c) <= 0xDFFF for c in key):
                    raise InvalidJSON("string_limit", "invalid or oversized JSON field")
                stack.append((item, depth + 1, (*loc, key)))
        elif isinstance(current, list):
            stack.extend((item, depth + 1, (*loc, i)) for i, item in enumerate(current))
        elif isinstance(current, str):
            if len(current) > MAX_JSON_STRING or any(0xD800 <= ord(c) <= 0xDFFF for c in current):
                raise InvalidJSON("string_limit", "invalid or oversized JSON string", tuple(safe_location(loc)))
        elif isinstance(current, float) and not math.isfinite(current):
            raise InvalidJSON("finite_number_required", "number must be finite", tuple(safe_location(loc)))


def _error_code(status: int) -> bytes:
    return {
        400: b"malformed_request", 404: b"resource_not_found", 409: b"incomparable_resource",
        413: b"request_too_large", 414: b"query_too_large", 415: b"unsupported_media_type",
        422: b"invalid_request", 429: b"capacity_busy", 500: b"internal_error", 503: b"service_unavailable",
    }.get(status, b"http_error")


class ResilienceMiddleware:
    """Bounded JSON, framing, in-process admissions and fail-closed response policy."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = scope.get("method")
        path = scope.get("path", "")
        # Server-generated only: never trust or retain inbound correlation IDs.
        request_id = uuid.uuid4().hex.encode("ascii")
        observed = path not in ("/metrics", "/api/metrics")
        started_ns = METRICS.begin() if observed else None
        consumed_bytes = 0
        sent_status = None
        sent_bytes = 0
        # All current responses are bounded, buffered HTTP representations.
        start: Message | None = None
        output = bytearray()
        done = False

        async def guarded_send(event: Message) -> None:
            nonlocal start, done, sent_status, sent_bytes
            if done:
                return
            if event["type"] == "http.response.start":
                start = event
                # Prevent an already oversized representation from escaping.
                length = next((v for k, v in event.get("headers", []) if k.lower() == b"content-length"), b"")
                if length.isdigit() and int(length) > MAX_RESPONSE_BYTES:
                    start = None
                    raise ResponseLimitExceeded("response exceeds configured limit")
                return
            if event["type"] != "http.response.body" or start is None:
                raise RuntimeError("unexpected response framing")
            chunk = event.get("body", b"")
            if len(chunk) > MAX_RESPONSE_BYTES - len(output):
                output.clear()
                start = None
                raise ResponseLimitExceeded("response exceeds configured limit")
            output.extend(chunk)
            if event.get("more_body", False):
                return
            status = start["status"]
            original = start.get("headers", [])
            allow_public = (method == "GET" and status in (200, 304)
                            and any(k.lower() == b"etag" for k, _ in original)
                            and any(k.lower() == b"cache-control" and v == b"public, no-cache" for k, v in original)
                            and path not in ("/health", "/api/health"))
            # Preserve explicit public snapshot validators; never share POSTs, errors,
            # health or accidental header-bearing private responses.
            headers = [(k, v) for k, v in original if k.lower() not in {
                b"cache-control", b"x-content-type-options", b"x-quantai-api-version", b"x-quantai-error-code",
                b"x-request-id", b"x-quantai-contract-version",
            }]
            headers.extend([
                (b"cache-control", b"public, no-cache" if allow_public else b"private, no-store"),
                (b"x-content-type-options", b"nosniff"),
                (b"x-quantai-api-version", __version__.encode("ascii")),
                (b"x-request-id", request_id),
                (b"x-quantai-contract-version", CONTRACT_VERSION.encode("ascii")),
            ])
            if status >= 400:
                headers.append((b"x-quantai-error-code", _error_code(status)))
            done = True
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": bytes(output), "more_body": False})
            sent_status, sent_bytes = status, len(output)

        async def reject(status: int, detail, headers=None):
            nonlocal start
            start = None
            output.clear()
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(scope, receive, guarded_send)

        acquired = False
        try:
            query = scope.get("query_string", b"")
            if len(query) > MAX_QUERY_BYTES:
                await reject(414, "query string too large")
                return
            if query:
                try:
                    if re.search(rb"%(?![0-9A-Fa-f]{2})", query):
                        raise ValueError("malformed query percent escape")
                    pairs = parse_qsl(query.decode("ascii"), keep_blank_values=True, max_num_fields=32, errors="strict")
                    if len({k for k, _ in pairs}) != len(pairs):
                        raise ValueError("duplicate query parameter")
                except (ValueError, UnicodeError):
                    await reject(400, "invalid or repeated query parameters")
                    return
            if method != "POST":
                await self.app(scope, receive, guarded_send)
                return
            headers = scope.get("headers", [])
            lengths = [v for k, v in headers if k.lower() == b"content-length"]
            if lengths:
                if len(lengths) != 1 or len(lengths[0]) > 20 or not lengths[0].isdigit():
                    await reject(400, "invalid content length")
                    return
                if int(lengths[0]) > MAX_REQUEST_BYTES:
                    await reject(413, "request body too large")
                    return
            body = bytearray()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                if event["type"] != "http.request":
                    await reject(400, "invalid request framing")
                    return
                chunk = event.get("body", b"")
                consumed_bytes += len(chunk)
                if len(chunk) > MAX_REQUEST_BYTES - len(body):
                    await reject(413, "request body too large")
                    return
                body.extend(chunk)
                if not event.get("more_body", False):
                    break
            if lengths and int(lengths[0]) != len(body):
                await reject(400, "content length does not match body")
                return
            if lengths and any(k.lower() == b"transfer-encoding" for k, _ in headers):
                await reject(400, "conflicting request framing")
                return
            types = [v for k, v in headers if k.lower() == b"content-type"]
            encodings = [v.lower().strip() for k, v in headers if k.lower() == b"content-encoding"]
            if encodings and encodings != [b"identity"]:
                await reject(415, "compressed or unknown request encoding is unsupported")
                return
            if types:
                if len(types) != 1:
                    await reject(415, "multiple content types are unsupported")
                    return
                mime, *parameters = types[0].lower().split(b";")
                mime = mime.strip()
                charsets = [p.split(b"=", 1)[1].strip().strip(b'"') for p in parameters
                            if b"=" in p and p.split(b"=", 1)[0].strip() == b"charset"]
                if charsets and charsets != [b"utf-8"]:
                    await reject(415, "request charset must be UTF-8")
                    return
                if mime != b"application/json" and not (mime.startswith(b"application/") and mime.endswith(b"+json")):
                    await reject(415, "request content type must be application/json")
                    return
            # Existing JSON clients without a declared Content-Type still work.
            try:
                _strict_json(bytes(body))
            except InvalidJSON as exc:
                await reject(422, [{"loc": list(exc.loc), "type": exc.kind, "msg": exc.message}])
                return
            if not types:
                # FastAPI versions differ on undeclared content types. The body
                # is already verified UTF-8 JSON; supply normalized metadata.
                scope = {**scope, "headers": [*headers, (b"content-type", b"application/json")]}
            if not _ADMISSION.acquire(blocking=False):
                await reject(429, "research request capacity busy", {"Retry-After": "1"})
                return
            acquired = True
            delivered = False

            async def replay() -> Message:
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            await self.app(scope, replay, guarded_send)
        except ResponseLimitExceeded:
            if done:
                raise
            await reject(503, "response exceeds service limit")
        except Exception as exc:
            if done:
                raise
            # Do not log raw exception strings, user inputs, local paths or artifacts.
            logger.error("API request failed before completion (%s), request_id=%s", type(exc).__name__, request_id.decode("ascii"))
            await reject(500, "internal service error")
        finally:
            if acquired:
                _ADMISSION.release()
            if started_ns is not None:
                METRICS.finish(start_ns=started_ns, method=method, status=sent_status,
                               request_bytes=consumed_bytes, response_bytes=sent_bytes)
