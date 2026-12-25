"""Public artifact release controls; no network or paid deployment."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("verify_public_artifacts", ROOT / "scripts" / "verify_public_artifacts.py")
assert SPEC and SPEC.loader
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


@pytest.fixture(scope="module")
def payloads():
    return GATE.inventory(GATE.ROOT)[0]


def test_m37_cross_file_catalogue_integrity(payloads):
    counts = GATE.check_catalogue(payloads)
    assert counts == {"runs": 288, "risk_sets": 3, "risk_results": 24}


@pytest.mark.parametrize("bad", [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":1e400}'])
def test_m37_invalid_json_is_not_releaseable(bad):
    with pytest.raises(ValueError):
        GATE.parse_json(bad)


@pytest.mark.parametrize("value", ["../else.json", "risk/../../x.json", "C:/secret.json", "x.csv", "/root.json", "risk\\x.json"])
def test_m37_unsafe_or_raw_artifact_paths_rejected(value):
    with pytest.raises(ValueError):
        GATE.safe_relative(value)


def test_m37_catalogue_identity_and_orphan_guard(payloads):
    altered = dict(payloads)
    ident = altered["index.json"]["runs"][0]["run_id"]
    key = f"runs/{ident}.json"
    altered[key] = copy.deepcopy(altered[key])
    altered[key]["config"]["seed"] += 1
    with pytest.raises(ValueError, match="identity mismatch"):
        GATE.check_catalogue(altered)
    altered = dict(payloads)
    altered["runs/not_indexed.json"] = {}
    with pytest.raises(ValueError, match="unregistered"):
        GATE.check_catalogue(altered)


def test_m37_detects_changed_summary_and_dates(payloads):
    altered = dict(payloads)
    ident = altered["index.json"]["runs"][0]["run_id"]
    key = f"runs/{ident}.json"
    altered[key] = copy.deepcopy(altered[key])
    altered[key]["metrics"]["net_sharpe"] += 1
    with pytest.raises(ValueError, match="summary mismatch"):
        GATE.check_catalogue(altered)
    altered[key] = copy.deepcopy(payloads[key])
    altered[key]["equity"]["dates"][1] = altered[key]["equity"]["dates"][0]
    with pytest.raises(ValueError, match="unique and increasing"):
        GATE.check_catalogue(altered)


def test_m38_receipt_matches_exact_public_bytes():
    expected = json.loads((ROOT / "reports" / "public_artifact_receipt.json").read_text(encoding="utf-8"))
    first = GATE.audit(GATE.ROOT)
    second = GATE.audit(GATE.ROOT)
    assert first == second == expected
    assert first["file_count"] == 323
    assert len(first["snapshot_sha256"]) == 64


def test_m38_byte_digest_changes_even_if_json_value_does_not(tmp_path):
    f = tmp_path / "index.json"
    f.write_text('{"a":1}', encoding="utf-8")
    parsed_a, receipt_a = GATE.inventory(tmp_path)
    f.write_text('{ "a": 1 }', encoding="utf-8")
    parsed_b, receipt_b = GATE.inventory(tmp_path)
    assert parsed_a == parsed_b
    assert receipt_a != receipt_b


def test_m39_ci_checks_receipt_and_requires_explicit_aws_opt_in():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    deploy = workflow["jobs"]["deploy"]
    assert "vars.QUANTAI_DEPLOY_ENABLED == 'true'" in deploy["if"]
    assert "vars.AWS_ROLE_ARN != ''" in deploy["if"]
    step = next(s for s in workflow["jobs"]["lint-and-test"]["steps"] if s.get("name") == "Public evidence byte and catalogue verification")
    assert "--verify-receipt reports/public_artifact_receipt.json" in step["run"]
    assert "lint-and-test" in deploy["needs"]
