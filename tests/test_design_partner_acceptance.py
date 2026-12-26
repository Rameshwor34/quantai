"""Acceptance rehearsal integration and negative controls, generated data only."""
from __future__ import annotations

import json

import pytest

from quantai.research import design_partner_acceptance as kit


def test_generated_repeat_and_independent_hand_oracles(tmp_path):
    a, b = tmp_path/"a", tmp_path/"b"
    first, second = kit.run(a), kit.run(b)
    assert first["completion_sha256"] == second["completion_sha256"]
    assert first["workflow_acceptance"] == "supported_arithmetic_pass"
    assert first["operational_observation_elapsed_seconds"] >= 0
    assert {x.name: x.read_bytes() for x in a.iterdir()} == {x.name: x.read_bytes() for x in b.iterdir()}
    assert kit.verify(a, first["completion_sha256"])["verified"]
    assert kit.verify(b, second["completion_sha256"])["verified"]
    m = json.loads((a/kit.COMPLETE).read_bytes())
    assert len(m["files"]) == 6
    assert m["mode"] == "generated_fixture_rehearsal"
    assert not any(m["authorization"].values())
    assert "operational_observation_elapsed_seconds" not in m
    assert not m["cross_workflow_account_linkage_asserted"]
    n = json.loads((a/"nav-receipt.json").read_bytes())
    lresult = json.loads((a/"ledger-receipt.json").read_bytes())
    p = json.loads((a/"portfolio-receipt.json").read_bytes())
    assert n["normalization"]["exact_endpoint_total_returns"] == {"strategy": "-19/250", "benchmark": "49/5000"}
    assert lresult["cash"]["computed_closing"] == "9647/10"
    assert lresult["inventory"]["matching_count"] == 3
    assert p["complete_portfolio"]["nav_complete"] is True
    assert p["complete_portfolio"]["nav_base_minor"] == {"numerator":"20700","denominator":"1"}
    stress = json.loads((a/"stress-receipt.json").read_bytes())
    assert [row["total_change_base_minor"] for row in stress["scenarios"]] == [
        {"numerator":"0","denominator":"1"}, {"numerator":"-3857","denominator":"10"},
        {"numerator":"11650","denominator":"1"},
    ]
    assert m["status"]["scenario_count"] == 3
    assert set(m["files"]) | {kit.COMPLETE} == {x.name for x in a.iterdir()}
    for token in (b"SYN_A", b"2024-01-04", b"9647/10", b"strategy_nav", b"customer_name"):
        assert token not in (a/kit.COMPLETE).read_bytes()


@pytest.fixture
def local(tmp_path):
    body = {"schema": kit.INPUT_SCHEMA, "sources": {}}
    for k, (name, _) in kit.DEMO.items():
        data = (kit.ROOT/name).read_bytes()
        path = tmp_path/(k+".json")
        path.write_bytes(data)
        body["sources"][k] = {"file": path.name, "sha256": kit._sha(data), "source_class": "unknown-source"}
    return tmp_path, body


def save(p, body):
    file = p/"input.json"
    raw = kit.canonical(body)+b"\n"
    file.write_bytes(raw)
    return file, kit._sha(raw)


def modify_source(p, body, kind, mutator):
    f = p/body["sources"][kind]["file"]
    obj = json.loads(f.read_bytes())
    mutator(obj)
    data = kit.canonical(obj)+b"\n"
    f.write_bytes(data)
    body["sources"][kind]["sha256"] = kit._sha(data)


def test_local_declaration_does_not_become_demo(local):
    p, body = local
    m, pin = save(p, body)
    out = p/"out"
    result = kit.run(out, m, pin)
    assert result["workflow_acceptance"] == "supported_arithmetic_pass"
    data = json.loads((out/kit.COMPLETE).read_bytes())
    assert data["mode"] == "local_user_asserted_sources"
    assert not data["authorization"]["source_authenticity"]
    assert kit.verify(out, result["completion_sha256"], m, pin)["verified"]
    with pytest.raises(ValueError):
        kit.verify(out, result["completion_sha256"])


@pytest.mark.parametrize("kind,mutate,status,expected", [
    ("nav", lambda o: o["rows"].pop(1), "paired_nav", "blocked_nominal_gap"),
    ("ledger", lambda o: o["closing"].update(cash="964.8"), "executed_ledger", "snapshot_mismatch"),
    ("portfolio", lambda o: o["positions"][0].update(mark=None), "valuation", "incomplete_withheld"),
])
def test_supported_block_is_not_pass(local, kind, mutate, status, expected):
    p, body = local
    modify_source(p, body, kind, mutate)
    m, pin = save(p, body)
    out = p/"out"
    result = kit.run(out, m, pin)
    assert result["workflow_acceptance"] == "withheld_or_mismatch"
    data = json.loads((out/kit.COMPLETE).read_bytes())
    assert data["status"][status] == expected
    if kind == "portfolio":
        assert data["status"]["stress"] == "incomplete_withheld"
    assert kit.verify(out, result["completion_sha256"], m, pin)["verified"]


@pytest.mark.parametrize("mutator", [
    lambda b: b.update(schema="bad"),
    lambda b: b.update(extra=True),
    lambda b: b["sources"].pop("nav"),
    lambda b: b["sources"].update(extra={}),
    lambda b: b["sources"]["nav"].update(file="../other.json"),
    lambda b: b["sources"]["nav"].update(file="NUL.json"),
    lambda b: b["sources"]["nav"].update(file="input.json"),
    lambda b: b["sources"]["nav"].update(file="ledger.json"),
    lambda b: b["sources"]["nav"].update(sha256=b["sources"]["ledger"]["sha256"]),
    lambda b: b["sources"]["nav"].update(sha256="bad"),
    lambda b: b["sources"]["nav"].update(source_class="commercial-cleared"),
    lambda b: b["sources"]["nav"].update(source_class=[]),
    lambda b: b["sources"]["nav"].update(extra="secret"),
])
def test_invalid_manifest_no_directory(local, mutator):
    p, body = local
    mutator(body)
    m, pin = save(p, body)
    with pytest.raises(ValueError):
        kit.run(p/"out", m, pin)
    assert not (p/"out").exists()


def test_source_pin_tamper_no_output(local):
    p, body = local
    m, pin = save(p, body)
    (p/"nav.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        kit.run(p/"out", m, pin)
    assert not (p/"out").exists()


def test_reject_unknown_manifest_pin(local):
    p, body = local
    m, _ = save(p, body)
    with pytest.raises(ValueError):
        kit.run(p/"out", m, "0"*64)
    assert not (p/"out").exists()


@pytest.mark.parametrize("tamper", ["extra","missing","modified","manifest","directory","samepath"])
def test_exact_output_inventory(tmp_path, tamper):
    out = tmp_path/"out"
    result = kit.run(out)
    pin = result["completion_sha256"]
    if tamper == "extra":
        (out/"extra.json").write_bytes(b"{}")
    elif tamper == "missing":
        (out/"nav-receipt.json").unlink()
    elif tamper == "modified":
        (out/"stress-review.html").write_bytes(b"bad")
    elif tamper == "manifest":
        (out/kit.COMPLETE).write_bytes(b"{}")
        pin = kit._sha(b"{}")
    elif tamper == "directory":
        (out/"extra").mkdir()
    else:
        with pytest.raises(FileExistsError):
            kit.run(out)
        assert kit.verify(out,pin)["verified"]
        return
    with pytest.raises((ValueError,OSError)):
        kit.verify(out,pin)


def test_partial_write_no_completion(tmp_path,monkeypatch):
    output = tmp_path/"out"
    original = kit.write_receipt

    def fail(path, blob):
        if path.name == "stress-receipt.json":
            raise OSError("injected private write failure")
        original(path, blob)
    monkeypatch.setattr(kit,"write_receipt",fail)
    with pytest.raises(OSError):
        kit.run(output)
    assert (output/"nav-receipt.json").exists()
    assert not (output/kit.COMPLETE).exists()
    with pytest.raises(OSError):
        kit.verify(output,"0"*64)
    with pytest.raises(FileExistsError):
        kit.run(output)


def test_source_replacement_during_composition(local,monkeypatch):
    p,body=local
    m,pin=save(p,body)
    original=kit._native

    def replace(raw,rows):
        result=original(raw,rows)
        (p/"nav.json").write_bytes(b"{}")
        return result
    monkeypatch.setattr(kit,"_native",replace)
    with pytest.raises(ValueError):
        kit.run(p/"out",m,pin)
    assert not(p/"out").exists()


def test_manifest_pairing(tmp_path):
    with pytest.raises(ValueError):
        kit.run(tmp_path/"out",None,"0"*64)
    with pytest.raises(ValueError):
        kit.run(tmp_path/"out",tmp_path/"manifest.json")
