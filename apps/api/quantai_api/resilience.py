"""Local ASGI request/response resilience for JSON-only research endpoints.

No external quota, identity, rate-limit or authentication service is implied.
The process-local admission cap avoids unbounded simultaneous calculations.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import threading
import uuid
from urllib.parse import parse_qsl, unquote_to_bytes

from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from quantai_api import __version__, schemas
from quantai_api.contract import CONTRACT_VERSION
from quantai_api.metrics import METRICS

MAX_REQUEST_BYTES = 16 * 1024
MAX_QUERY_BYTES = 4096
MAX_JSON_DEPTH = 16
MAX_JSON_NODES = 2048
MAX_JSON_STRING = 1024
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_CONCURRENT_POSTS = 4
MAX_REQUEST_FRAMES = 256
MAX_RESPONSE_FRAMES = 4096
BODY_READ_SECONDS = 15.0
MAX_HEADER_COUNT = 128
MAX_HEADER_BYTES = 32 * 1024
MAX_HEADER_VALUE_BYTES = 8 * 1024
MAX_CONDITIONAL_BYTES = 4096
MAX_CONDITIONAL_TOKENS = 64

logger = logging.getLogger(__name__)
_ADMISSION = threading.BoundedSemaphore(MAX_CONCURRENT_POSTS)


class InvalidResponse(RuntimeError):
    pass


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


# Only schema-declared labels may be reflected; free-form mapping keys never are.
_FIELDS = frozenset(
    field for model in vars(schemas).values()
    if isinstance(model, type) and issubclass(model, schemas.RequestModel)
    for field in model.model_fields
) | {"body", "query", "path", "header", "cookie", "limit", "offset", "left", "right", "run_id"}
_QUERY_KEYS = {
    "/runs": {"universe", "model", "splitter", "cost_bps", "seed", "offset", "limit"},
    "/runs/compare": {"left", "right"},
}
_GET_ONLY = {
    "/health", "/health/live", "/health/dependencies", "/metrics", "/contract", "/contract/schema",
    "/capabilities", "/evidence/provenance", "/portfolio/returns-sets", "/btcx/metrics", "/hypotheses", "/readings",
}
_POST_ONLY = {
    "/runs", "/portfolio/optimise", "/mine/simulate", "/portfolio/forecast", "/portfolio/forecast/bootstrap",
    "/portfolio/drawdowns", "/portfolio/forecast/export", "/mine/operating-cost", "/mine/sensitivity",
    "/portfolio/tail-compare", "/portfolio/coverage-stress", "/execution/capacity", "/mine/economics",
    "/mine/economics/compare", "/mine/economics/export",
}
_TOKEN = rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+"
_MEDIA = re.compile(rb"application/(" + _TOKEN + rb")")
_PARAMETER = re.compile(rb"(" + _TOKEN + rb')\s*=\s*(' + _TOKEN + rb'|"[ -!#-~]*")')
_UNRESERVED = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def safe_location(loc, *, extra=False) -> list[str | int]:
    result = []
    mapping_keys = 0
    for item in loc:
        if mapping_keys:
            result.append("<field>")
            mapping_keys -= 1
        elif type(item) is int:
            result.append(item)
        elif isinstance(item, str) and item in _FIELDS:
            result.append(item)
            mapping_keys = {"variants": 1, "shocks": 2}.get(item, 0)
        else:
            result.append("<field>")
    if extra and len(result) > 1:
        result[-1] = "<field>"
    return result


def _canonical_route(path: str) -> str:
    path = path[4:] if path.startswith("/api/") else path
    return path.rstrip("/") or "/"


_SNAPSHOT_ROUTES = {
    "/runs", "/runs/compare", "/contract", "/contract/schema", "/capabilities",
    "/evidence/provenance", "/portfolio/returns-sets", "/btcx/metrics", "/hypotheses", "/readings",
}
_STRONG_TAG = re.compile(rb'"[0-9a-f]{64}"')
_RESPONSE_SINGLETONS = {
    b"content-length", b"content-type", b"etag", b"cache-control",
    b"x-quantai-representation-sha256", b"x-quantai-api-version", b"x-quantai-contract-version",
    b"x-quantai-error-code", b"x-request-id", b"x-content-type-options", b"retry-after",
}


def _snapshot_route(method: str, path: str) -> bool:
    route = _canonical_route(path)
    return method == "GET" and (route in _SNAPSHOT_ROUTES or bool(re.fullmatch(r"/runs/[^/]+", route)))


def _validate_header_fields(headers) -> None:
    if not isinstance(headers, (list, tuple)) or len(headers) > MAX_HEADER_COUNT:
        raise ValueError("invalid header collection")
    total = 0
    for pair in headers:
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(value) is not bytes for value in pair)):
            raise ValueError("invalid header field")
        name, value = pair
        total += len(name) + len(value)
        if (len(name) > 128 or len(value) > MAX_HEADER_VALUE_BYTES or total > MAX_HEADER_BYTES
                or not re.fullmatch(_TOKEN, name)
                or any(ch < 32 and ch != 9 or ch == 127 for ch in value)):
            raise ValueError("invalid or oversized header field")


def conditional_tags(headers) -> tuple[bytes, ...]:
    """Bounded If-None-Match list. Weak tags compare by opaque value.

    Empty list elements are tolerated (bounded); a wildcard must stand alone.
    Commas inside quoted opaque tags are data, not separators. No implicit
    backslash escape processing is applied to entity-tag syntax.
    """
    fields = [value for name, value in headers if name.lower() == b"if-none-match"]
    if not fields:
        return ()
    combined = b",".join(fields)
    if len(combined) > MAX_CONDITIONAL_BYTES:
        raise ValueError("conditional header exceeds bound")
    if combined.strip(b" 	") == b"*":
        return (b"*",)
    tags = []
    pos = tokens = 0
    while pos < len(combined):
        while pos < len(combined) and combined[pos] in b" 	":
            pos += 1
        if pos == len(combined):
            break
        tokens += 1
        if tokens > MAX_CONDITIONAL_TOKENS:
            raise ValueError("conditional token count exceeds bound")
        if combined[pos] == 44:
            pos += 1
            continue
        if combined[pos:pos+2] == b"W/":
            pos += 2
        if pos >= len(combined) or combined[pos] != 34:
            raise ValueError("malformed conditional entity tag")
        end = combined.find(b'"', pos+1)
        if end < 0 or any(ch != 33 and not 35 <= ch <= 126 and ch < 128 for ch in combined[pos+1:end]):
            raise ValueError("invalid conditional opaque tag")
        tags.append(combined[pos:end+1])
        pos = end+1
        while pos < len(combined) and combined[pos] in b" 	":
            pos += 1
        if pos < len(combined):
            if combined[pos] != 44:
                raise ValueError("missing conditional list separator")
            pos += 1
    # Repeated empty list members are permitted, but a present all-empty
    # condition is inert; never treat it as a wildcard.
    return tuple(tags)


def _conditional_matches(tags: tuple[bytes, ...], etag: bytes) -> bool:
    return b"*" in tags or etag in tags


def _validate_query(query: bytes, method: str, path: str) -> None:
    if (re.search(rb"%(?![0-9A-Fa-f]{2})", query)
            or any(not field or b"=" not in field or field.startswith(b"=") for field in query.split(b"&"))):
        raise ValueError("invalid query form")
    pairs = parse_qsl(query.decode("ascii"), keep_blank_values=True, strict_parsing=True,
                      max_num_fields=32, errors="strict")
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("duplicate query parameter")
    if any(not k or any(ord(ch) < 32 or 127 <= ord(ch) <= 159 for ch in k + v) for k, v in pairs):
        raise ValueError("invalid query characters")
    route = _canonical_route(path)
    allowed = None
    if method == "GET":
        if route in _QUERY_KEYS:
            allowed = _QUERY_KEYS[route]
        elif route in _GET_ONLY or re.fullmatch(r"/runs/[^/]+", route):
            allowed = set()
    elif method == "POST" and route in _POST_ONLY:
        allowed = set()
    if allowed is not None and any(k not in allowed for k, _ in pairs):
        raise ValueError("unexpected query parameter")
    if method == "GET" and route == "/runs":
        for k, v in pairs:
            if k in {"offset", "limit"} and not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", v):
                raise InvalidJSON("int_parsing", "integer must use decimal notation", ("query", k))


def _validate_path(scope: Scope) -> None:
    path = scope.get("path", "")
    if (not isinstance(path, str) or any(ord(ch) < 32 or 127 <= ord(ch) <= 159 for ch in path)
            or "%" in path or "\\" in path or any(part in (".", "..") for part in path.split("/"))):
        raise ValueError("invalid path")
    raw = scope.get("raw_path")
    if raw is None:
        return  # ASGI adapters such as Mangum may omit raw_path.
    if (not isinstance(raw, bytes) or re.search(rb"%(?![0-9A-Fa-f]{2})", raw)
            or any(int(pair, 16) not in _UNRESERVED for pair in re.findall(rb"%([0-9A-Fa-f]{2})", raw))
            or unquote_to_bytes(raw).decode("utf-8") != path):
        raise ValueError("ambiguous encoded path")


def _validate_content_type(value: bytes) -> None:
    # JSON media parameters use a narrow token / balanced quoted syntax.
    # No charset ambiguity or invalid subtype characters; no escaped quoted values.
    if any(ch < 32 and ch != 9 or ch == 127 for ch in value):
        raise ValueError("invalid media characters")
    mime, *parameters = value.split(b";")
    match = _MEDIA.fullmatch(mime.strip().lower())
    if match is None:
        raise ValueError("invalid media type")
    subtype = match.group(1)
    if subtype != b"json" and not (subtype.endswith(b"+json") and len(subtype) > 5):
        raise ValueError("invalid media type")
    seen = set()
    for parameter in parameters:
        parsed = _PARAMETER.fullmatch(parameter.strip())
        if parsed is None:
            raise ValueError("invalid media parameter")
        key, val = parsed.groups()
        key = key.lower()
        if key in seen:
            raise ValueError("duplicate media parameter")
        seen.add(key)
        if key == b"charset" and val.lower() not in (b"utf-8", b'"utf-8"'):
            raise ValueError("invalid media charset")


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
        transport_started = False
        frame_count = 0
        admitted_tags = ()

        async def guarded_send(event: Message) -> None:
            nonlocal start, done, frame_count
            frame_count += 1
            if frame_count > MAX_RESPONSE_FRAMES:
                raise ResponseLimitExceeded("response exceeds configured frame limit")
            if done:
                raise InvalidResponse("unexpected frame after response completion")
            if event["type"] == "http.response.start":
                if start is not None or type(event.get("status")) is not int or not 200 <= event["status"] <= 599:
                    raise InvalidResponse("invalid response start")
                if event.get("trailers", False):
                    raise InvalidResponse("response trailers unsupported")
                headers = event.get("headers", [])
                try:
                    _validate_header_fields(headers)
                except ValueError:
                    raise InvalidResponse("invalid response headers") from None
                names = [name.lower() for name, _ in headers]
                if any(names.count(name) > 1 for name in _RESPONSE_SINGLETONS):
                    raise InvalidResponse("duplicate response integrity header")
                lengths = [v for k, v in headers if k.lower() == b"content-length"]
                if lengths and (len(lengths) != 1 or len(lengths[0]) > 20 or not lengths[0].isdigit()):
                    raise InvalidResponse("invalid response length")
                if lengths and int(lengths[0]) > MAX_RESPONSE_BYTES and method != "HEAD" and event["status"] != 304:
                    raise ResponseLimitExceeded("response exceeds configured limit")
                start = {**event, "headers": list(headers)}
                return
            if event["type"] != "http.response.body" or start is None:
                raise InvalidResponse("unexpected response framing")
            chunk = event.get("body", b"")
            more = event.get("more_body", False)
            if type(chunk) is not bytes or type(more) is not bool:
                raise InvalidResponse("invalid response body frame")
            if len(chunk) > MAX_RESPONSE_BYTES - len(output):
                raise ResponseLimitExceeded("response exceeds configured limit")
            output.extend(chunk)
            if more:
                return
            status = start["status"]
            length = next((v for k, v in start["headers"] if k.lower() == b"content-length"), None)
            if status in (204, 304):
                if output or (status == 204 and length is not None):
                    raise InvalidResponse("bodyless response has forbidden content")
            elif method != "HEAD" and length is not None and int(length) != len(output):
                raise InvalidResponse("response body length mismatch")
            elif method == "HEAD" and output and length is not None and int(length) != len(output):
                raise InvalidResponse("HEAD representation length mismatch")
            done = True

        # Delay transmission until a complete application return, so a late frame
        # or failure cannot turn a buffered success into a partially exposed response.
        async def flush() -> None:
            nonlocal transport_started, sent_status, sent_bytes
            if not done or start is None:
                raise InvalidResponse("application did not complete response")
            status = start["status"]
            original = start["headers"]
            metadata = {k.lower(): v for k, v in original}
            known_snapshot = _snapshot_route(method, path)
            allow_public = known_snapshot and status in (200, 304)
            if allow_public:
                etag = metadata.get(b"etag", b"")
                if (_STRONG_TAG.fullmatch(etag) is None or
                        metadata.get(b"x-quantai-representation-sha256") != etag[1:-1] or
                        metadata.get(b"cache-control") != b"public, no-cache" or
                        any(k in metadata for k in (b"set-cookie", b"authorization", b"www-authenticate"))):
                    raise InvalidResponse("invalid public snapshot metadata")
                if status == 200:
                    if hashlib.sha256(output).hexdigest().encode("ascii") != etag[1:-1]:
                        raise InvalidResponse("snapshot digest differs from response")
                    if _conditional_matches(admitted_tags, etag):
                        raise InvalidResponse("conditional match did not produce 304")
                elif output or not _conditional_matches(admitted_tags, etag):
                    raise InvalidResponse("304 without admitted matching condition")
            elif status in (200, 304) and metadata.get(b"cache-control") == b"public, no-cache":
                raise InvalidResponse("unexpected public cache route")
            headers = [(k, v) for k, v in original if k.lower() not in {
                b"cache-control", b"x-content-type-options", b"x-quantai-api-version", b"x-quantai-error-code",
                b"x-request-id", b"x-quantai-contract-version",
            }]
            if not allow_public:
                headers = [(k, v) for k, v in headers if k.lower() not in
                           {b"etag", b"x-quantai-representation-sha256"}]
            headers.extend([
                (b"cache-control", b"public, no-cache" if allow_public else b"private, no-store"),
                (b"x-content-type-options", b"nosniff"),
                (b"x-quantai-api-version", __version__.encode("ascii")),
                (b"x-request-id", request_id),
                (b"x-quantai-contract-version", CONTRACT_VERSION.encode("ascii")),
            ])
            if status >= 400:
                headers.append((b"x-quantai-error-code", _error_code(status)))
            transmitted = b"" if method == "HEAD" else bytes(output)
            # Once send is attempted, even an exception may mean the peer saw headers.
            transport_started = True
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": transmitted, "more_body": False})
            sent_status, sent_bytes = status, len(transmitted)

        async def reject(status: int, detail, headers=None):
            nonlocal start, done, frame_count
            start, done, frame_count = None, False, 0
            output.clear()
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(scope, receive, guarded_send)
            await flush()

        acquired = False
        try:
            try:
                _validate_path(scope)
            except (ValueError, UnicodeError):
                await reject(400, "invalid request path")
                return
            try:
                headers = scope.get("headers", [])
                _validate_header_fields(headers)
                if _snapshot_route(method, path):
                    admitted_tags = conditional_tags(headers)
            except ValueError:
                await reject(400, "invalid or oversized request headers")
                return
            query = scope.get("query_string", b"")
            if not isinstance(query, bytes):
                await reject(400, "invalid query parameters")
                return
            if len(query) > MAX_QUERY_BYTES:
                await reject(414, "query string too large")
                return
            if query:
                try:
                    _validate_query(query, method, path)
                except InvalidJSON as exc:
                    await reject(422, [{"loc": list(exc.loc), "type": exc.kind, "msg": exc.message}])
                    return
                except (ValueError, UnicodeError):
                    await reject(400, "invalid or repeated query parameters")
                    return
            if method != "POST":
                await self.app(scope, receive, guarded_send)
                await flush()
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
                try:
                    _validate_content_type(types[0])
                except ValueError:
                    await reject(415, "request content type must be valid UTF-8 JSON")
                    return
            body = bytearray()
            frames = 0
            # Local receive deadline only; no claim of upstream socket/worker timeouts.
            # 400 is the already declared malformed-request contract (not a new status).
            deadline = asyncio.get_running_loop().time() + BODY_READ_SECONDS
            while True:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    await reject(400, "request body read deadline exceeded")
                    return
                try:
                    event = await asyncio.wait_for(receive(), timeout=remaining)
                except TimeoutError:
                    await reject(400, "request body read deadline exceeded")
                    return
                if isinstance(event, dict) and event.get("type") == "http.disconnect":
                    return
                if not isinstance(event, dict) or event.get("type") != "http.request":
                    await reject(400, "invalid request framing")
                    return
                chunk, more = event.get("body", b""), event.get("more_body", False)
                if type(chunk) is not bytes or type(more) is not bool:
                    await reject(400, "invalid request framing")
                    return
                frames += 1
                consumed_bytes += len(chunk)
                if frames > MAX_REQUEST_FRAMES or len(chunk) > MAX_REQUEST_BYTES - len(body):
                    await reject(413, "request body too large")
                    return
                body.extend(chunk)
                if not more:
                    break
            if lengths and int(lengths[0]) != len(body):
                await reject(400, "content length does not match body")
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
            await flush()
        except ResponseLimitExceeded:
            if transport_started:
                raise
            await reject(503, "response exceeds service limit")
        except Exception as exc:
            if transport_started:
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
