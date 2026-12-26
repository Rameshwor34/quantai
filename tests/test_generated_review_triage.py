import json

import pytest

from quantai.research import generated_review_triage as t


def docs(mode="generated_example",mixed=True):
    record=t.handoff.template("a"*64)
    record.update(mode=mode,permission_declaration=t.handoff.MODES[mode])
    keys=list(t.ROUTES)
    if mixed:
        for k in keys[:3]:
            record["observations"][k]={"answer":"yes","reason":"check_as_expected"}
        for k in keys[3:5]:
            record["observations"][k]={"answer":"no","reason":"could_not_reproduce"}
    report={"scope":"private_generated_only_failure_lab","baseline":{"native_same_receipt_reverified":True},
            "controls":[{"id":i,"observed_refusal":r,"outcome":"observed_expected_refusal",
                         "code_reference":{"file":"src/quantai/generated.py","function":f,"first_line":1,"last_line":2}}
                        for i,_,_,r,f,_ in t.lab.CASES]}
    return record,report


@pytest.fixture
def evidence(tmp_path,monkeypatch):
    for name in ("extracted","support","template","handoff","lab"):
        (tmp_path/name).mkdir()
    b=t.handoff.Basis(tmp_path,"a"*40,tmp_path/"archive.zip","b"*64,tmp_path/"extracted","c"*64,
                      tmp_path/"support","d"*64)
    e=t.Evidence(b,tmp_path/"template","e"*64,tmp_path/"record.json","f"*64,
                 tmp_path/"handoff","1"*64,tmp_path/"lab","2"*64)
    monkeypatch.setattr(t,"evidence",lambda x:docs())
    return e


def test_blank_is_all_missing_advisory():
    p=t.build_plan(*docs("blank_template",False))
    assert len(p["issues"])==8
    assert p["priorities"]=={"blocking_declared_reproduction_issue":0,"advisory_scope_clarification":0,
                              "advisory_missing_observation":8}
    assert not any(p["authorization"].values())


def test_mixed_priority_and_exact_specific_route():
    p=t.build_plan(*docs())
    assert len(p["issues"])==5
    assert p["priorities"]["blocking_declared_reproduction_issue"]==2
    assert p["priorities"]["advisory_missing_observation"]==3
    assert p["issues"][0]["priority"].startswith("blocking")
    assert p["issues"][0]["criterion"]=="ledger_mismatch"
    assert p["issues"][0]["generated_lab_control"]=="ledger"
    assert all(x["actual_issue_confirmed"] is False for x in p["issues"])


def test_scope_question_not_confirmed_bug():
    doc,report=docs()
    doc["observations"]["overview"]={"answer":"no","reason":"scope_question"}
    p=t.build_plan(doc,report)
    assert p["priorities"]["advisory_scope_clarification"]==1
    assert p["actual_customer_issues_confirmed"]==0


def test_all_yes_declarations_create_no_issues():
    doc,report=docs()
    doc["mode"]="authorized_local_review_declared"
    for k in doc["observations"]:
        doc["observations"][k]={"answer":"yes","reason":"check_as_expected"}
    p=t.build_plan(doc,report)
    assert p["issues"]==[] and not p["authorization"]["actual_customer_acceptance"]


def test_exact_generated_triage_plan_repeat(evidence,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    result=t.create(evidence,a)
    assert t.create(evidence,b)==result
    assert t.verify(evidence,a,result["plan_proof_sha256"])["verified"]
    raw=(a/t.PLAN).read_bytes()
    assert evidence.copied_record_pin.encode() not in raw and evidence.lab_pin.encode() not in raw
    assert b"ledger_mismatch" in (a/t.GUIDE).read_bytes()
    assert b"triage_generated_review.py replay" in (a/t.GUIDE).read_bytes()
    with pytest.raises(FileExistsError):
        t.create(evidence,a)
    with pytest.raises(ValueError):
        t.verify(evidence,b,"0"*64)


def test_selected_replay_does_not_close_declaration(evidence,tmp_path):
    plan=tmp_path/"plan"
    p=t.create(evidence,plan)
    a,b=tmp_path/"r1",tmp_path/"r2"
    args=(evidence,plan,p["plan_proof_sha256"],"ledger_mismatch")
    result=t.replay(*args,a)
    assert t.replay(*args,b)==result
    assert t.verify_replay(*args,a,result["reproduction_proof_sha256"])["verified"]
    doc=json.loads((a/t.WITNESS).read_bytes())
    assert doc["criterion"]=="ledger_mismatch" and doc["matched_generated_control"]=="ledger"
    assert doc["actual_replay_scope"]=="complete_generated_baseline_and_six_lab_controls"
    assert doc["declaration_resolution"]=="still_unresolved_pending_independent_review"
    assert not result["declaration_resolved"] and not result["actual_customer_issue"]


@pytest.mark.parametrize("issue",["original_journey","unknown","../escape"])
def test_unknown_or_yes_issue_not_replayed(evidence,tmp_path,issue):
    plan=tmp_path/"plan"
    p=t.create(evidence,plan)
    out=tmp_path/"never"
    with pytest.raises(ValueError,match="actual unresolved"):
        t.replay(evidence,plan,p["plan_proof_sha256"],issue,out)
    assert not out.exists()


def test_stale_plan_or_tampered_output_refused(evidence,tmp_path):
    plan=tmp_path/"plan"
    p=t.create(evidence,plan)
    (plan/t.GUIDE).write_bytes(b"changed")
    with pytest.raises(ValueError):
        t.replay(evidence,plan,p["plan_proof_sha256"],"ledger_mismatch",tmp_path/"never")


def test_changed_declaration_refuses_original_plan(evidence,tmp_path,monkeypatch):
    plan=tmp_path/"plan"
    p=t.create(evidence,plan)
    monkeypatch.setattr(t,"evidence",lambda e:docs("blank_template",False))
    with pytest.raises(ValueError,match="differs"):
        t.verify(evidence,plan,p["plan_proof_sha256"])


def test_replay_failure_not_reported_as_success(evidence,tmp_path,monkeypatch):
    plan=tmp_path/"plan"
    p=t.create(evidence,plan)
    doc,report=docs()
    report["baseline"]["native_same_receipt_reverified"]=False
    monkeypatch.setattr(t,"evidence",lambda e:(doc,report))
    with pytest.raises(ValueError,match="reproduction evidence failed"):
        t.replay(evidence,plan,p["plan_proof_sha256"],"ledger_mismatch",tmp_path/"never")
