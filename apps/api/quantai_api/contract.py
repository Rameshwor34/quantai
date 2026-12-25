"""Versioned, deterministic OpenAPI contract inspection."""
from __future__ import annotations

import hashlib
import json
import re

from fastapi.routing import APIRoute

CONTRACT_VERSION = "openapi-inventory-v1"
HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "options", "trace"})


class ContractError(RuntimeError):
    """The generated local API schema does not meet the contract invariants."""


def canonical_json(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def stable_operation_id(route: APIRoute) -> str:
    """Preserve FastAPI's historical single-method IDs without set-order ambiguity."""
    methods = sorted(route.methods or ())
    if len(methods) != 1:
        raise ContractError("API routes must declare exactly one method")
    prefix = re.sub(r"\W", "_", route.name + route.path_format)
    return prefix + "_" + methods[0].lower()


def _validate_refs(node, root: dict) -> None:
    stack = [node]
    while stack:
        entry = stack.pop()
        if isinstance(entry, dict):
            if "$ref" in entry:
                ref = entry["$ref"]
                if not isinstance(ref, str) or not ref.startswith("#/"):
                    raise ContractError("nonlocal OpenAPI reference")
                target = root
                try:
                    for token in ref[2:].split("/"):
                        target = target[token.replace("~1", "/").replace("~0", "~")]
                except (KeyError, TypeError) as exc:
                    raise ContractError("unresolved OpenAPI reference") from exc
            stack.extend(entry.values())
        elif isinstance(entry, list):
            stack.extend(entry)


def _operations(schema: dict) -> dict:
    paths = schema.get("paths")
    if not isinstance(paths, dict):
        raise ContractError("OpenAPI paths missing")
    operations = {}
    ids = set()
    for path, methods in paths.items():
        for method, operation in methods.items():
            if method not in HTTP_METHODS:
                continue
            identity = operation.get("operationId")
            if not isinstance(identity, str) or not identity or identity in ids:
                raise ContractError("operation IDs missing or duplicated")
            ids.add(identity)
            operations[path, method] = operation
    return operations


def contract_inventory(schema: dict) -> dict:
    _validate_refs(schema, schema)
    operations = _operations(schema)
    rows = []
    for (path, method), operation in sorted(operations.items()):
        if path.startswith("/api/"):
            if (path[4:], method) not in operations:
                raise ContractError("orphan prefixed operation")
            continue
        alias = "/api" + path
        other = operations.get((alias, method))
        if other is None:
            raise ContractError("missing prefixed operation")
        if {k: v for k, v in operation.items() if k != "operationId"} != {
            k: v for k, v in other.items() if k != "operationId"
        }:
            raise ContractError("prefixed operation has a different contract")
        rows.append({
            "method": method.upper(), "path": path, "alias": alias,
            "operation_id": operation["operationId"], "alias_operation_id": other["operationId"],
            "request_schema_declared": bool(operation.get("requestBody")),
            "operation_sha256": hashlib.sha256(canonical_json({
                k: v for k, v in operation.items() if k != "operationId"
            })).hexdigest(),
        })
    if len(operations) != 2 * len(rows):
        raise ContractError("unexpected operation cardinality")
    return {
        "contract_version": CONTRACT_VERSION, "api_version": schema["info"]["version"],
        "openapi_version": schema["openapi"], "canonical_schema_sha256": hashlib.sha256(canonical_json(schema)).hexdigest(),
        "operation_count": len(operations), "canonical_operation_count": len(rows), "operations": rows,
        "schema_endpoint": "/contract/schema",
        "scope": "Local OpenAPI inventory; alias parity and local references checked. "
                 "Untyped response bodies are not a full response validation guarantee.",
    }
