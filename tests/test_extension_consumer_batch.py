"""Bounded local batch preflight, partial failures, conditional lineage and CLI tests."""
from __future__ import annotations

import copy
import io
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from quantai_api import consumer_batch as batch
from quantai_api import main, recipe_cli
from quantai_api.consumer_contract import admit_consumer
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import draft_document

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"


@pytest.fixture(scope="module")
def consumer():
    schema = main.app.openapi()
    inventory = contract_inventory(schema)
    return admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])


@pytest.fixture
def client():
    main.app.state.store = main.WebStore(PUBLIC)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        del main.app.state.store


def _doc(consumer, method, route, **kwargs):
    return draft_document(consumer.admitted, {"method": method, "route": route, **kwargs})


@pytest.fixture
def documents(consumer):
    return [
        _doc(consumer, "GET", "/runs", query={"limit": 1}),
        _doc(consumer, "GET", "/runs/{run_id}", path_params={"run_id": "non-existent"}),
        _doc(consumer, "POST", "/portfolio/forecast", body={"returns_set": "multi_asset"}),
        _doc(consumer, "POST", "/portfolio/forecast/export", body={"returns_set": "multi_asset"}),
    ]


def test_deterministic_batch_manifest_review(consumer, documents):
    a = batch.draft_batch(consumer, documents, policy="continue")
    b = batch.draft_batch(consumer, copy.deepcopy(documents), policy="continue")
    assert canonical_json(a) == canonical_json(b)
    review = batch.review_batch(consumer, a)
    assert not review["executed"]
    assert [i["index"] for i in review["items"]] == list(range(4))
    assert "multi_asset" not in json.dumps(review)
    assert len(batch.verify_manifest(consumer, a)) == 4


@pytest.mark.parametrize("mutation", ["duplicate", "count", "policy", "stale", "conditional_without_parent"])
def test_manifest_admission_rejects_invalid(consumer, documents, mutation):
    policy = "continue"
    docs = copy.deepcopy(documents)
    if mutation == "duplicate":
        docs.append(docs[0])
    elif mutation == "count":
        docs = docs * 2
    elif mutation == "policy":
        policy = "automatic"
    elif mutation == "stale":
        docs[-1]["contract_sha256"] = "0"*64
    else:
        docs[0] = _doc(consumer, "GET", "/runs", query={"limit": 1}, if_none_match='"' + "a"*64 + '"')
    with pytest.raises(ClientContractError):
        batch.draft_batch(consumer, docs, policy=policy)


@pytest.mark.parametrize("kind", ["simulation", "bootstrap", "execution", "stress", "optimise"])
def test_aggregate_budgets_enforced_before_transport(consumer, kind):
    if kind == "simulation":
        docs = [_doc(consumer, "POST", "/mine/simulate", body={"horizon_months": 60, "n_paths": 5000, "seed": i})
                for i in range(4)]
    elif kind == "bootstrap":
        docs = [_doc(consumer, "POST", "/portfolio/forecast/bootstrap",
                     body={"returns_set": "multi_asset", "n_boot": 1000, "seed": i}) for i in range(3)]
    elif kind == "execution":
        docs = [_doc(consumer, "POST", "/execution/capacity",
                     body={"returns_set": "multi_asset", "observations": 90,
                           "participation_limits": [0.01, 0.02, 0.03, 0.04, 0.05]})]
    elif kind == "stress":
        docs = [_doc(consumer, "POST", "/portfolio/coverage-stress",
                     body={"returns_set": "multi_asset", "notional": 1000+i,
                           "shocks": {name: {"synthetic": -.1} for name in "abcdef"}}) for i in range(4)]
    else:
        docs = [_doc(consumer, "POST", "/portfolio/optimise",
                     body={"returns_set": "multi_asset", "method": method}) for method in ("hrp", "min_cvar", "equal_weight")]
    with pytest.raises(ClientContractError, match="budget"):
        batch.draft_batch(consumer, docs)


@pytest.mark.parametrize("mutation", ["manifest_digest", "budget", "contract", "rules", "entries"])
def test_tampered_manifest_rejected_before_any_call(client, consumer, documents, mutation, monkeypatch):
    manifest = batch.draft_batch(consumer, documents)
    if mutation == "manifest_digest":
        manifest["manifest_sha256"] = "0"*64
    elif mutation == "budget":
        manifest["aggregate_budget"]["simulation_cells"] = 1
    elif mutation == "contract":
        manifest["contract_sha256"] = "0"*64
    elif mutation == "rules":
        manifest["rules_sha256"] = "0"*64
    else:
        manifest["entries"] = list(reversed(manifest["entries"]))

    def forbidden(*args, **kwargs):
        raise AssertionError("invalid manifest executed")

    monkeypatch.setattr(batch, "execute_local_declared", forbidden)
    with pytest.raises(ClientContractError):
        batch.execute_batch(client, consumer, manifest)


@pytest.fixture
def continued(client, consumer, documents):
    manifest = batch.draft_batch(consumer, documents, policy="continue")
    report = batch.execute_batch(client, consumer, manifest)
    return manifest, report


def test_actual_stop_continue_partial_failure(client, consumer, documents, continued):
    cm, cr = continued
    assert cr["counts"] == {"verified_success": 3, "verified_error": 1, "verification_failure": 0, "skipped": 0}
    assert cr["attempted_count"] == 4
    assert cr["outcomes"][1]["consumer_report"]["receipt"]["status_code"] == 404
    assert cr["outcomes"][2]["consumer_report"]["evidence_level"] == "typed_known_fields"
    assert cr["outcomes"][3]["consumer_report"]["evidence_level"] == "aggregate_csv"
    assert "multi_asset" not in json.dumps(cr)
    assert batch.verify_batch_report(consumer, cm, cr)["metadata_integrity_verified"]
    sm = batch.draft_batch(consumer, documents, policy="stop")
    sr = batch.execute_batch(client, consumer, sm)
    assert sr["counts"] == {"verified_success": 1, "verified_error": 1, "verification_failure": 0, "skipped": 2}
    assert sr["attempted_count"] == 2
    assert batch.verify_batch_report(consumer, sm, sr)["raw_response_reverified"] is False
    diff = batch.compare_batches(consumer, sm, sr, cm, cr)
    assert diff["items"][0]["comparison"]["representation_digest_match"]
    assert all(row["comparison_state"] == "unavailable_result" for row in diff["items"][1:])
    assert not diff["numeric_outcome_comparison_available"]


def test_verification_failure_no_retry_or_raw_error(client, consumer, documents, monkeypatch):
    real = batch.execute_local_declared
    calls = []
    def instrumented(client, consumer, recipe):
        calls.append(recipe.route)
        if len(calls) == 1:
            raise ClientContractError("raw sensitive exception text")
        return real(client, consumer, recipe)
    monkeypatch.setattr(batch, "execute_local_declared", instrumented)
    manifest = batch.draft_batch(consumer, documents, policy="stop")
    report = batch.execute_batch(client, consumer, manifest)
    assert calls == ["/runs"]
    assert report["counts"] == {"verified_success": 0, "verified_error": 0, "verification_failure": 1, "skipped": 3}
    assert "raw sensitive" not in json.dumps(report)
    assert batch.verify_batch_report(consumer, manifest, report)["metadata_integrity_verified"]


@pytest.mark.parametrize("mutation", ["digest", "counts", "order", "skipped", "receipt", "result", "policy"])
def test_batch_report_tamper_fails(consumer, continued, mutation):
    manifest, original = continued
    r = copy.deepcopy(original)
    if mutation == "digest":
        r["batch_report_sha256"] = "0"*64
    elif mutation == "counts":
        r["counts"]["verified_success"] = 4
    elif mutation == "order":
        r["outcomes"].reverse()
    elif mutation == "skipped":
        r["outcomes"][0]["state"] = "skipped"
    elif mutation == "receipt":
        r["outcomes"][0]["consumer_report"] = copy.deepcopy(r["outcomes"][2]["consumer_report"])
    elif mutation == "result":
        r["outcomes"][0]["aggregate_result"] = copy.deepcopy(r["outcomes"][2]["aggregate_result"])
    else:
        r["failure_policy"] = "stop"
    with pytest.raises(ClientContractError):
        batch.verify_batch_report(consumer, manifest, r)


def test_actual_conditional_batch_replay_and_repeat_comparison(client, consumer, continued):
    manifest, report = continued
    conditional = batch.prepare_conditional_batch(consumer, manifest, report, [0])
    assert batch.review_batch(consumer, conditional)["items"][0]["conditional_snapshot"]
    replay = batch.execute_batch(client, consumer, conditional)
    assert replay["outcomes"][0]["consumer_report"]["receipt"]["status_code"] == 304
    assert replay["counts"] == report["counts"]
    assert batch.verify_batch_report(consumer, conditional, replay)["metadata_integrity_verified"]
    diff = batch.compare_batches(consumer, manifest, report, conditional, replay)
    assert diff["items"][0]["comparison"]["status_codes"] == [200, 304]
    assert diff["items"][0]["comparison"]["representation_digest_match"]
    assert diff["items"][0]["comparison"]["representation_byte_delta_right_minus_left"] == 0
    assert diff["items"][0]["comparison"]["transmitted_bytes"][1] == 0
    assert diff["items"][1]["comparison"] is None
    assert all(diff["items"][i]["comparison"]["representation_digest_match"] for i in (2, 3))
    assert diff == batch.compare_batches(consumer, manifest, report, conditional, replay)


@pytest.mark.parametrize("indexes", [[], [0, 0], [True], [4], [1], [2]])
def test_conditional_selection_rejects_invalid_or_failed_or_post(consumer, continued, indexes):
    manifest, report = continued
    with pytest.raises(ClientContractError):
        batch.prepare_conditional_batch(consumer, manifest, report, indexes)


def test_conditional_parent_tamper_rejected(consumer, continued):
    manifest, report = continued
    conditional = batch.prepare_conditional_batch(consumer, manifest, report, [0])
    conditional["entries"][0]["parent_result"]["result_sha256"] = "0"*64
    with pytest.raises(ClientContractError):
        batch.verify_manifest(consumer, conditional)


def test_comparison_rejects_different_recipe_order(client, consumer, documents, continued):
    m, r = continued
    other = batch.draft_batch(consumer, list(reversed(documents)), policy="stop")
    report = batch.execute_batch(client, consumer, other)
    with pytest.raises(ClientContractError):
        batch.compare_batches(consumer, m, r, other, report)


def test_credentialed_client_refused_before_transport(consumer, documents):
    manifest = batch.draft_batch(consumer, documents)
    with TestClient(main.app, headers={"Authorization": "Bearer secret"}) as client:
        with pytest.raises(ClientContractError):
            batch.execute_batch(client, consumer, manifest)


def test_cli_batch_local_witness_no_external_transport(monkeypatch, capsys, tmp_path, consumer, documents):
    def forbidden(*args, **kwargs):
        raise AssertionError("external transport called")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
    monkeypatch.chdir(tmp_path)
    def invoke(args, data):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json(data))))
        status = recipe_cli.main(args)
        captured = capsys.readouterr()
        return status, json.loads(captured.out) if captured.out else None
    status, review = invoke(["batch-draft"], {"documents": documents, "policy": "continue"})
    assert status == 0 and not review["executed"]
    assert "multi_asset" not in json.dumps(review)
    status, manifest = invoke(["batch-draft", "--emit-manifest"], {"documents": documents, "policy": "continue"})
    assert status == 0
    status, absent = invoke(["batch-execute"], manifest)
    assert status == 2 and absent is None
    status, report = invoke(["batch-execute", "--execute-local"], manifest)
    assert status == 3 and report["counts"]["verified_success"] == 3
    assert "multi_asset" not in json.dumps(report)
    status, checked = invoke(["batch-verify"], {"manifest": manifest, "report": report})
    assert status == 0 and checked["metadata_integrity_verified"]
    assert list(tmp_path.iterdir()) == []

@pytest.mark.parametrize("raw", [b'{"a":1,"a":2}', b'{"a":NaN}', b" " * (batch.MAX_BATCH_ENVELOPE + 1)])
def test_batch_input_strict_bounded(raw):
    with pytest.raises(ClientContractError):
        batch.parse_batch_input(raw)
