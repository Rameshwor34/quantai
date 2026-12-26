"""Native generated scorecard tests and observer/gate adversarial controls."""
from __future__ import annotations

import json

import pytest

from quantai.research import buyer_pilot_scorecard as score


@pytest.fixture
def case(tmp_path):
    folder=tmp_path/"packet"
    pins=score.prepare_demo(folder)
    p,o=folder/"protocol.json",folder/"observations.json"
    args=(p,pins["protocol_sha256"],o,pins["observations_sha256"])
    return tmp_path,folder,args


def rewritten(case,mutator=None,local=False):
    _,folder,args=case
    p=json.loads(args[0].read_bytes())
    o=json.loads(args[2].read_bytes())
    if local:
        p["mode"]="authorized_local_observer"
        o.update(mode=p["mode"],observer_mode=score.MODES[p["mode"]],
                 rights_gate="declared_authorized_local",privacy_gate="declared_authorized_local",
                 observer_consent_gate="declared_voluntary_observer_consent")
    if mutator:
        mutator(p,o)
    pr=score.canonical(p)+b"\n"
    o["protocol_sha256"]=score.paths._sha(pr)
    ob=score.canonical(o)+b"\n"
    pf,of=folder/"protocol-v2.json",folder/"observations-v2.json"
    pf.write_bytes(pr)
    of.write_bytes(ob)
    return pf,score.paths._sha(pr),of,score.paths._sha(ob)


def test_generated_repeat_native_verification_and_privacy(case):
    p,_,args=case
    a,b=p/"a",p/"b"
    first,second=score.create(a,*args),score.create(b,*args)
    assert first==second
    assert {x.name:x.read_bytes() for x in a.iterdir()}=={x.name:x.read_bytes() for x in b.iterdir()}
    assert score.verify(a,first["scorecard_sha256"],*args)==first
    body=json.loads((a/score.JSON).read_bytes())
    assert body["actual_buyer_acceptance"]=="not_established"
    assert not any(body["authorization"].values())
    assert all(v["technical_status"]=="native_criteria_met" for v in body["task_results"].values())
    assert body["task_results"]["forecast"]["time_status"]=="not_proven_missing_elapsed"
    assert body["task_results"]["strategy"]["time_status"]=="synthetic_assigned_within_budget_not_human"
    assert all(v["local_pilot_task_acceptance"]=="not_established" for v in body["task_results"].values())
    html=(a/score.HTML).read_bytes()
    for forbidden in (b"2024-01-02",b"SYN_A",b"9647/10",b"30000",b"strategy.txt",args[1].encode(),b"<script"):
        assert forbidden not in html
    with pytest.raises(FileExistsError):
        score.create(a,*args)


@pytest.mark.parametrize("gate",["rights_gate","privacy_gate","observer_consent_gate"])
def test_unknown_permission_skips_actual_source_reads(case,gate):
    args=rewritten(case,lambda p,o:o.update({gate:"unknown"}),local=True)
    _,folder,_=case
    # Deliberately remove every raw source; lack of permission must not read it.
    for name in ("strategy.txt","forecast.txt","ledger.json"):
        (folder/name).unlink()
    data=json.loads(score.compose(*args)[score.JSON])
    assert all(v["technical_status"]=="not_proven_rights_privacy_or_consent" for v in data["task_results"].values())
    assert all(v["checks"] is None for v in data["task_results"].values())


def test_unknown_eligibility_skips_source_access(case):
    args=rewritten(case,lambda p,o:o["tasks"]["strategy"].update(eligibility="unknown"),local=True)
    _,folder,_=case
    (folder/"strategy.txt").unlink()
    d=json.loads(score.compose(*args)[score.JSON])
    s=d["task_results"]["strategy"]
    assert s["technical_status"]=="not_proven_eligibility"
    assert s["local_pilot_task_acceptance"]=="not_established"


def test_local_observer_declared_time_does_not_authenticate_buyer(case):
    args=rewritten(case,local=True)
    d=json.loads(score.compose(*args)[score.JSON])
    assert d["task_results"]["strategy"]["time_status"]=="observer_declared_within_budget"
    assert d["task_results"]["strategy"]["local_pilot_task_acceptance"]=="observer_declared_criteria_met_not_independently_authenticated"
    assert d["task_results"]["forecast"]["local_pilot_task_acceptance"]=="not_established"
    assert d["actual_buyer_acceptance"]=="not_established"


def test_over_time_not_proven_even_if_natively_passes(case):
    args=rewritten(case,lambda p,o:o["tasks"]["strategy"].update(elapsed_ms=60001),local=True)
    d=json.loads(score.compose(*args)[score.JSON])["task_results"]["strategy"]
    assert d["technical_status"]=="native_criteria_met"
    assert d["time_status"]=="observer_declared_over_budget"
    assert d["local_pilot_task_acceptance"]=="not_established"


@pytest.mark.parametrize("kind,criteria",[
    ("strategy",{"minimum_observations":3}),
    ("forecast",{"minimum_joint_labels":33}),
    ("forecast",{"minimum_joint_coverage_bps":10000}),
    ("ledger",{"minimum_fills":4}),
])
def test_stricter_explicit_native_thresholds(case,kind,criteria):
    args=rewritten(case,lambda p,o:p["tasks"][kind]["criteria"].update(criteria),local=True)
    row=json.loads(score.compose(*args)[score.JSON])["task_results"][kind]
    assert row["technical_status"]=="native_criteria_not_met"
    assert row["local_pilot_task_acceptance"]=="not_established"


@pytest.mark.parametrize("mutation",[
    lambda p,o:p.update(mode="bad"),
    lambda p,o:p["tasks"].pop("ledger"),
    lambda p,o:p["tasks"]["strategy"].update(source_file="../bad.txt"),
    lambda p,o:p["tasks"]["strategy"].update(source_file=p["tasks"]["forecast"]["source_file"]),
    lambda p,o:p["tasks"]["strategy"].update(source_sha256="x"),
    lambda p,o:p["tasks"]["strategy"].update(max_elapsed_ms=True),
    lambda p,o:p["tasks"]["strategy"]["criteria"].update(require_cost_sensitivity=1),
    lambda p,o:p["tasks"]["forecast"]["options"].update(horizon_minutes=0),
    lambda p,o:p["tasks"]["forecast"]["criteria"].update(minimum_joint_coverage_bps=10001),
    lambda p,o:p["tasks"]["ledger"]["criteria"].update(minimum_fills=0),
    lambda p,o:o.update(observer_mode="actual_measured"),
    lambda p,o:o.update(observer_consent_gate="unknown"),
    lambda p,o:o["tasks"]["ledger"].update(eligibility="yes"),
    lambda p,o:o["tasks"]["ledger"].update(elapsed_ms=True),
    lambda p,o:o["tasks"]["ledger"].update(status="not_attempted"),
    lambda p,o:o["tasks"]["ledger"].update(receipt_file="protocol-v2.json"),
    lambda p,o:o["tasks"]["strategy"].update(receipt_file=o["tasks"]["forecast"]["receipt_file"]),
    lambda p,o:o["tasks"]["strategy"].update(receipt_sha256="bad"),
])
def test_invalid_protocol_or_observation_refused(case,mutation):
    args=rewritten(case,mutation)
    with pytest.raises(ValueError):
        score.compose(*args)


def test_receipt_resealed_bad_arithmetic_rejected(case):
    _,folder,_=case
    rec=folder/"strategy-receipt.json"
    rec.write_bytes(b"{}")
    args=rewritten(case,lambda p,o:o["tasks"]["strategy"].update(receipt_sha256=score.paths._sha(b"{}")))
    with pytest.raises(ValueError):
        score.compose(*args)


@pytest.mark.parametrize("mutation",["extra","missing","html","receipt","resealed"])
def test_output_tamper(case,mutation):
    p,_,args=case
    out=p/"out"
    pin=score.create(out,*args)["scorecard_sha256"]
    if mutation=="extra":
        (out/"extra").write_bytes(b"x")
    elif mutation=="missing":
        (out/score.HTML).unlink()
    elif mutation=="html":
        (out/score.HTML).write_bytes(b"<script>")
    else:
        (out/score.JSON).write_bytes(b"{}")
        if mutation=="resealed":
            pin=score.paths._sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        score.verify(out,pin,*args)


def test_partial_write_no_completion(case,monkeypatch):
    p,_,args=case
    original=score.write_receipt
    def fail(path,raw):
        if path.name==score.JSON:
            raise OSError("injected")
        original(path,raw)
    monkeypatch.setattr(score,"write_receipt",fail)
    out=p/"out"
    with pytest.raises(OSError):
        score.create(out,*args)
    assert (out/score.HTML).exists()
    assert not(out/score.JSON).exists()
    with pytest.raises(OSError):
        score.verify(out,"0"*64,*args)
