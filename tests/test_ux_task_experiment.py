"""Generated-only UX experiment tests with independent arithmetic and privacy controls."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantai.research import ux_task_experiment as ux

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"scripts/fixtures/ux_task_protocol_demo.json"
OBS=ROOT/"scripts/fixtures/ux_task_observations_demo.json"


def encoded(p,o):
    raw=ux.canonical(p)+b"\n"
    o["protocol_sha256"]=ux._sha(raw)
    return raw,ux.canonical(o)+b"\n"


def baseline():
    return json.loads(P.read_bytes()),json.loads(OBS.read_bytes())


def test_generated_hand_oracle_and_missingness():
    raw=ux.receipt_bytes(P.read_bytes(),OBS.read_bytes())
    d=json.loads(raw)
    assert d["mode"]=="generated_exercise" and d["planned_participants"]==3
    assert not any(d["authorization"].values())
    nav=d["task_results"]["paired_nav"]
    assert nav["arms"]["baseline"]["counts"]["successful"]==2
    assert nav["arms"]["baseline"]["error_count_sum"]==3
    assert nav["arms"]["quantai"]["counts"]["successful"]==3
    assert nav["paired_success"]["quantai_minus_baseline_success_fraction"]=="1/3"
    t=nav["paired_conditional_timing"]
    assert t["pair_count"]==2
    assert t["median_baseline_minus_quantai_ms"]==t["mean_baseline_minus_quantai_ms"]=="500"
    assert t["measurement_scope"]=="generated_assigned_not_observed"
    ledger=d["task_results"]["executed_ledger"]
    assert ledger["arms"]["baseline"]["counts"]["not_attempted"]==1
    assert ledger["arms"]["quantai"]["counts"]["missing_row"]==1
    assert ledger["arms"]["quantai"]["counts"]["aborted"]==1
    assert ledger["arms"]["quantai"]["counts"]["attempted_duration_missing"]==1
    assert ledger["paired_conditional_timing"]["pair_count"]==0
    assert ledger["paired_conditional_timing"]["median_baseline_minus_quantai_ms"] is None
    assert d["task_results"]["buyer_readiness"]["arms"]["baseline"]["status"]=="no_attempts"
    for forbidden in (b"P101",b"P102",b"P103",b"task_packets",b"baseline_workflow_sha256",b"elapsed_ms",
                      b"participant_email",b"customer_name"):
        assert forbidden not in raw


def test_exact_cli_native_file_repeat(tmp_path):
    p,o=tmp_path/"protocol.json",tmp_path/"observations.json"
    p.write_bytes(P.read_bytes())
    o.write_bytes(OBS.read_bytes())
    args=(p,ux._sha(p.read_bytes()),o,ux._sha(o.read_bytes()))
    a,b=tmp_path/"a.json",tmp_path/"b.json"
    first,second=ux.create(a,*args),ux.create(b,*args)
    assert first==second
    assert a.read_bytes()==b.read_bytes()
    assert ux.verify(a,first["receipt_sha256"],*args)==first
    with pytest.raises(FileExistsError):
        ux.create(a,*args)
    a.write_bytes(b"{}")
    with pytest.raises(ValueError):
        ux.verify(a,ux._sha(b"{}"),*args)


@pytest.mark.parametrize("mutation",[
    lambda p:p.update(mode="bad"),
    lambda p:p.update(consent_mode="yes"),
    lambda p:p.update(baseline_definition="commercial_verified"),
    lambda p:p.update(candidate_definition="trade"),
    lambda p:p.update(duration_basis="measured"),
    lambda p:p.update(baseline_workflow_sha256=p["candidate_workflow_sha256"]),
    lambda p:p["participants"][0].update(consent="authorized"),
    lambda p:p["participants"][0].update(name="private name"),
    lambda p:p["participants"][0].update(participant="real person"),
    lambda p:p["participants"][0].update(order="unknown"),
    lambda p:p["participants"].append(p["participants"][0]),
    lambda p:p["task_packets"].pop("paired_nav"),
    lambda p:p["task_packets"].update(paired_nav=p["task_packets"]["executed_ledger"]),
])
def test_invalid_protocol(mutation):
    p,o=baseline()
    mutation(p)
    with pytest.raises(ValueError):
        ux.receipt_bytes(*encoded(p,o))


@pytest.mark.parametrize("mutation",[
    lambda o:o.update(mode="authorized_local_design_partner"),
    lambda o:o.update(observation_mode="actual"),
    lambda o:o["rows"].append(o["rows"][0]),
    lambda o:o["rows"][0].update(participant="P999"),
    lambda o:o["rows"][0].update(task="missing"),
    lambda o:o["rows"][0].update(arm="live"),
    lambda o:o["rows"][0].update(status="passed"),
    lambda o:o["rows"][0].update(error_count=False),
    lambda o:o["rows"][0].update(error_count=-1),
    lambda o:o["rows"][0].update(elapsed_ms=0),
    lambda o:o["rows"][0].update(elapsed_ms=True),
    lambda o:o["rows"][0].update(elapsed_ms=ux.MAX_DURATION_MS+1),
    lambda o:o["rows"][0]["checks"].update(matched_dates_checked=None),
    lambda o:o["rows"][0]["checks"].update(matched_dates_checked=1),
    lambda o:o["rows"][0]["checks"].pop("matched_dates_checked"),
    lambda o:o["rows"][0].update(private_note="sensitive"),
    lambda o:o["rows"][6].update(elapsed_ms=50),
    lambda o:o["rows"][6].update(error_count=0),
    lambda o:o["rows"][6]["checks"].update(cash_identity_checked=True),
])
def test_invalid_observation(mutation):
    p,o=baseline()
    mutation(o)
    with pytest.raises(ValueError):
        ux.receipt_bytes(*encoded(p,o))


def local_plan(n):
    p,_=baseline()
    mode="authorized_local_design_partner"
    d=ux.MODES[mode]
    p.update(mode=mode,consent_mode=d["consent_mode"],baseline_definition=d["baseline_definition"],
             duration_basis=d["duration_basis"])
    p["participants"]=[{"participant":f"P{i:03}","order":ux.ORDERS[i%2],"consent":d["consent_mode"]} for i in range(n)]
    rows=[]
    for person in p["participants"]:
        for arm in ux.ARMS:
            rows.append({"participant":person["participant"],"task":"paired_nav","arm":arm,"status":"completed",
                         "checks":dict.fromkeys(ux.TASKS["paired_nav"],True),"error_count":0,
                         "elapsed_ms":12000 if arm=="baseline" else 10000})
    o={"schema":ux.OBSERVATIONS,"mode":mode,"observation_mode":d["observation_mode"],"rows":rows}
    return p,o


@pytest.mark.parametrize("n",[2,4,5,10])
def test_local_consent_and_small_group_suppression(n):
    p,o=local_plan(n)
    d=json.loads(ux.receipt_bytes(*encoded(p,o)))
    nav=d["task_results"]["paired_nav"]
    assert d["authorization"]["consent_independently_verified"] is False
    if n<5:
        assert nav["arms"]["baseline"]["counts"] is None
        assert nav["paired_success"]["joint_attempts"] is None
        assert nav["paired_conditional_timing"]["pair_count"] is None
    else:
        assert nav["arms"]["baseline"]["counts"]["successful"]==n
        assert nav["paired_conditional_timing"]["median_baseline_minus_quantai_ms"]=="2000"
        assert nav["paired_conditional_timing"]["measurement_scope"]=="self_reported_manual_elapsed_unverified"
    assert (d["planned_order_counts"] is None)==(n<10)
    assert d["task_results"]["executed_ledger"]["arms"]["baseline"]["counts"] is None


def test_local_timing_withheld_if_one_success_missing_time():
    p,o=local_plan(5)
    o["rows"][0]["elapsed_ms"]=None
    d=json.loads(ux.receipt_bytes(*encoded(p,o)))
    nav=d["task_results"]["paired_nav"]
    assert nav["paired_success"]["joint_attempts"]==5
    assert nav["paired_conditional_timing"]["status"]=="withheld_small_successful_timed_pair_group"
    assert nav["paired_conditional_timing"]["pair_count"] is None


def test_full_bounded_plan():
    p,o=local_plan(64)
    for task in list(ux.TASKS)[1:]:
        o["rows"].extend({**r,"task":task,"checks":dict.fromkeys(ux.TASKS[task],True)} for r in o["rows"][:128])
    d=json.loads(ux.receipt_bytes(*encoded(p,o)))
    assert len(o["rows"])==512
    assert d["task_results"]["buyer_readiness"]["paired_success"]["joint_attempts"]==64


def test_protocol_inner_pin_wrong():
    p,o=baseline()
    o["protocol_sha256"]="0"*64
    with pytest.raises(ValueError):
        ux.receipt_bytes(ux.canonical(p),ux.canonical(o))


def test_source_pin_tamper_no_receipt(tmp_path):
    p,o=tmp_path/"p.json",tmp_path/"o.json"
    p.write_bytes(P.read_bytes())
    o.write_bytes(OBS.read_bytes())
    args=(p,ux._sha(p.read_bytes()),o,ux._sha(o.read_bytes()))
    o.write_bytes(b"{}")
    with pytest.raises(ValueError):
        ux.create(tmp_path/"out.json",*args)
    assert not (tmp_path/"out.json").exists()


def test_duplicate_json_and_wrong_type():
    p,o=baseline()
    raw,observed=encoded(p,o)
    with pytest.raises(ValueError):
        ux.receipt_bytes(raw.replace(b'{"baseline_definition":',b'{"mode":"generated_exercise","baseline_definition":',1),observed)
    with pytest.raises(ValueError):
        ux.receipt_bytes(raw,b"[]")


def test_zero_observed_rows_withheld_not_imputed():
    p,o=baseline()
    o["rows"]=[]
    d=json.loads(ux.receipt_bytes(*encoded(p,o)))
    result=d["task_results"]["paired_nav"]["arms"]["baseline"]
    assert result["counts"]["missing_row"]==3
    assert result["successful_fraction_of_attempted"] is None
