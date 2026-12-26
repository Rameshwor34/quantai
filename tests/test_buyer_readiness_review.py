"""Readiness matrix tests: native generated acceptance, stubbed buyer proof boundary.

The separate buyer kit tests exercise actual archive verification; the
end-to-end CLI rehearsal is separately witnessed with a real pinned archive.
"""
from __future__ import annotations

import json

import pytest

from quantai.research import buyer_readiness_review as review

A = review.acceptance
B = review.buyer
REV = "1"*40
ARCHIVE_PIN = "2"*64
REHEARSAL_PIN = "3"*64


@pytest.fixture
def case(tmp_path,monkeypatch):
    out=tmp_path/"acceptance"
    pin=A.run(out)["completion_sha256"]
    args=(out,pin,tmp_path/"archive.zip",ARCHIVE_PIN,tmp_path/"repo",REV,tmp_path/"rehearsal",REHEARSAL_PIN)
    proof={"verified":True,"archive_sha256":ARCHIVE_PIN,"revision":REV,
           "rehearsal_sha256":REHEARSAL_PIN,"source_commit_provenance_verified":True,
           "generated_completion_sha256":B.EXPECTED_DEMO,"repeat_byte_identical":True,"repeat_files":7,
           "commercial_release_cleared":False,"actual_orders":0}

    def verifier(*called):
        assert called==args[2:]
        return dict(proof)
    monkeypatch.setattr(B,"verify_rehearsal",verifier)
    return tmp_path,args,proof


def test_repeated_exact_review_and_no_sensitive_metrics(case):
    p,args,_=case
    a,b=p/"review-a",p/"review-b"
    first,second=review.create(a,*args),review.create(b,*args)
    assert first==second and first["technical_acceptance"]=="supported_arithmetic_pass"
    assert {x.name:x.read_bytes() for x in a.iterdir()}=={x.name:x.read_bytes() for x in b.iterdir()}
    assert review.verify(a,first["review_sha256"],*args)==first
    body=json.loads((a/review.MANIFEST).read_bytes())
    assert len(body["criteria"])==19
    assert body["buyer_readiness"]=="not_established"
    assert not any(body["authorization"].values())
    rows={x["criterion"]:x for x in body["criteria"]}
    assert rows["kit_repeat"]["status"]=="generated_rehearsal_evidenced"
    assert rows["paired_nav"]["status"]=="engineering_check_pass"
    for key,_,_ in review.FIXED_GATES:
        assert rows[key]["status"]=="missing_external_evidence"
    html=(a/review.HTML).read_bytes()
    assert b"Content-Security-Policy" in html
    for text in (b"SYN_A",b"9647/10",b"20700",b"2024-01-04",b"nav_base_minor",b"<script",b"href=",
                 b"https://",ARCHIVE_PIN.encode(),REHEARSAL_PIN.encode()):
        assert text not in html
    assert b"External sharing and commercial release are not cleared" in html
    with pytest.raises(FileExistsError):
        review.create(a,*args)


def _local_manifest(p,kind,mutator):
    body={"schema":A.INPUT_SCHEMA,"sources":{}}
    for name,(fixture,_) in A.DEMO.items():
        raw=(A.ROOT/fixture).read_bytes()
        if name==kind:
            obj=json.loads(raw)
            mutator(obj)
            raw=A.canonical(obj)+b"\n"
        file=p/(name+".json")
        file.write_bytes(raw)
        body["sources"][name]={"file":file.name,"sha256":B.sha(raw),"source_class":"unknown-source"}
    manifest=p/"input.json"
    raw=A.canonical(body)+b"\n"
    manifest.write_bytes(raw)
    return manifest,B.sha(raw)


@pytest.mark.parametrize("kind,mutator,criterion",[
    ("nav",lambda obj:obj["rows"].pop(1),"paired_nav"),
    ("ledger",lambda obj:obj["closing"].update(cash="964.8"),"executed_ledger"),
    ("portfolio",lambda obj:obj["positions"][0].update(mark=None),"valuation"),
])
def test_local_blocked_source_does_not_inherit_generated_package_pass(case,kind,mutator,criterion):
    p,args,_=case
    m,pin=_local_manifest(p,kind,mutator)
    local=p/"local"
    result=A.run(local,m,pin)
    local_args=(local,result["completion_sha256"],*args[2:])
    out=p/"review"
    result=review.create(out,*local_args,original_manifest=m,original_pin=pin)
    assert result["technical_acceptance"]=="withheld_or_mismatch"
    data=json.loads((out/review.MANIFEST).read_bytes())
    assert data["acceptance_source_mode"]=="local_user_asserted_sources"
    rows={x["criterion"]:x for x in data["criteria"]}
    assert rows[criterion]["status"]=="engineering_check_withheld"
    assert rows["kit_repeat"]["status"]=="generated_rehearsal_evidenced"
    assert rows["source_rights"]["status"]=="missing_external_evidence"
    if kind=="portfolio":
        assert rows["stress"]["status"]=="engineering_check_withheld"
    assert review.verify(out,result["review_sha256"],*local_args,original_manifest=m,original_pin=pin)["verified"]


@pytest.mark.parametrize("field,value",[
    ("verified",False),("archive_sha256","0"*64),("rehearsal_sha256","0"*64),("revision","0"*40),
    ("source_commit_provenance_verified",False),("generated_completion_sha256","0"*64),
    ("repeat_byte_identical",False),("repeat_files",6),("commercial_release_cleared",True),("actual_orders",1),
])
def test_wrong_buyer_proof_never_creates_report(case,field,value):
    p,args,proof=case
    proof[field]=value
    with pytest.raises(ValueError):
        review.create(p/"review",*args)
    assert not (p/"review").exists()


@pytest.mark.parametrize("mutation",["extra","missing","html","manifest","resealed","subdir"])
def test_output_tamper(case,mutation):
    p,args,_=case
    out=p/"review"
    pin=review.create(out,*args)["review_sha256"]
    if mutation=="extra":
        (out/"extra").write_bytes(b"x")
    elif mutation=="missing":
        (out/review.HTML).unlink()
    elif mutation=="html":
        (out/review.HTML).write_bytes(b"<script>")
    elif mutation=="subdir":
        (out/"dir").mkdir()
    else:
        (out/review.MANIFEST).write_bytes(b"{}")
        if mutation=="resealed":
            pin=B.sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        review.verify(out,pin,*args)


@pytest.mark.parametrize("mutation",["extra","missing","tamper","pin"])
def test_native_acceptance_tamper_no_output(case,mutation):
    p,args,_=case
    path=args[0]
    if mutation=="extra":
        (path/"private").write_bytes(b"x")
    elif mutation=="missing":
        (path/"ledger-receipt.json").unlink()
    elif mutation=="tamper":
        (path/"nav-receipt.json").write_bytes(b"{}")
    else:
        args=(args[0],"0"*64,*args[2:])
    with pytest.raises((ValueError,OSError)):
        review.create(p/"review",*args)
    assert not (p/"review").exists()


def test_partial_output_does_not_verify(case,monkeypatch):
    p,args,_=case
    original=review.write_receipt

    def fail(path,blob):
        if path.name==review.MANIFEST:
            raise OSError("injected failure")
        original(path,blob)
    monkeypatch.setattr(review,"write_receipt",fail)
    with pytest.raises(OSError):
        review.create(p/"review",*args)
    assert (p/"review"/review.HTML).exists()
    assert not (p/"review"/review.MANIFEST).exists()
    with pytest.raises(OSError):
        review.verify(p/"review","0"*64,*args)


def test_midreview_acceptance_mutation_detected(case,monkeypatch):
    p,args,proof=case

    def corrupt(*called):
        (args[0]/"nav-receipt.json").write_bytes(b"{}")
        return proof
    monkeypatch.setattr(B,"verify_rehearsal",corrupt)
    with pytest.raises(ValueError):
        review.create(p/"review",*args)
    assert not (p/"review").exists()


@pytest.mark.parametrize("kw",[{"original_manifest":"secret"},{"original_pin":"0"*64}])
def test_original_source_pair_must_be_complete(case,kw):
    p,args,_=case
    with pytest.raises(ValueError):
        review.create(p/"review",*args,**kw)
    assert not (p/"review").exists()
