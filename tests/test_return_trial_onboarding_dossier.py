import json
from dataclasses import replace

import pytest

from quantai.paper.model import canonical
from quantai.research import return_trial_onboarding_dossier as d


def put(path,doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    blob=canonical(doc)+b"\n"
    path.write_bytes(blob)
    return d.paths._sha(blob)


@pytest.fixture
def evidence(tmp_path,monkeypatch):
    rev="a"*40
    s=tmp_path/"support"
    r=tmp_path/"rights"
    x=tmp_path/"extraction"
    sup={"schema":d.support.SCHEMA,"status":"completed_reverified","archive_exact_committed_verified":True,
         "source_tree_exact":True,"trusted_fresh_replay_executed":True,"retained_output_exact_reverified":True,
         "independent_completion_pin_supplied":True,"authorization":dict(d.support.AUTH),
         "runtime":{"isolated_stdlib_probe":"isolated_stdlib_probe_pass"},"next_action":"Generated replay verified."}
    sp=put(s/d.support.JSON,sup)
    challenge={"schema":d.challenges.SCHEMA,"scope":"generated_exercise_no_actual_buyer",
               "technical_gates_completed":8,"observed_human_evaluations":0,
               "actual_buyer_acceptance":"not_established","measured_customer_time":None,
               "gates":[{"id":k,"criterion":v,"outcome":"passed_generated_technical_control"} for k,v in d.challenges.GATES],
               "authorization":dict(d.challenges.AUTH)}
    ch=put(x/"artifacts"/"challenges"/d.challenges.JSON,challenge)
    complete={"schema":"quantai-generated-return-trial-completion-v1","scope":"generated_only_no_buyer",
              "verified":True,"actual_buyer_acceptance":False,"commercial_release":False,"actual_orders":0,
              "challenge_sha256":ch}
    cp=put(x/"artifacts"/"trial-complete.json",complete)
    rights={"schema":d.rights.REPORT,"mode":"generated_example","decision":"withheld_pending_independent_rights_and_owner_review",
            "independently_recomputed_git_facts":{"root_license_filename_status":"missing_root_license_file"},
            "review_routes":{k:{"required_action":v,"decision_status":"evidence_missing_or_issue_unresolved"} for k,v in d.rights.GATES.items()},
            "authorization":dict(d.rights.AUTH)}
    rp=put(r/d.rights.JSON,rights)
    proof={"revision":rev,"checklist_sha256":"c"*64}
    pp=put(r/d.rights.PROOF,proof)
    e=d.Evidence(tmp_path,rev,tmp_path/"archive.zip","b"*64,x,cp,s,sp,tmp_path/"rights-checklist.json","c"*64,r,pp)
    def verify_support(*args):
        return {"verified":True,"status":json.loads((s/d.support.JSON).read_bytes())["status"]}
    def verify_rights(*args):
        return {"verified":True,"legal_clearance":False,"summary_sha256":rp}
    monkeypatch.setattr(d.support,"verify",verify_support)
    monkeypatch.setattr(d.rights,"verify",verify_rights)
    return e


def test_full_generated_chain_never_external_approval(evidence):
    doc,child=d.review(evidence)
    assert doc["internal_technical_readiness"]=="verified_generated_local_trial"
    assert doc["generated_gate_count_verified"]==8
    assert len(doc["checklist"])==15
    assert sum(x["state"]=="blocked_rights_pending" for x in doc["checklist"])==9
    assert doc["actual_human_evaluations"]==0 and doc["actual_buyer_acceptance"]=="not_established"
    assert not any(doc["authorization"].values())
    assert child


def test_uncompleted_support_cannot_advertise_acceptance(evidence):
    s=evidence.support_dir/d.support.JSON
    doc=json.loads(s.read_bytes())
    doc.update(status="partial_unverified",retained_output_exact_reverified=False)
    e=replace(evidence,support_pin=put(s,doc))
    result,child=d.review(e)
    assert result["generated_gate_count_verified"]==0 and child is None
    assert result["internal_technical_readiness"]=="withheld_follow_support_action"


def test_support_chain_false_rejected(evidence):
    s=evidence.support_dir/d.support.JSON
    doc=json.loads(s.read_bytes())
    doc["trusted_fresh_replay_executed"]=False
    e=replace(evidence,support_pin=put(s,doc))
    with pytest.raises(ValueError,match="incomplete support"):
        d.review(e)


def test_tampered_challenge_with_old_pin_rejected(evidence):
    path=evidence.extraction/"artifacts"/"challenges"/d.challenges.JSON
    path.write_bytes(path.read_bytes()+b"tampered")
    with pytest.raises(ValueError):
        d.review(evidence)


def test_forged_customer_acceptance_with_repin_rejected(evidence):
    path=evidence.extraction/"artifacts"/"challenges"/d.challenges.JSON
    doc=json.loads(path.read_bytes())
    doc["actual_buyer_acceptance"]="established"
    child=put(path,doc)
    marker=evidence.extraction/"artifacts"/"trial-complete.json"
    complete=json.loads(marker.read_bytes())
    complete["challenge_sha256"]=child
    e=replace(evidence,completion_pin=put(marker,complete))
    with pytest.raises(ValueError,match="unexpected challenge"):
        d.review(e)


def test_different_rights_revision_refused(evidence):
    p=evidence.rights_dir/d.rights.PROOF
    doc=json.loads(p.read_bytes())
    doc["revision"]="f"*40
    e=replace(evidence,rights_proof_pin=put(p,doc))
    with pytest.raises(ValueError,match="rights evidence scope"):
        d.review(e)


def test_rights_changed_to_clearance_refused(evidence,monkeypatch):
    p=evidence.rights_dir/d.rights.JSON
    doc=json.loads(p.read_bytes())
    doc["authorization"]["commercial_release"]=True
    pin=put(p,doc)
    monkeypatch.setattr(d.rights,"verify",lambda *a:{"verified":True,"legal_clearance":False,"summary_sha256":pin})
    with pytest.raises(ValueError,match="rights evidence scope"):
        d.review(evidence)


def test_same_source_output_and_optional_private_redaction(evidence,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    first=d.create(evidence,a)
    assert d.create(evidence,b,True)["onboarding_sha256"]==first["onboarding_sha256"]
    assert d.verify(evidence,a,first["onboarding_sha256"])["verified"]
    assert d.verify(evidence,b,first["onboarding_sha256"],True)["verified"]
    for name in (d.JSON,d.HTML):
        raw=(a/name).read_bytes()
        assert all(x.encode() not in raw for x in (evidence.revision,evidence.archive_pin,evidence.completion_pin,
                                                  evidence.support_pin,evidence.rights_proof_pin))
        assert b"2026-01-02" not in raw and b"0.019494" not in raw
    assert json.loads((b/d.PROOF).read_bytes())["revision"]==evidence.revision
    with pytest.raises(FileExistsError):
        d.create(evidence,a)
    with pytest.raises(ValueError):
        d.verify(evidence,a,"0"*64)
    with pytest.raises(ValueError):
        d.verify(evidence,b,first["onboarding_sha256"],False)
    (a/d.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        d.verify(evidence,a,first["onboarding_sha256"])


def test_output_inside_source_refused(evidence):
    with pytest.raises(ValueError):
        d.create(evidence,evidence.extraction/"dossier")
