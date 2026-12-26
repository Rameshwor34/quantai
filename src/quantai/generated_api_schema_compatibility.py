"""Bounded comparison of the frozen generated-only API v1 contract.

This is schema review, not runtime acceptance, deployment authority or generic OpenAPI.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import bounded_json, digest, pin, pinned_read, require

POLICY = "quantai-generated-api-schema-compatibility-v1"
BASELINE = "eef4e31838f47dea5ad5d6d14dc3d0092ab4a778fcc0d2582c0dad32385085af"
LIMIT = 32768
MAX_RECEIPT = 65536
NAMES = {"StrategyGeneratedRequest", "ForecastGeneratedRequest", "PortfolioGeneratedRequest",
         "FillGeneratedRequest", "GeneratedResponse", "GeneratedError"}
ROUTE = "/generated-validation/v1/run"
IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,79}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_./:-]{1,100}\Z")
PATTERNS = {r"^[0-9a-f]{64}$", r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"}
SEMANTIC = {"units", "family", "fixture_id", "schema_version", "scope", "native_status", "preflight_status",
            "basis", "clock", "holding_basis", "execution_scope", "cash_flow_scope", "mode",
            "actual_customer_data_used", "independent_validation_established", "public_deployment_authorized",
            "trade_authorized"}


class Unsupported(ValueError):
    """Contract falls outside the explicitly supported schema subset."""


def _check(condition):
    if not condition:
        raise Unsupported("unsupported or invalid generated schema semantics")


def _keys(obj, required, annotations=()):
    _check(type(obj) is dict and set(required) <= set(obj) <= set(required) | set(annotations))
    for name in set(annotations) & set(obj):
        _check(type(obj[name]) is str and len(obj[name]) <= 250)
    return obj


def _token(value):
    _check(type(value) is str and TOKEN.fullmatch(value) is not None)
    return value


def _ident(value):
    _check(type(value) is str and IDENT.fullmatch(value) is not None)
    return value


def _ref(value):
    _keys(value, {"$ref"})
    target = value["$ref"]
    _check(type(target) is str and target.startswith("#/components/schemas/"))
    name = target.removeprefix("#/components/schemas/")
    _check(name in NAMES)
    return name


def _scalar(value):
    _check(type(value) is dict and "type" in value and set(value) <= {
        "type", "const", "enum", "minLength", "maxLength", "minimum", "maximum", "pattern", "title", "description"})
    _keys(value, set(value) - {"title", "description"}, {"title", "description"})
    out = {key: val for key, val in value.items() if key not in {"title", "description"}}
    kind = out["type"]
    _check(type(kind) is str and kind in {"string", "integer", "boolean"})
    _check(not {"const", "enum"} <= set(out))
    if kind == "string":
        _check(not {"minimum", "maximum"} & set(out))
        if "pattern" in out:
            _check(type(out["pattern"]) is str and out["pattern"] in PATTERNS)
    elif kind == "integer":
        _check(not {"minLength", "maxLength", "pattern"} & set(out))
    else:
        _check(not {"minimum", "maximum", "minLength", "maxLength", "pattern"} & set(out))
    for key in {"minimum", "maximum", "minLength", "maxLength"} & set(out):
        v = out[key]
        _check(type(v) in {int, float} and abs(v) <= 10**7 and math.isfinite(v) and int(v) == v)
        _check("Length" not in key or v >= 0)
        out[key] = int(v)
    for low, high in (("minimum", "maximum"), ("minLength", "maxLength")):
        if low in out and high in out:
            _check(out[low] <= out[high])
    def literal(x):
        if kind == "string":
            return _token(x)
        if kind == "integer":
            _check(type(x) is int and abs(x) <= 10**7)
        else:
            _check(type(x) is bool)
        return x
    if "const" in out:
        out["const"] = literal(out["const"])
    if "enum" in out:
        values = out["enum"]
        _check(type(values) is list and 1 <= len(values) <= 32)
        vals = [literal(x) for x in values]
        _check(len(set(vals)) == len(vals))
        out["enum"] = sorted(vals)
    # Do not infer interactions of regex, enumeration, and numeric constraints.
    _check(not ({"const", "enum"} & set(out) and
               {"pattern", "minLength", "maxLength", "minimum", "maximum"} & set(out)))
    return out


def _object(value):
    _keys(value, {"type", "additionalProperties", "required", "properties"}, {"title", "description"})
    _check(value["type"] == "object" and type(value["additionalProperties"]) is bool)
    props, req = value["properties"], value["required"]
    _check(type(props) is dict and 1 <= len(props) <= 64 and type(req) is list and len(req) <= 64)
    names = [_ident(x) for x in req]
    _check(len(set(names)) == len(names) and set(names) <= set(props))
    return {"closed": not value["additionalProperties"], "required": sorted(names),
            "properties": {_ident(k): _scalar(v) for k, v in props.items()}}


def _media(value):
    _keys(value, {"application/json"})
    return _keys(value["application/json"], {"schema"})["schema"]


def _normalize(raw):
    doc = bounded_json(raw)
    _keys(doc, {"openapi", "info", "components", "paths"})
    _check(doc["openapi"] == "3.1.0")
    info = _keys(doc["info"], {"title", "version"}, {"description"})
    _check(type(info["title"]) is str and len(info["title"]) <= 250)
    version = _token(info["version"])
    schemas = _keys(doc["components"], {"schemas"})["schemas"]
    _check(type(schemas) is dict and set(schemas) == NAMES)
    paths = doc["paths"]
    _check(type(paths) is dict and len(paths) == 1)
    route, ops = next(iter(paths.items()))
    _check(type(route) is str and len(route) <= 100 and route.startswith("/"))
    _check(type(ops) is dict and set(ops) == {"post"})
    post = _keys(ops["post"], {"operationId", "requestBody", "responses"}, {"summary", "description"})
    body = _keys(post["requestBody"], {"required", "content"}, {"description"})
    _check(type(body["required"]) is bool)
    req = _keys(_media(body["content"]), {"discriminator", "oneOf"}, {"title", "description"})
    dis = _keys(req["discriminator"], {"mapping", "propertyName"})
    mapping = dis["mapping"]
    _check(type(mapping) is dict and 1 <= len(mapping) <= 8)
    mapping = {_token(k): _ref({"$ref": v}) for k, v in mapping.items()}
    refs = req["oneOf"]
    _check(type(refs) is list and 1 <= len(refs) <= 8)
    refs = [_ref(item) for item in refs]
    _check(len(set(refs)) == len(refs) and set(refs) == set(mapping.values())
           and len(set(mapping.values())) == len(mapping))
    responses = post["responses"]
    _check(type(responses) is dict and 1 <= len(responses) <= 16)
    response_map = {}
    for status, response in responses.items():
        _check(type(status) is str and re.fullmatch(r"[1-5][0-9]{2}", status) is not None)
        _keys(response, {"description", "content"})
        _check(type(response["description"]) is str and len(response["description"]) <= 250)
        response_map[status] = _ref(_media(response["content"]))
    return {"version": version, "route": route, "operation": _ident(post["operationId"]),
            "required_body": body["required"], "discriminator": _ident(dis["propertyName"]),
            "mapping": mapping, "request_refs": sorted(refs), "responses": response_map,
            "schemas": {name: _object(schema) for name, schema in schemas.items()}}


def _bounded(raw, expected):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT and digest(raw) == pin(expected),
            "bounded independently pinned schema required")
    return raw


def _direction(old, new, request):
    """Subset hints only for unchanged scalar types; unknown regex never inferred."""
    if old == new:
        return "unchanged"
    if old["type"] != new["type"]:
        return "breaking"
    if old.get("pattern") != new.get("pattern"):
        return "unknown"
    if {"const", "enum"} & (set(old) | set(new)):
        if not ({"const", "enum"} & set(old) and {"const", "enum"} & set(new)):
            return "unknown"
        before = {old["const"]} if "const" in old else set(old["enum"])
        after = {new["const"]} if "const" in new else set(new["enum"])
        return "compatible_direction" if (before <= after if request else after <= before) else "breaking"
    wider = all(new.get(k, fallback) <= old.get(k, fallback) for k, fallback in
                (("minimum", -math.inf), ("minLength", 0))) and all(
        new.get(k, math.inf) >= old.get(k, math.inf) for k in ("maximum", "maxLength"))
    narrower = all(old.get(k, fallback) <= new.get(k, fallback) for k, fallback in
                   (("minimum", -math.inf), ("minLength", 0))) and all(
        old.get(k, math.inf) >= new.get(k, math.inf) for k in ("maximum", "maxLength"))
    return "compatible_direction" if (wider if request else narrower) else "breaking"


def review(old_raw: bytes, old_pin: str, new_raw: bytes, new_pin: str) -> bytes:
    _bounded(old_raw, old_pin)
    _bounded(new_raw, new_pin)
    require(old_pin == BASELINE, "policy v1 requires frozen reviewed baseline")
    old = _normalize(old_raw)
    changes = []
    def note(category, locus, direction):
        changes.append({"category": category, "locus": locus, "direction": direction})
    try:
        new = _normalize(new_raw)
    except (Unsupported, ValueError, TypeError, OverflowError, RecursionError):
        new = None
        note("unsupported_schema_semantics", "contract", "unknown")
    if new is not None:
        for field in ("version", "route", "operation", "required_body", "discriminator", "mapping", "request_refs"):
            if old[field] != new[field]:
                note("identity_or_request_routing_changed", field, "breaking")
        if old["responses"] != new["responses"]:
            note("http_status_or_response_binding_changed", "responses", "breaking")
        for name in sorted(NAMES):
            a, b = old["schemas"][name], new["schemas"][name]
            request = name.endswith("Request")
            if a["closed"] != b["closed"]:
                note("unknown_object_width_changed", name, "unknown")
            required_a, required_b = set(a["required"]), set(b["required"])
            props_a, props_b = a["properties"], b["properties"]
            for field in sorted(set(props_a) | set(props_b)):
                locus = name+"."+field if field in props_a else name+".new_field"
                if field not in props_a:
                    note("property_added", locus, "breaking" if not request or field in required_b else "unknown")
                    continue
                if field not in props_b:
                    note("property_removed", locus, "breaking")
                    continue
                if (field in required_a) != (field in required_b):
                    compatible = field not in required_b if request else field in required_b
                    note("requiredness_changed", locus, "compatible_direction" if compatible else "breaking")
                    if field in SEMANTIC:
                        note("fixed_declaration_or_status_changed", locus, "breaking")
                if props_a[field] != props_b[field]:
                    direction = _direction(props_a[field], props_b[field], request)
                    if field in SEMANTIC:
                        note("fixed_declaration_or_status_changed", locus, "breaking")
                    else:
                        note("scalar_constraint_changed", locus, direction)
    kinds = {c["direction"] for c in changes}
    status = ("breaking_change" if "breaking" in kinds else "unknown_review_required" if "unknown" in kinds
              else "directional_schema_change_review_required" if changes else "normalized_schema_equal")
    result = {"schema": POLICY, "baseline_sha256": old_pin, "candidate_sha256": new_pin,
              "status": status, "exact_bytes_equal": old_raw == new_raw,
              "normalized_schema_equal": new is not None and old == new,
              "changes": changes, "runtime_acceptance_established": False,
              "existing_exact_pin_client_acceptance_established": False,
              "generic_openapi_compatibility_established": False, "deployment_authorized": False}
    raw = canonical(result)
    require(len(raw) <= MAX_RECEIPT, "review exceeds limit")
    return raw


def review_paths(old: Path, old_pin: str, new: Path, new_pin: str) -> bytes:
    return review(pinned_read(old, old_pin, LIMIT), old_pin, pinned_read(new, new_pin, LIMIT), new_pin)


def persist(path: Path, raw: bytes):
    path = _checked_local_path(path, exists=False)
    write_receipt(path, raw)
