"""Aggregate result documents: independent bindings, lineage and metadata-only comparisons."""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main, recipe_cli
from quantai_api.contract import canonical_json
from quantai_api.offline_client import ClientContractError, execute_local, response_receipt
from quantai_api.recipe_document import conditional_document, draft_document, import_document, local_contract
from quantai_api.result_document import (
    MAX_RESULT_ENVELOPE_BYTES,
    aggregate_result,
    compare_results,
    parse_result_envelope,
    proof_bundle,
    validate_receipt,
    verify_proof_bundle,
    verify_result,
)

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "apps/web/public/data"
LAUNCHER = ROOT / "apps/api/research_recipe.py"


@pytest.fixture(scope="module")
def contract():
    return local_contract()


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


def _receipt(client, contract, doc):
    recipe = import_document(contract, doc)
    verified, _ = execute_local(client, recipe)
    return response_receipt(recipe, verified)


def _entry(client, contract, spec):
    doc = draft_document(contract, spec)
    receipt = _receipt(client, contract, doc)
    return {"document": doc, "result": aggregate_result(contract, doc, receipt)}


@pytest.fixture
def forecast(client, contract):
    return _entry(client, contract, {"method": "POST", "route": "/portfolio/forecast",
                                    "body": {"returns_set": "multi_asset", "window": 80}})


def test_result_independent_binding_and_no_raw_settings(contract, forecast):
    result = forecast["result"]
    assert verify_result(contract, forecast["document"], result) == result
    assert result["receipt"]["provenance"]["synthetic_panel_sha256"] == main.WebStore(PUBLIC).synthetic_panel("multi_asset")[1]
    assert result["effective_representation"]["bytes"] == result["receipt"]["response_bytes"]
    assert "multi_asset" not in json.dumps(result)
    assert "scores" not in json.dumps(result)
    assert "do not prove" in result["scope"]


@pytest.mark.parametrize("key,value", [
    ("version", "old"), ("api_version", "99"), ("contract_version", "old"), ("contract_sha256", "0"*64),
    ("recipe_sha256", "0"*64), ("method", "GET"), ("route_template", "/runs"),
    ("operation_id", "other"), ("request_body_sha256", "0"*64), ("request_body_bytes", True),
    ("status_code", True), ("response_bytes", -1), ("response_sha256", "bad"),
    ("request_id", "bad"), ("etag", '"' + "0"*64 + '"'), ("provenance", {}),
    ("scope", "secret"),
])
def test_receipt_schema_or_provenance_tampering_rejected(contract, forecast, key, value):
    receipt = forecast["result"]["receipt"] | {key: value}
    with pytest.raises(ClientContractError):
        validate_receipt(contract, forecast["document"], receipt)


@pytest.mark.parametrize("key,value", [
    ("version", "old"), ("result_sha256", "f"*64), ("receipt_sha256", "f"*64),
    ("review_sha256", "f"*64), ("semantic_recipe_sha256", "f"*64), ("lineage", {}),
    ("effective_representation", {"sha256": "0"*64, "bytes": 10}), ("raw", "unexpected"),
])
def test_result_digest_and_metadata_tampering_rejected(contract, forecast, key, value):
    result = forecast["result"] | {key: value}
    with pytest.raises(ClientContractError):
        verify_result(contract, forecast["document"], result)


def test_recomputes_hypothetical_reward_witness_pin(client, contract):
    entry = _entry(client, contract, {
        "method": "POST", "route": "/mine/economics/compare",
        "body": {"witness": {"start": "2028-02-28", "days": 3, "paths": 8},
                 "baseline": {"tariff": [{"effective": "2028-02-28", "usd_kwh": 0.1}]},
                 "variant": {"tariff": [{"effective": "2028-02-28", "usd_kwh": 0.2}]}},
    })
    assert verify_result(contract, entry["document"], entry["result"]) == entry["result"]
    receipt = copy.deepcopy(entry["result"]["receipt"])
    receipt["provenance"]["declared_reward_matrix_sha256"] = "0"*64
    with pytest.raises(ClientContractError):
        validate_receipt(contract, entry["document"], receipt)


def _conditional(client, contract):
    prior = _entry(client, contract, {"method": "GET", "route": "/runs", "query": {"limit": 2}})
    doc = conditional_document(contract, prior["document"], prior["result"]["receipt"])
    receipt = _receipt(client, contract, doc)
    assert receipt["status_code"] == 304
    result = aggregate_result(contract, doc, receipt, parent_document=prior["document"], parent_result=prior["result"])
    return prior, {"document": doc, "result": result, "parent_document": prior["document"], "parent_result": prior["result"]}


def test_actual_304_lineage_and_representation_bytes(client, contract):
    prior, current = _conditional(client, contract)
    report = compare_results(contract, prior, current)
    assert report["status_codes"] == [200, 304]
    assert report["representation_digest_match"] is True
    assert report["representation_byte_delta_right_minus_left"] == 0
    assert report["transmitted_bytes"] == [prior["result"]["receipt"]["response_bytes"], 0]
    assert report["numeric_outcome_comparison_available"] is False
    assert current["result"]["effective_representation"]["source"] == "prior_200_receipt"
    assert report == compare_results(contract, prior, current)


@pytest.mark.parametrize("mutation", ["missing_parent", "wrong_recipe", "parent_hash", "request_id", "body304", "etag"])
def test_conditional_lineage_tampering_rejected(client, contract, mutation):
    prior, current = _conditional(client, contract)
    receipt = copy.deepcopy(current["result"]["receipt"])
    pdoc, presult = prior["document"], copy.deepcopy(prior["result"])
    if mutation == "missing_parent":
        pdoc = presult = None
    elif mutation == "wrong_recipe":
        pdoc = draft_document(contract, {"method": "GET", "route": "/runs", "query": {"limit": 3}})
    elif mutation == "parent_hash":
        presult["result_sha256"] = "0"*64
    elif mutation == "request_id":
        receipt["request_id"] = prior["result"]["receipt"]["request_id"]
    elif mutation == "body304":
        receipt["response_bytes"] = 1
    elif mutation == "etag":
        receipt["etag"] = '"' + "0"*64 + '"'
    with pytest.raises(ClientContractError):
        aggregate_result(contract, current["document"], receipt, parent_document=pdoc, parent_result=presult)


def test_compare_same_recipe_and_reject_incompatible(client, contract, forecast):
    other = _entry(client, contract, {"method": "POST", "route": "/portfolio/forecast",
                                      "body": {"returns_set": "multi_asset", "window": 80}})
    comparison = compare_results(contract, forecast, other)
    assert comparison["representation_digest_match"] is True
    assert comparison["distinct_reported_request_ids"]
    assert comparison["evidence_provenance_status"] == "compatible_reported_input_pins"
    assert not comparison["numeric_outcome_comparison_available"]
    different = _entry(client, contract, {"method": "POST", "route": "/portfolio/forecast",
                                          "body": {"returns_set": "multi_asset", "window": 81}})
    with pytest.raises(ClientContractError):
        compare_results(contract, forecast, different)


def test_error_receipt_cannot_compare_as_result(client, contract):
    entry = _entry(client, contract, {"method": "GET", "route": "/runs/{run_id}",
                                      "path_params": {"run_id": "not-real"}})
    assert entry["result"]["receipt"]["status_code"] == 404
    assert entry["result"]["effective_representation"] is None
    with pytest.raises(ClientContractError):
        compare_results(contract, entry, entry)


def test_digest_diff_does_not_infer_numeric_outcome(contract, forecast):
    # Deliberately fabricated aggregate metadata: with no response bytes we
    # cannot certify or interpret the declared digest, even after rehashing.
    receipt = forecast["result"]["receipt"] | {"response_sha256": "a"*64}
    changed = {"document": forecast["document"], "result": aggregate_result(contract, forecast["document"], receipt)}
    report = compare_results(contract, forecast, changed)
    assert not report["representation_digest_match"]
    assert not report["numeric_outcome_comparison_available"]
    assert not report["distinct_reported_request_ids"]
    assert report["representation_byte_delta_right_minus_left"] == 0
    assert "do not prove" in report["scope"]


def test_proof_bundle_explicit_settings_no_raw_response(contract, forecast):
    bundle = proof_bundle(contract, forecast)
    assert bundle["entry"]["document"]["request"]["body"]["returns_set"] == "multi_asset"
    assert "scores" not in json.dumps(bundle)
    assert verify_proof_bundle(contract, bundle) == forecast["result"]
    with pytest.raises(ClientContractError):
        verify_proof_bundle(contract, bundle | {"bundle_sha256": "0"*64})


@pytest.mark.parametrize("raw", [b'{"a":1,"a":2}', b'{"a":NaN}', b" " * (MAX_RESULT_ENVELOPE_BYTES + 1)])
def test_bounded_malformed_result_envelope(raw):
    with pytest.raises(ClientContractError):
        parse_result_envelope(raw)


def _call(monkeypatch, capsys, args, data):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json(data))))
    code = recipe_cli.main(args)
    captured = capsys.readouterr()
    return code, json.loads(captured.out) if captured.out else None, captured.err


def test_cli_aggregate_verify_compare_and_opt_in_proof(monkeypatch, capsys, contract, forecast):
    code, result, err = _call(monkeypatch, capsys, ["result"],
                              {"document": forecast["document"], "receipt": forecast["result"]["receipt"]})
    assert code == 0 and not err and result == forecast["result"]
    code, verified, _ = _call(monkeypatch, capsys, ["verify-result"], forecast)
    assert code == 0 and verified == result
    code, report, _ = _call(monkeypatch, capsys, ["compare-results"], {"left": forecast, "right": forecast})
    assert code == 0 and report["same_result_digest"]
    code, output, _ = _call(monkeypatch, capsys, ["proof-bundle"], forecast)
    assert code == 2 and output is None
    code, bundle, _ = _call(monkeypatch, capsys, ["proof-bundle", "--include-recipe"], forecast)
    assert code == 0 and bundle["entry"] == forecast
    code, verified, _ = _call(monkeypatch, capsys, ["verify-result"], bundle)
    assert code == 0 and verified == result


def test_cli_source_resolution_actual_subprocess(tmp_path, forecast):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    help_result = subprocess.run([sys.executable, str(LAUNCHER), "--help"], capture_output=True,
                                 cwd=tmp_path, env=env, timeout=90, check=False)
    assert help_result.returncode == 0
    assert b"compare-results" in help_result.stdout and b"proof-bundle" in help_result.stdout
    result = subprocess.run([sys.executable, str(LAUNCHER), "verify-result"], input=canonical_json(forecast),
                            capture_output=True, cwd=tmp_path, env=env, timeout=90, check=False)
    assert result.returncode == 0 and json.loads(result.stdout) == forecast["result"]
    assert b"multi_asset" not in result.stdout
    assert list(tmp_path.iterdir()) == []
