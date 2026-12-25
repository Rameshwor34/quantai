"""Schema-bound offline response consumer and route-specific compatibility review."""
from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import asdict, dataclass
from datetime import date

from pydantic import BaseModel, ValidationError

from quantai_api import response_contracts, schemas
from quantai_api.contract import canonical_json
from quantai_api.contract_audit import audit_contracts, validate_snapshot
from quantai_api.offline_client import (
    MAX_SCHEMA_BYTES,
    AdmittedContract,
    ClientContractError,
    RequestRecipe,
    VerifiedResponse,
    _execute_local_response,
    _parse_json,
    admit_contract,
    response_receipt,
    validate_response,
)
from quantai_api.recipe_document import import_document
from quantai_api.resilience import MAX_RESPONSE_BYTES

CONSUMER_VERSION = "quantai-declared-consumer-v1"
IMPACT_VERSION = "quantai-recipe-impact-v1"
_SCOPE = ("Declared known fields and headers checked locally; dynamic extensions, numerical correctness, "
          "real market performance, authenticity and deployment are not certified. "
          "Aggregate report retains no raw bodies, query settings or header values.")


def _sha(data: dict | bytes) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else canonical_json(data)).hexdigest()


@dataclass(frozen=True)
class HeaderRule:
    name: str
    required: bool
    const: str | None
    pattern: str | None


@dataclass(frozen=True)
class ResponseRule:
    method: str
    route: str
    status: int
    kind: str
    media_type: str | None
    model_names: tuple[str, ...]
    headers: tuple[HeaderRule, ...]


@dataclass(frozen=True)
class ConsumerContract:
    admitted: AdmittedContract
    rules: tuple[ResponseRule, ...]
    rules_sha256: str

    def rule(self, recipe: RequestRecipe, status: int) -> ResponseRule:
        if recipe.contract_sha256 != self.admitted.schema_sha256:
            raise ClientContractError("recipe contract differs from consumer contract")
        if recipe.operation_id != self.admitted.operation_id(recipe.method, recipe.route):
            raise ClientContractError("recipe operation differs from consumer contract")
        if self.rules_sha256 != _rules_digest(self.rules):
            raise ClientContractError("consumer rules changed after admission")
        for rule in self.rules:
            if (rule.method, rule.route, rule.status) == (recipe.method, recipe.route, status):
                return rule
        raise ClientContractError("response status not declared for this operation")


def _rules_digest(rules: tuple[ResponseRule, ...]) -> str:
    return _sha({"rules": [asdict(rule) for rule in rules]})


def _ref(value: dict, root: dict, family: str) -> tuple[str | None, dict]:
    if not isinstance(value, dict):
        raise ClientContractError("invalid response declaration")
    if "$ref" not in value:
        return None, value
    ref = value["$ref"]
    prefix = "#/components/" + family + "/"
    if (set(value) != {"$ref"} or not isinstance(ref, str) or not ref.startswith(prefix)
            or "/" in ref[len(prefix):]):
        raise ClientContractError("unsupported response reference")
    name = ref[len(prefix):]
    target = root["components"][family][name]
    if not isinstance(target, dict) or "$ref" in target:
        raise ClientContractError("unsupported response reference chain")
    return name, target


def _model(name: str) -> type[BaseModel]:
    model = getattr(response_contracts, name, None) or getattr(schemas, name, None)
    if not isinstance(model, type) or not issubclass(model, BaseModel):
        raise ClientContractError("unknown local response model")
    return model


def _schema_signature(value):
    # FastAPI's OpenAPI encoder emits numeric constraints as 0.0 where
    # Pydantic's standalone schema uses 0; these JSON Schema numbers are
    # mathematically identical. Do not equate booleans with integers.
    if isinstance(value, dict):
        return {k: _schema_signature(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_schema_signature(v) for v in value]
    if type(value) is float and value.is_integer():
        return int(value)
    return value


def _check_model(name: str, schema: dict) -> None:
    model = _model(name)
    generated = model.model_json_schema(ref_template="#/components/schemas/{model}", mode="serialization")
    definitions = generated.pop("$defs", {})
    # Require the entire named model and nested model definitions to match,
    # not merely a matching model name that could conceal a changed type.
    components = schema["components"]["schemas"]
    if canonical_json(_schema_signature(generated)) != canonical_json(_schema_signature(components[name])):
        raise ClientContractError("local model differs from admitted response schema")
    for key, value in definitions.items():
        if key not in components or canonical_json(_schema_signature(value)) != canonical_json(_schema_signature(components[key])):
            raise ClientContractError("nested local model differs from admitted response schema")


def admit_consumer(schema_bytes: bytes, inventory: dict, *, expected_sha256: str) -> ConsumerContract:
    admitted = admit_contract(schema_bytes, inventory, expected_sha256=expected_sha256)
    schema = _parse_json(schema_bytes, max_bytes=MAX_SCHEMA_BYTES)
    rules = []
    checked = set()
    try:
        for method, route, _ in admitted.operation_ids:
            operation = schema["paths"][route][method.lower()]
            for code, entry in sorted(operation["responses"].items()):
                if not re.fullmatch(r"[1-5][0-9]{2}", code):
                    raise ClientContractError("unsupported response status declaration")
                _, response = _ref(entry, schema, "responses")
                headers = []
                seen = set()
                for name, entry in sorted(response.get("headers", {}).items()):
                    lower = name.lower()
                    if lower in seen or not re.fullmatch(r"[a-z0-9-]{1,80}", lower):
                        raise ClientContractError("invalid declared response header")
                    seen.add(lower)
                    _, header = _ref(entry, schema, "headers")
                    shape = header.get("schema", {})
                    if shape.get("type") != "string" or not set(shape) <= {"type", "const", "pattern"}:
                        raise ClientContractError("unsupported response header schema")
                    required = header.get("required", False)
                    const, pattern = shape.get("const"), shape.get("pattern")
                    if (type(required) is not bool or const is not None and not isinstance(const, str)
                            or pattern is not None and (not isinstance(pattern, str) or len(pattern) > 128)):
                        raise ClientContractError("invalid response header schema")
                    # Only the bounded patterns already declared by the local
                    # API are supported; never evaluate arbitrary remote regex.
                    known = {h["schema"].get("pattern") for h in response_contracts.HEADER_COMPONENTS.values()}
                    if pattern not in known:
                        raise ClientContractError("unsupported response header pattern")
                    headers.append(HeaderRule(lower, required, const, pattern))
                content = response.get("content", {})
                names = ()
                media = None
                if not content and code == "304":
                    kind = "no_body"
                elif set(content) == {"text/csv"} and content["text/csv"].get("schema") == {"type": "string"}:
                    if route not in _CSV_FIELDS:
                        raise ClientContractError("unknown aggregate CSV contract")
                    kind, media = "aggregate_csv", "text/csv"
                elif set(content) == {"application/json"}:
                    media = "application/json"
                    shape = content[media].get("schema", {})
                    if shape == {}:
                        kind = "dynamic_json"
                    else:
                        choices = shape.get("anyOf", [shape])
                        names_list = []
                        for choice in choices:
                            name, _ = _ref(choice, schema, "schemas")
                            if name is None:
                                raise ClientContractError("unsupported typed response shape")
                            if name not in checked:
                                _check_model(name, schema)
                                checked.add(name)
                            names_list.append(name)
                        names = tuple(names_list)
                        kind = "typed_known_fields"
                else:
                    raise ClientContractError("unsupported response media declaration")
                rules.append(ResponseRule(method, route, int(code), kind, media, names, tuple(headers)))
    except (KeyError, TypeError, ValueError, AttributeError, RuntimeError, RecursionError):
        raise ClientContractError("consumer response schema admission failed") from None
    frozen = tuple(rules)
    return ConsumerContract(admitted, frozen, _rules_digest(frozen))


def consumer_inventory(consumer: ConsumerContract) -> dict:
    counts = {kind: sum(rule.kind == kind for rule in consumer.rules if rule.status == 200)
              for kind in ("typed_known_fields", "aggregate_csv", "dynamic_json", "no_body")}
    return {"version": CONSUMER_VERSION, "contract_sha256": consumer.admitted.schema_sha256,
            "rules_sha256": consumer.rules_sha256, "status_rule_count": len(consumer.rules),
            "success_counts": counts, "scope": _SCOPE}


_CSV_FIELDS = {
    "/portfolio/forecast/export": (
        "returns_set", "synthetic", "canonical_json_sha256", "n_assets", "window", "alpha",
        "evaluation_start", "evaluation_end", "n", "nominal_rate", "strict_hits", "ties", "strict_rate",
        "weak_rate", "mean_pinball", "mean_es_residual", "mean_upper_excess", "scope",
    ),
    "/mine/economics/export": (
        "version", "synthetic", "reward_matrix_sha256_f64le_c_order", "configuration_sha256",
        "start", "days", "paths", "seed", "initial_rate", "daily_log_sigma",
        "baseline_npv_mean_usd", "variant_npv_mean_usd", "paired_npv_delta_mean_usd",
        "paired_npv_delta_mc_se_usd", "baseline_payback_censored", "variant_payback_censored", "scope",
    ),
}
_CSV_FILENAME = {
    "/portfolio/forecast/export": "quantai-forecast-summary.csv",
    "/mine/economics/export": "quantai-economic-comparison.csv",
}
_TEXT = {"returns_set", "synthetic", "canonical_json_sha256", "evaluation_start", "evaluation_end",
         "scope", "version", "reward_matrix_sha256_f64le_c_order", "configuration_sha256", "start"}
_NULL_NUMERIC = {"paired_npv_delta_mc_se_usd", "baseline_payback_censored", "variant_payback_censored"}
_INTEGER = {"n_assets", "window", "n", "strict_hits", "ties", "days", "paths", "seed",
            "baseline_payback_censored", "variant_payback_censored"}
_NUM = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _check_csv(route: str, raw: bytes, headers: dict[str, str]) -> int:
    if headers.get("content-disposition") != 'attachment; filename="' + _CSV_FILENAME[route] + '"':
        raise ClientContractError("unexpected aggregate attachment name")
    try:
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8")), strict=True))
        fields = _CSV_FIELDS[route]
        if len(rows) != 2 or tuple(rows[0]) != fields or len(rows[1]) != len(fields):
            raise ClientContractError("aggregate CSV columns differ from admitted contract")
        for key, value in zip(fields, rows[1], strict=True):
            if len(value) > 1024 or any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ClientContractError("invalid aggregate CSV cell")
            if key in _TEXT:
                if not value or value[0] in "=+-@":
                    raise ClientContractError("unsafe aggregate CSV text")
                if key in ("start", "evaluation_start", "evaluation_end"):
                    if date.fromisoformat(value).isoformat() != value:
                        raise ClientContractError("invalid aggregate CSV date")
            else:
                if not value and key in _NULL_NUMERIC:
                    continue
                if not _NUM.fullmatch(value) or not math.isfinite(float(value)):
                    raise ClientContractError("invalid aggregate CSV numeric cell")
                if key in _INTEGER and not value.isdigit():
                    raise ClientContractError("invalid aggregate CSV count")
        return len(fields)
    except (csv.Error, UnicodeError, ValueError, OverflowError):
        raise ClientContractError("invalid aggregate CSV declared shape") from None


def _verify_rule(consumer: ConsumerContract, recipe: RequestRecipe, verified: VerifiedResponse,
                 headers: dict, body: bytes) -> dict:
    rule = consumer.rule(recipe, verified.status_code)
    h = {k.lower(): v for k, v in headers.items()}
    if len(h) > 64 or any(len(k) > 128 or len(v) > 2048 for k, v in h.items()):
        raise ClientContractError("response metadata exceeds consumer bounds")
    if set(h) & {"set-cookie", "cookie", "authorization", "proxy-authorization", "www-authenticate"}:
        raise ClientContractError("unexpected credential-related response metadata")
    checked = 0
    for item in rule.headers:
        value = h.get(item.name)
        if value is None:
            if item.required:
                raise ClientContractError("required declared response header missing")
            continue
        if item.const is not None and value != item.const or item.pattern is not None and not re.fullmatch(item.pattern, value):
            raise ClientContractError("declared response header validation failed")
        checked += 1
    if verified.status_code == 429 and ("retry-after" not in h or verified.retry_after_seconds is None):
        raise ClientContractError("bounded retry header required")
    matched = []
    columns = None
    if rule.kind == "no_body":
        if body:
            raise ClientContractError("declared bodyless response contains bytes")
    elif h.get("content-type", "").split(";", 1)[0] != rule.media_type:
        raise ClientContractError("response media type differs from declaration")
    elif rule.kind == "typed_known_fields":
        payload = _parse_json(body, max_bytes=MAX_RESPONSE_BYTES)
        for name in rule.model_names:
            try:
                _model(name).model_validate(payload, strict=True)
                matched.append(name)
            except ValidationError:
                continue
        if not matched:
            raise ClientContractError("response violates declared known fields")
    elif rule.kind == "aggregate_csv":
        columns = _check_csv(recipe.route, body, h)
    elif rule.kind != "dynamic_json":
        raise ClientContractError("unsupported response shape")
    report = {
        "version": CONSUMER_VERSION, "rules_sha256": consumer.rules_sha256,
        "receipt": response_receipt(recipe, verified), "evidence_level": rule.kind,
        "declared_models": list(rule.model_names), "matched_models": matched,
        "declared_media_type": rule.media_type, "declared_header_count": len(rule.headers),
        "validated_header_count": checked, "aggregate_csv_columns": columns,
        "scope": _SCOPE,
    }
    return report | {"consumer_report_sha256": _sha(report)}


def verify_declared_response(consumer: ConsumerContract, recipe: RequestRecipe, *,
                             status: int, headers: dict, body: bytes) -> dict:
    verified = validate_response(recipe, status=status, headers=headers, body=body)
    return _verify_rule(consumer, recipe, verified, headers, body)


def execute_local_declared(client, consumer: ConsumerContract, recipe: RequestRecipe) -> dict:
    # Reuse the exact credential-free ASGI-only transport and protocol verifier.
    consumer.rule(recipe, 200)  # fail before any transport if the pin or operation differs
    verified, body, headers = _execute_local_response(client, recipe)
    return _verify_rule(consumer, recipe, verified, headers, body)


def verify_consumer_report(consumer: ConsumerContract, document: dict, report: dict) -> dict:
    """Verify stored metadata integrity, not the absent original response bytes."""
    from quantai_api.result_document import validate_receipt

    if not isinstance(report, dict) or set(report) != {
        "version", "rules_sha256", "receipt", "evidence_level", "declared_models", "matched_models",
        "declared_media_type", "declared_header_count", "validated_header_count", "aggregate_csv_columns",
        "scope", "consumer_report_sha256",
    }:
        raise ClientContractError("invalid aggregate consumer report")
    recipe = validate_receipt(consumer.admitted, document, report["receipt"])
    rule = consumer.rule(recipe, report["receipt"]["status_code"])
    required = sum(rule_item.required for rule_item in rule.headers)
    checked = report["validated_header_count"]
    matched = report["matched_models"]
    expected_columns = len(_CSV_FIELDS[recipe.route]) if rule.kind == "aggregate_csv" else None
    if (report["version"] != CONSUMER_VERSION or report["rules_sha256"] != consumer.rules_sha256
            or report["scope"] != _SCOPE or report["evidence_level"] != rule.kind
            or report["declared_models"] != list(rule.model_names) or not isinstance(matched, list)
            or not all(isinstance(x, str) and x in rule.model_names for x in matched)
            or len(matched) != len(set(matched)) or bool(matched) != (rule.kind == "typed_known_fields")
            or report["declared_media_type"] != rule.media_type
            or type(report["declared_header_count"]) is not int or report["declared_header_count"] != len(rule.headers)
            or type(checked) is not int or not required <= checked <= len(rule.headers)
            or type(report["aggregate_csv_columns"]) is not type(expected_columns)
            or report["aggregate_csv_columns"] != expected_columns
            or report["consumer_report_sha256"] != _sha({k: v for k, v in report.items() if k != "consumer_report_sha256"})):
        raise ClientContractError("consumer report metadata or digest mismatch")
    return {"version": CONSUMER_VERSION, "consumer_report_sha256": report["consumer_report_sha256"],
            "metadata_integrity_verified": True, "raw_response_reverified": False,
            "scope": "Canonical metadata and recipe/provenance bindings verified; original bytes were not retained."}


def recipe_impact(prior: dict, current: dict, document: dict) -> dict:
    """Static route-specific impact only; never upgrades or executes a stale recipe."""
    old, new = validate_snapshot(prior), validate_snapshot(current)
    contract = admit_contract(canonical_json(old["schema"]), old["inventory"],
                              expected_sha256=old["inventory"]["canonical_schema_sha256"])
    recipe = import_document(contract, document)
    audit = audit_contracts(old, new)
    findings = [row for row in audit["findings"] if (row["path"], row["method"]) in {
        (recipe.route, recipe.method), ("", ""),
    }]
    severities = {row["severity"] for row in findings}
    changed = recipe.contract_sha256 != new["inventory"]["canonical_schema_sha256"]
    verdict = ("breaking_or_removed" if "breaking" in severities else "manual_review_required" if "review" in severities
               else "compatible_additive_static" if "compatible" in severities else "no_normalized_route_change")
    report = {
        "version": IMPACT_VERSION, "recipe_sha256": recipe.recipe_sha256, "method": recipe.method,
        "route_template": recipe.route, "prior_contract_sha256": recipe.contract_sha256,
        "current_contract_sha256": new["inventory"]["canonical_schema_sha256"],
        "static_audit_sha256": audit["audit_sha256"], "route_findings": findings,
        "verdict": verdict, "contract_pin_changed": changed, "old_recipe_reusable_without_rebuild": not changed,
        "explicit_rebuild_required": changed,
        "scope": "Static review only; never migrates, sends or executes a stale recipe. No guarantee of runtime compatibility.",
    }
    return report | {"impact_sha256": _sha(report)}
