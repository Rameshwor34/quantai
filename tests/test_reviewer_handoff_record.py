import json

import pytest

from quantai.paper.model import canonical
from quantai.research import reviewer_handoff_record as m


@pytest.fixture
def basis(tmp_path,monkeypatch):
    extraction=tmp_path/"extraction"
    support=tmp_path/"support"
    extraction.mkdir()
    support.mkdir()
    b=m.Basis(tmp_path,"a"*40,tmp_path/"archive.zip","b"*64,extraction,"c"*64,support,"d"*64)
    private={"revision":b.revision,"archive_pin":b.archive_pin,"completion_pin":b.completion_pin,
             "support_pin":b.support_pin,"challenge_pin":"e"*64}
    identifier=m.paths._sha(canonical(private))
    monkeypatch.setattr(m,"baseline",lambda x:(private,identifier))
    return b,identifier


def put(path,doc):
    raw=canonical(doc)+b"\n"
    path.write_bytes(raw)
    return m.paths._sha(raw)


def example(identifier,mode="generated_example"):
    doc=m.template(identifier)
    doc.update(mode=mode,permission_declaration=m.MODES[mode])
    keys=list(m.ACTIONS)
    for k in keys[:3]:
        doc["observations"][k]={"answer":"yes","reason":"check_as_expected"}
    for k in keys[3:5]:
        doc["observations"][k]={"answer":"no","reason":"could_not_reproduce"}
    return doc


def test_blank_template_has_no_review_claim(basis,tmp_path):
    b,identifier=basis
    dest=tmp_path/"template"
    first=m.prepare(b,dest)
    assert m.prepare(b,tmp_path/"repeat")==first
    assert m.verify_template(b,dest,first["template_proof_sha256"])["verified"]
    doc=json.loads((dest/m.TEMPLATE).read_bytes())
    assert doc==m.template(identifier)
    assert all(x["answer"]=="unobserved" for x in doc["observations"].values())
    assert doc["permission_declaration"]=="not_declared"


def test_mixed_generated_record_exact_followups(basis,tmp_path):
    b,identifier=basis
    td=tmp_path/"template"
    tp=m.prepare(b,td)["template_proof_sha256"]
    record=tmp_path/"copy.json"
    rp=put(record,example(identifier))
    a,bdir=tmp_path/"a",tmp_path/"b"
    args=(b,td,tp,record,rp)
    result=m.create_record(*args,a)
    assert m.create_record(*args,bdir)==result
    assert m.verify_record(*args,a,result["record_proof_sha256"])["verified"]
    doc=json.loads((a/m.RECEIPT).read_bytes())
    assert doc["declared_counts"]=={"yes":3,"no":2,"unobserved":3}
    assert len(doc["unresolved_followups"])==5 and doc["record_state"]=="synthetic_assigned_example_only"
    assert doc["verified_human_evidence_count"]==0 and doc["actual_buyer_evidence"]=="not_established"
    assert not any(doc["authorization"].values())
    assert b"could_not_reproduce" in (a/m.FOLLOWUP).read_bytes()
    assert rp.encode() not in (a/m.RECEIPT).read_bytes()
    with pytest.raises(FileExistsError):
        m.create_record(*args,a)
    (a/m.FOLLOWUP).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        m.verify_record(*args,a,result["record_proof_sha256"])


def test_blank_copy_remains_unobserved(basis):
    _,identifier=basis
    doc=m.parse_record(canonical(m.template(identifier)),identifier)
    result=m.summarize(doc)
    assert result["declared_counts"]=={"yes":0,"no":0,"unobserved":8}
    assert result["record_state"]=="not_reviewed"


def test_future_declaration_never_promoted_to_customer_evidence(basis):
    _,identifier=basis
    doc=example(identifier,"authorized_local_review_declared")
    for k in doc["observations"]:
        doc["observations"][k]={"answer":"yes","reason":"check_as_expected"}
    parsed=m.parse_record(canonical(doc),identifier)
    result=m.summarize(parsed)
    assert result["declared_all_yes"] is True and result["verified_human_evidence_count"]==0
    assert result["record_state"]=="manual_declarations_pending_independent_review"
    assert not result["authorization"]["consent_independently_verified"]
    assert not result["authorization"]["actual_customer_acceptance"]


@pytest.mark.parametrize("mutation",["extra","pii","missing","wrong_reason","wrong_mode","missing_consent","wrong_template",
                                     "blank_claim","boolean","notes","duration"])
def test_strict_record_refuses_extra_or_conflicting_fields(basis,mutation):
    _,identifier=basis
    doc=example(identifier)
    key=next(iter(doc["observations"]))
    if mutation=="extra":
        doc["extra"]=True
    elif mutation=="pii":
        doc["name"]="synthetic_name_not_allowed"
    elif mutation=="missing":
        del doc["observations"][key]
    elif mutation=="wrong_reason":
        doc["observations"][key]={"answer":"yes","reason":"could_not_reproduce"}
    elif mutation=="wrong_mode":
        doc["mode"]="real_customer"
    elif mutation=="missing_consent":
        doc["mode"]="authorized_local_review_declared"
    elif mutation=="wrong_template":
        doc["template_id"]="0"*64
    elif mutation=="blank_claim":
        doc.update(mode="blank_template",permission_declaration="not_declared")
    elif mutation=="boolean":
        doc["observations"][key]["answer"]=True
    elif mutation=="notes":
        doc["observations"][key]["notes"]="not allowed"
    elif mutation=="duration":
        doc["observations"][key]["elapsed_ms"]=42
    with pytest.raises(ValueError):
        m.parse_record(canonical(doc),identifier)


def test_wrong_template_pin_and_original_template_refuse(basis,tmp_path):
    b,identifier=basis
    td=tmp_path/"template"
    tp=m.prepare(b,td)["template_proof_sha256"]
    with pytest.raises(ValueError):
        m.verify_template(b,td,"0"*64)
    with pytest.raises(ValueError):
        m.create_record(b,td,tp,td/m.TEMPLATE,m.paths._sha((td/m.TEMPLATE).read_bytes()),tmp_path/"never")
    record=tmp_path/"copy.json"
    rp=put(record,example(identifier))
    with pytest.raises(ValueError):
        m.create_record(b,td,tp,record,"0"*64,tmp_path/"never")
    (td/m.INSTRUCTIONS).write_bytes(b"changed")
    with pytest.raises(ValueError):
        m.create_record(b,td,tp,record,rp,tmp_path/"never")


def test_record_size_bound(basis):
    _,identifier=basis
    with pytest.raises(ValueError):
        m.parse_record(b" "* (m.CAP+1),identifier)
