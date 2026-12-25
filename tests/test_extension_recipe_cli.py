"""Portable recipe document and actual local CLI roundtrip tests."""
from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import requests

from quantai_api import recipe_cli
from quantai_api.contract import canonical_json
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import (
    MAX_DOCUMENT_BYTES,
    conditional_document,
    draft_document,
    import_document,
    local_contract,
    parse_document,
    review_document,
)

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "apps/api/research_recipe.py"


@pytest.fixture(scope="module")
def contract():
    return local_contract()


@pytest.fixture
def spec():
    return {"method": "POST", "route": "/portfolio/forecast", "body": {"returns_set": "multi_asset", "window": 80}}


def _call(monkeypatch, capsys, args, data=None):
    raw = canonical_json(data) if isinstance(data, dict) else data
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw or b"")))
    code = recipe_cli.main(args)
    captured = capsys.readouterr()
    return code, json.loads(captured.out) if captured.out else None, captured.err


def test_document_deterministic_and_normalized(contract):
    a = draft_document(contract, {"method": "GET", "route": "/runs", "query": {"seed": 42, "limit": 5}})
    b = draft_document(contract, {"route": "/runs", "query": {"limit": 5, "seed": 42}, "method": "GET"})
    assert a == b and canonical_json(a) == canonical_json(b)
    recipe = import_document(contract, parse_document(json.dumps(a, indent=2).encode()))
    assert recipe.target == "/runs?limit=5&seed=42"
    assert review_document(contract, a)["recipe_sha256"] == a["recipe_sha256"]
    assert not review_document(contract, a)["executed"]


@pytest.mark.parametrize("mutation", [
    "version", "api_version", "contract_version", "contract_hash", "recipe_hash",
    "operation", "request_body", "request_route", "extra", "url", "headers", "bool_version",
])
def test_document_tamper_or_stale_contract_rejected(contract, spec, mutation):
    doc = draft_document(contract, spec)
    if mutation == "version":
        doc["version"] = "old"
    elif mutation == "api_version":
        doc["api_version"] = "99"
    elif mutation == "contract_version":
        doc["contract_version"] = "old"
    elif mutation == "contract_hash":
        doc["contract_sha256"] = "0" * 64
    elif mutation == "recipe_hash":
        doc["recipe_sha256"] = "0" * 64
    elif mutation == "operation":
        doc["operation_id"] = "other"
    elif mutation == "request_body":
        doc["request"]["body"]["window"] = 81
    elif mutation == "request_route":
        doc["request"]["route"] = "/mine/simulate"
    elif mutation == "extra":
        doc["credentials"] = "secret"
    elif mutation == "url":
        doc["request"]["route"] = "https://example.invalid"
    elif mutation == "headers":
        doc["request"]["headers"] = {"Authorization": "secret"}
    else:
        doc["api_version"] = True
    with pytest.raises(ClientContractError):
        import_document(contract, doc)


@pytest.mark.parametrize("raw", [
    b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b'{"x":"\\ud800"}',
    b'[]', b'{"x":"\xff"}', b" " * (MAX_DOCUMENT_BYTES + 1),
    b'{"x":' + b"[" * 70 + b"0" + b"]" * 70 + b"}",
])
def test_portable_input_strict_and_bounded(raw):
    with pytest.raises(ClientContractError):
        parse_document(raw)


def test_dryrun_never_constructs_transport_or_outputs_inputs(monkeypatch, capsys, spec):
    def forbidden(*args, **kwargs):
        raise AssertionError("transport should not be called")

    monkeypatch.setattr(recipe_cli, "_execute", forbidden)
    from fastapi import testclient

    monkeypatch.setattr(testclient, "TestClient", forbidden)
    code, review, err = _call(monkeypatch, capsys, ["draft"], spec)
    assert code == 0 and not err
    assert review["validated"] and not review["executed"]
    assert "multi_asset" not in json.dumps(review)
    code, doc, err = _call(monkeypatch, capsys, ["draft", "--emit-recipe"], spec)
    assert code == 0 and doc["request"]["body"]["returns_set"] == "multi_asset"
    code, reviewed, err = _call(monkeypatch, capsys, ["review"], doc)
    assert code == 0 and reviewed == review
    code, result, err = _call(monkeypatch, capsys, ["execute"], doc)
    assert code == 2 and result is None and "rejected" in err


def test_explicit_local_execution_no_external_transport_or_files(monkeypatch, capsys, tmp_path, contract, spec):
    def forbidden(*args, **kwargs):
        raise AssertionError("external HTTP transport must not be called")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
    monkeypatch.setattr(requests.Session, "request", forbidden)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("QUANTAI_WEB_DATA_DIR", str(tmp_path / "not-public"))
    doc = draft_document(contract, spec)
    code, result, err = _call(monkeypatch, capsys, ["execute", "--execute-local"], doc)
    assert code == 0 and not err
    assert result["receipt"]["status_code"] == 200
    assert result["receipt"]["recipe_sha256"] == doc["recipe_sha256"]
    assert "multi_asset" not in json.dumps(result)
    assert "scores" not in result["receipt"] and "body" not in result["receipt"]
    assert result["retry_advice"]["retry_permitted"] is False
    assert list(tmp_path.iterdir()) == []


def test_conditional_replay_uses_receipt_binding(monkeypatch, capsys, contract):
    original = draft_document(contract, {"method": "GET", "route": "/runs", "query": {"limit": 1}})
    code, report, _ = _call(monkeypatch, capsys, ["execute", "--execute-local"], original)
    assert code == 0
    receipt = report["receipt"]
    envelope = {"document": original, "receipt": receipt}
    code, review, _ = _call(monkeypatch, capsys, ["conditional"], envelope)
    assert code == 0 and review["conditional_snapshot"] and not review["executed"]
    code, conditional, _ = _call(monkeypatch, capsys, ["conditional", "--emit-recipe"], envelope)
    assert code == 0 and conditional["request"]["if_none_match"] == receipt["etag"]
    code, replay, _ = _call(monkeypatch, capsys, ["execute", "--execute-local"], conditional)
    assert code == 0 and replay["receipt"]["status_code"] == 304
    assert replay["receipt"]["response_bytes"] == 0
    assert replay["receipt"]["provenance"]["representation_sha256"] == receipt["response_sha256"]
    assert replay["receipt"]["request_id"] != receipt["request_id"]


@pytest.mark.parametrize("mutation", ["digest", "recipe", "etag", "status", "request_id", "bytes", "extra"])
def test_conditional_receipt_tampering_rejected(monkeypatch, capsys, contract, mutation):
    original = draft_document(contract, {"method": "GET", "route": "/runs", "query": {"limit": 1}})
    code, report, _ = _call(monkeypatch, capsys, ["execute", "--execute-local"], original)
    assert code == 0
    receipt = copy.deepcopy(report["receipt"])
    fields = {"digest": ("response_sha256", "f"*64), "recipe": ("recipe_sha256", "f"*64),
              "etag": ("etag", '"bad"'), "status": ("status_code", 304),
              "request_id": ("request_id", "bad"), "bytes": ("response_bytes", True),
              "extra": ("raw", "not allowed")}
    key, value = fields[mutation]
    receipt[key] = value
    with pytest.raises(ClientContractError):
        conditional_document(contract, original, receipt)


def test_retry_advice_explicit_attempt_no_automatic_calls(monkeypatch, capsys, contract):
    from quantai_api import resilience

    class Busy:
        def __init__(self):
            self.attempts = 0

        def acquire(self, *, blocking):
            self.attempts += 1
            return False

    busy = Busy()
    monkeypatch.setattr(resilience, "_ADMISSION", busy)
    doc = draft_document(contract, {"method": "POST", "route": "/mine/operating-cost", "body": {}})
    code, first, _ = _call(monkeypatch, capsys, ["execute", "--execute-local"], doc)
    assert code == 3 and busy.attempts == 1
    assert first["retry_advice"]["retry_permitted"] and first["retry_advice"]["next_attempt"] == 2
    code, second, _ = _call(monkeypatch, capsys, ["execute", "--execute-local", "--attempt", "2"], doc)
    assert code == 3 and busy.attempts == 2
    assert second["retry_advice"]["retry_permitted"] is False


def test_cli_invalid_input_no_echo_no_execution(monkeypatch, capsys):
    code, result, err = _call(monkeypatch, capsys, ["draft"], b'{"authorization":"SENSITIVE"}')
    assert code == 2 and result is None and "SENSITIVE" not in err
    code, result, err = _call(monkeypatch, capsys, ["execute", "--execute-local"], b'{"recipe_sha256":"SECRET"}')
    assert code == 2 and result is None and "SECRET" not in err


def test_actual_cli_subprocess_roundtrip_unrelated_cwd(tmp_path):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["QUANTAI_WEB_DATA_DIR"] = str(tmp_path / "ignored")

    def invoke(args, raw):
        return subprocess.run([sys.executable, str(LAUNCHER), *args], input=raw, capture_output=True,
                              cwd=tmp_path, env=env, timeout=90, check=False)

    first = invoke(["draft", "--emit-recipe"], b'{"method":"GET","route":"/runs","query":{"limit":2}}')
    assert first.returncode == 0
    document = json.loads(first.stdout)
    second = invoke(["execute", "--execute-local"], first.stdout)
    assert second.returncode == 0
    result = json.loads(second.stdout)
    assert result["receipt"]["recipe_sha256"] == document["recipe_sha256"]
    assert result["receipt"]["status_code"] == 200
    assert "items" not in second.stdout.decode()  # no raw catalogue rows
    assert list(tmp_path.iterdir()) == []
