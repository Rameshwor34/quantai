"""Differential equivalence witness: semantic and wire digests remain distinct."""
from __future__ import annotations

import copy
import io
import json
import sys
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from quantai_api import consumer_conformance as cf
from quantai_api import main, recipe_cli
from quantai_api.consumer_contract import admit_consumer
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.offline_client import ClientContractError
from quantai_api.recipe_document import draft_document, import_document

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"


@pytest.fixture(scope="module")
def consumer():
    schema = main.app.openapi()
    inv = contract_inventory(schema)
    return admit_consumer(canonical_json(schema), inv, expected_sha256=inv["canonical_schema_sha256"])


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
        _doc(consumer, "GET", "/runs", query={"limit": 2}),
        _doc(consumer, "POST", "/runs", body={"universe": "crypto", "model": "ridge"}),
        _doc(consumer, "POST", "/mine/operating-cost", body={"uptime": .8}),
    ]


def test_semantic_defaults_alias_and_changed_seed(consumer):
    a = _doc(consumer, "POST", "/runs", body={"universe": "crypto", "model": "ridge"})
    b = _doc(consumer, "POST", "/runs", body={
        "universe": "crypto", "model": "ridge", "splitter": "purged_walk_forward", "cost_bps": 5, "seed": 42,
    })
    c = _doc(consumer, "POST", "/runs", body={"universe": "crypto", "model": "ridge", "seed": 43})
    aa, bb, cc = (import_document(consumer.admitted, doc) for doc in (a, b, c))
    assert aa.recipe_sha256 != bb.recipe_sha256
    assert cf.semantic_fingerprint(aa) == cf.semantic_fingerprint(bb)
    assert cf.semantic_fingerprint(aa) != cf.semantic_fingerprint(cc)
    q1 = import_document(consumer.admitted, _doc(consumer, "GET", "/runs", query={"splitter": "pwf"}))
    q2 = import_document(consumer.admitted, _doc(consumer, "GET", "/runs", query={
        "splitter": "purged_walk_forward", "limit": 50, "offset": 0,
    }))
    assert cf.semantic_fingerprint(q1) == cf.semantic_fingerprint(q2)


def test_wire_digest_separate_from_semantic_and_label(consumer, documents):
    recipe = import_document(consumer.admitted, documents[1])
    a, alias, explicit, alternate = cf._variants(recipe)
    assert all(cf.assert_equivalent(consumer, recipe, wire) == cf.semantic_fingerprint(recipe)
               for wire in (a, alias, explicit, alternate))
    metas = [cf._wire_meta(consumer, recipe, wire) for wire in (a, alias, explicit, alternate)]
    assert len({m["wire_representation_sha256"] for m in metas}) == 4
    assert len({m["semantic_request_sha256"] for m in metas}) == 1
    assert metas[0]["wire_representation_sha256"] == cf._wire_meta(
        consumer, recipe, replace(a, name="label"))["wire_representation_sha256"]
    assert metas[0]["wire_body_sha256"] == metas[1]["wire_body_sha256"]
    assert metas[0]["wire_target_sha256"] != metas[1]["wire_target_sha256"]


@pytest.mark.parametrize("kind", ["seed", "changed_tariff", "query", "duplicate", "external", "wrong_route",
                                  "media", "duplicate_json", "body_get", "control"])
def test_negative_wire_semantic_or_encoding_witness(consumer, documents, kind):
    get = import_document(consumer.admitted, documents[0])
    lookup = import_document(consumer.admitted, documents[1])
    mine = import_document(consumer.admitted, documents[2])
    if kind == "seed":
        ref = lookup
        body = json.loads(ref.body) | {"seed": 43}
        wire = replace(cf._variants(ref)[0], body=canonical_json(body))
    elif kind == "changed_tariff":
        ref = mine
        wire = replace(cf._variants(ref)[0], body=canonical_json(json.loads(ref.body) | {"tariff": .1}))
    elif kind == "query":
        ref = get
        wire = replace(cf._variants(ref)[0], target="/runs?limit=3")
    elif kind == "duplicate":
        ref = get
        wire = replace(cf._variants(ref)[0], target="/runs?limit=2&limit=2")
    elif kind == "external":
        ref = get
        wire = replace(cf._variants(ref)[0], target="//external.invalid/runs")
    elif kind == "wrong_route":
        ref = get
        wire = replace(cf._variants(ref)[0], target="/health")
    elif kind == "media":
        ref = mine
        wire = replace(cf._variants(ref)[0], media_type="text/plain")
    elif kind == "duplicate_json":
        ref = mine
        wire = replace(cf._variants(ref)[0], body=b'{"uptime":0.8,"uptime":0.8}')
    elif kind == "body_get":
        ref = get
        wire = replace(cf._variants(ref)[0], body=b"{}")
    else:
        ref = get
        wire = replace(cf._variants(ref)[0], target="/runs?limit=2\n")
    with pytest.raises(ClientContractError):
        cf.assert_equivalent(consumer, ref, wire)


@pytest.mark.parametrize("kind", ["duplicate", "expensive", "conditional", "large_catalogue", "count"])
def test_plan_rejects_unbounded_or_unsupported_cases(consumer, documents, kind):
    docs = copy.deepcopy(documents)
    if kind == "duplicate":
        docs[2] = docs[1]
    elif kind == "expensive":
        docs[2] = _doc(consumer, "POST", "/mine/simulate", body={})
    elif kind == "conditional":
        docs[0] = _doc(consumer, "GET", "/runs", query={"limit": 2}, if_none_match='"'+"a"*64+'"')
    elif kind == "large_catalogue":
        docs[0] = _doc(consumer, "GET", "/runs", query={"limit": 51})
    else:
        docs.append(docs[0])
    with pytest.raises(ClientContractError):
        cf.make_plan(consumer, docs)


def test_plan_reproducibility_and_preflight_tamper(client, consumer, documents, monkeypatch):
    plan = cf.make_plan(consumer, documents)
    assert plan == cf.make_plan(consumer, copy.deepcopy(documents))
    assert plan["attempt_limit"] == 12
    review = cf.review_plan(consumer, plan)
    assert not review["executed"] and "documents" not in review
    assert "uptime" not in json.dumps(review)
    tampered = copy.deepcopy(plan)
    tampered["cases"][1]["variants"][2]["wire_body_sha256"] = "0"*64
    def forbidden(*args, **kwargs):
        raise AssertionError("tampered plan sent transport")
    monkeypatch.setattr(client, "request", forbidden)
    with pytest.raises(ClientContractError):
        cf.execute_conformance(client, consumer, tampered)


@pytest.fixture
def witness(client, consumer, documents):
    plan = cf.make_plan(consumer, documents)
    report = cf.execute_conformance(client, consumer, plan)
    return plan, report


def test_actual_three_case_conformance_and_metadata_verification(consumer, witness):
    plan, report = witness
    assert report["attempt_count"] == 12
    assert report["verification_counts"] == {"verified_success": 12, "verified_error": 0, "verification_failure": 0}
    assert report["comparison_counts"] == {"match": 12, "difference": 0, "unavailable": 0}
    for case in report["cases"]:
        receipts = [row["consumer_report"]["receipt"] for row in case["outcomes"]]
        assert len({r["response_sha256"] for r in receipts}) == 1
        assert len({r["request_id"] for r in receipts}) == 4
        assert {r["recipe_sha256"] for r in receipts} == {case["recipe_sha256"]}
    assert "uptime" not in json.dumps(report)
    checked = cf.verify_conformance_report(consumer, plan, report)
    assert checked["metadata_integrity_verified"] and not checked["raw_response_reverified"]


def test_negative_controlled_service_difference(client, consumer, documents, monkeypatch):
    original = main.operating
    calls = []
    def divergent(req):
        calls.append(1)
        result = original(req)
        if len(calls) == 2:
            result = result | {"future_extension": "controlled_diff"}
        return result
    monkeypatch.setattr(main, "operating", divergent)
    report = cf.execute_conformance(client, consumer, cf.make_plan(consumer, [documents[2]]))
    assert len(calls) == 4
    assert report["comparison_counts"] == {"match": 3, "difference": 1, "unavailable": 0}
    assert report["cases"][0]["comparisons_to_reference"][1]["body_digest_match"] is False
    assert "controlled_diff" not in json.dumps(report)


def test_verified_error_is_unavailable_not_match(client, consumer, documents, monkeypatch):
    original = main.operating
    calls = []
    def failing(req):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("sensitive fixture")
        return original(req)
    monkeypatch.setattr(main, "operating", failing)
    report = cf.execute_conformance(client, consumer, cf.make_plan(consumer, [documents[2]]))
    assert len(calls) == 4
    assert report["verification_counts"]["verified_error"] == 1
    assert report["comparison_counts"]["unavailable"] == 1
    assert report["cases"][0]["comparisons_to_reference"][1]["status_codes"] == [200, 500]
    assert "sensitive fixture" not in json.dumps(report)


@pytest.mark.parametrize("mutation", ["digest", "comparison", "wire", "reference", "state", "order"])
def test_report_tamper_rejected(consumer, witness, mutation):
    plan, report = witness
    r = copy.deepcopy(report)
    if mutation == "digest":
        r["conformance_report_sha256"] = "0"*64
    elif mutation == "comparison":
        r["comparison_counts"]["match"] = 99
    elif mutation == "wire":
        r["cases"][0]["outcomes"][1]["wire"]["wire_body_sha256"] = "0"*64
    elif mutation == "reference":
        r["cases"][1]["outcomes"][0]["consumer_report"] = r["cases"][0]["outcomes"][0]["consumer_report"]
    elif mutation == "state":
        r["cases"][0]["outcomes"][0]["state"] = "verification_failure"
    else:
        r["cases"].reverse()
    with pytest.raises(ClientContractError):
        cf.verify_conformance_report(consumer, plan, r)


def test_actual_cli_local_transport_no_external_or_files(monkeypatch, capsys, tmp_path, documents):
    def forbidden(*args, **kwargs):
        raise AssertionError("external transport called")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
    monkeypatch.chdir(tmp_path)
    def invoke(args, data):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(canonical_json(data))))
        status = recipe_cli.main(args)
        captured = capsys.readouterr()
        return status, json.loads(captured.out) if captured.out else None
    code, review = invoke(["conformance-draft"], {"documents": documents})
    assert code == 0 and not review["executed"] and "documents" not in review
    code, plan = invoke(["conformance-draft", "--emit-plan"], {"documents": documents})
    assert code == 0
    code, report = invoke(["conformance-execute"], plan)
    assert code == 2 and report is None
    code, report = invoke(["conformance-execute", "--execute-local"], plan)
    assert code == 0 and report["comparison_counts"]["match"] == 12
    code, verified = invoke(["conformance-verify"], {"plan": plan, "report": report})
    assert code == 0 and verified["metadata_integrity_verified"]
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("raw", [b'{"a":1,"a":2}', b'{"a":NaN}', b" "*(cf.MAX_CONFORMANCE_ENVELOPE+1)])
def test_bounded_input_rejects_untrusted_envelopes(raw):
    with pytest.raises(ClientContractError):
        cf.parse_conformance_input(raw)
