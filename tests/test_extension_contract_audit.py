"""Static release contract compatibility audit and negative schema fixtures."""
from __future__ import annotations

import copy
import io
import json
import sys
from pathlib import Path

import pytest

from quantai_api import main, recipe_cli
from quantai_api.contract import canonical_json
from quantai_api.contract_audit import (
    MAX_AUDIT_ENVELOPE,
    audit_contracts,
    capture_release,
    parse_audit_input,
    snapshot_from_schema,
    validate_snapshot,
    verify_audit,
)
from quantai_api.offline_client import ClientContractError

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def schemas():
    original = copy.deepcopy(main.app.openapi())
    return original, copy.deepcopy(original)


def _pair(schemas):
    return snapshot_from_schema(schemas[0], "a"*40), snapshot_from_schema(schemas[1], "b"*40)


def _audit(schemas):
    return audit_contracts(*_pair(schemas))


def _codes(report, severity=None):
    return {row["code"] for row in report["findings"] if severity is None or row["severity"] == severity}


def _change_aliases(schema, path, method, modifier):
    for prefix in ("", "/api"):
        modifier(schema["paths"][prefix+path][method])


def test_identical_schema_receipt_and_verified_digest(schemas):
    prior, current = _pair(schemas)
    report = audit_contracts(prior, current)
    assert report["verdict"] == "no_normalized_operation_changes_detected"
    assert report["operation_counts"] == [30, 30]
    assert report["prior_schema_sha256"] == report["current_schema_sha256"]
    assert verify_audit(prior, current, report) == report
    assert report["response_metadata"]["current"]["untyped_success_schema_count"] > 0
    assert not report["response_metadata"]["current"]["runtime_metadata_verified"]
    with pytest.raises(ClientContractError):
        verify_audit(prior, current, report | {"audit_sha256": "f"*64})


def test_add_and_remove_operations(schemas):
    old, new = schemas
    for prefix in ("", "/api"):
        source = copy.deepcopy(new["paths"][prefix + "/health/live"]["get"])
        source["operationId"] = "added_alias" if prefix else "added_root"
        new["paths"][prefix + "/new"] = {"get": source}
        del new["paths"][prefix + "/readings"]
    report = _audit(schemas)
    assert "operation_added" in _codes(report, "compatible")
    assert "operation_removed" in _codes(report, "breaking")
    assert report["verdict"] == "breaking_changes_detected"


def test_required_optional_type_enum_and_numeric_changes(schemas):
    new = schemas[1]["components"]["schemas"]["RunRequest"]
    new["required"].append("seed")
    new["properties"]["new_optional"] = {"type": "string"}
    new["properties"]["universe"]["enum"] = ["crypto"]
    new["properties"]["cost_bps"]["minimum"] = 5
    new["properties"]["seed"]["type"] = "number"
    report = _audit(schemas)
    assert {"required_field_added", "enum_values_removed_or_restricted", "numeric_bound_changed"} <= _codes(report, "breaking")
    assert {"optional_property_added", "request_type_widened"} <= _codes(report, "compatible")


def test_compatible_additive_optional_and_enum_expansion(schemas):
    new = schemas[1]["components"]["schemas"]["RunRequest"]
    new["properties"]["new_optional"] = {"type": "integer"}
    new["properties"]["universe"]["enum"].append("new-market")
    report = _audit(schemas)
    assert report["verdict"] == "compatible_in_supported_static_checks"
    assert {"optional_property_added", "enum_values_added_or_unrestricted"} <= _codes(report, "compatible")


def test_narrow_type_remove_property_and_additional_properties(schemas):
    old = schemas[0]["components"]["schemas"]["RunRequest"]
    new = schemas[1]["components"]["schemas"]["RunRequest"]
    old["properties"]["seed"]["type"] = "number"
    del new["properties"]["cost_bps"]
    old["additionalProperties"] = True
    report = _audit(schemas)
    assert {"request_type_narrowed", "property_removed", "additional_properties_restricted"} <= _codes(report, "breaking")


def test_nested_union_bound_and_unknown_schema_keyword(schemas):
    new = schemas[1]["components"]["schemas"]["MineRequest"]["properties"]
    branch = next(x for x in new["subsidy"]["anyOf"] if x.get("type") == "number")
    branch["minimum"] = 2
    new["rig"]["pattern"] = "s21"
    report = _audit(schemas)
    assert "numeric_bound_changed" in _codes(report, "breaking")
    assert "unsupported_schema_keyword_changed" in _codes(report, "review")


def test_parameter_requiredness_and_alias_id(schemas):
    new = schemas[1]
    _change_aliases(new, "/runs", "get", lambda op: next(p for p in op["parameters"] if p["name"] == "limit").update(required=True))
    new["paths"]["/api/runs"]["get"]["operationId"] = "different_alias_id"
    report = _audit(schemas)
    assert {"parameter_requiredness_changed", "operation_id_changed"} <= _codes(report, "breaking")


def test_declared_response_metadata_and_provenance_schema_review(schemas):
    old, new = schemas
    for prefix in ("", "/api"):
        old["paths"][prefix+"/health"]["get"]["responses"]["200"]["headers"] = {
            "ETag": {"schema": {"type": "string"}},
        }
    new["components"]["schemas"]["HealthResponse"]["properties"]["provenance"] = {"type": "string"}
    report = _audit(schemas)
    assert "declared_response_header_removed" in _codes(report, "breaking")
    assert "declared_response_schema_or_provenance_changed" in _codes(report, "review")
    assert report["response_metadata"]["current"]["declared_provenance_property_count"] > report[
        "response_metadata"]["prior"]["declared_provenance_property_count"]
    assert "runtime" in report["scope"]


def test_version_change_requires_review(schemas):
    schemas[1]["info"]["version"] = "9.0.0"
    report = _audit(schemas)
    assert report["api_version_changed"]
    assert report["verdict"] == "manual_review_required"


@pytest.mark.parametrize("mutation", ["alias_missing", "alias_different", "duplicate_id", "missing_ref", "remote_ref", "version"])
def test_invalid_schema_negative_fixture(schemas, mutation):
    new = schemas[1]
    if mutation == "alias_missing":
        del new["paths"]["/api/health"]
    elif mutation == "alias_different":
        new["paths"]["/api/health"]["get"]["summary"] = "different"
    elif mutation == "duplicate_id":
        new["paths"]["/api/health"]["get"]["operationId"] = new["paths"]["/health"]["get"]["operationId"]
    elif mutation in ("missing_ref", "remote_ref"):
        ref = "#/components/schemas/Absent" if mutation == "missing_ref" else "https://invalid.example/x"
        _change_aliases(new, "/health", "get", lambda op: op["responses"]["200"]["content"]["application/json"]["schema"].update({"$ref": ref}))
    else:
        new["openapi"] = "3.0.0"
    with pytest.raises(ClientContractError):
        snapshot_from_schema(new, "b"*40)


@pytest.mark.parametrize("key,value", [("snapshot_sha256", "f"*64), ("inventory", {}), ("version", "old"),
                                       ("source_commit", "../bad")])
def test_snapshot_tamper_rejected(schemas, key, value):
    prior, _ = _pair(schemas)
    with pytest.raises(ClientContractError):
        validate_snapshot(prior | {key: value})


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'{"x":NaN}', b" " * (MAX_AUDIT_ENVELOPE + 1)])
def test_audit_input_is_bounded_and_strict(raw):
    with pytest.raises(ClientContractError):
        parse_audit_input(raw)


def test_capture_rejects_nonlocal_revision_syntax():
    with pytest.raises(ClientContractError):
        capture_release(ROOT, "https://invalid.example/repo")


def test_cli_static_audit_verify_workflow(schemas, monkeypatch, capsys):
    prior, current = _pair(schemas)
    def invoke(command, data):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json(data))))
        status = recipe_cli.main([command])
        captured = capsys.readouterr()
        return status, json.loads(captured.out) if captured.out else None
    status, report = invoke("audit-contracts", {"prior": prior, "current": current})
    assert status == 0 and report == audit_contracts(prior, current)
    status, verified = invoke("verify-contract-audit", {"prior": prior, "current": current, "report": report})
    assert status == 0 and verified == report
