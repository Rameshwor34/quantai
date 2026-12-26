"""Local preview cross-evidence contract tests; native verifier boundary stand-ins.

The real native generated sources are separately exercised end-to-end via CLI.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from quantai.research import buyer_share_preview as preview

ROOT=Path(__file__).resolve().parents[1]
B=preview.buyer
R=preview.readiness
C=preview.capability
U=preview.ux
REV="1"*40
ARCHIVE="2"*64
ACCEPTANCE="3"*64
REHEARSAL="4"*64


def put(path,body):
    raw=preview.canonical(body)+b"\n"
    path.write_bytes(raw)
    return B.sha(raw)


@pytest.fixture
def case(tmp_path,monkeypatch):
    p=tmp_path
    rd,cd=p/"readiness",p/"capability"
    rd.mkdir()
    cd.mkdir()
    status={"paired_nav":"validated_local_arithmetic","executed_ledger":"matched_declared_snapshots",
            "valuation":"complete_descriptive","stress":"complete_descriptive_sensitivity",
            "stress_reviewer":"original_pinned_sources_recomputed"}
    r={"schema":R.SCHEMA,"buyer_readiness":"not_established","technical_acceptance":"supported_arithmetic_pass",
       "authorization":dict(R.AUTHORIZATION),"acceptance_source_mode":"generated_fixture_rehearsal",
       "evidence_commitments":{"acceptance_sha256":ACCEPTANCE,"archive_sha256":ARCHIVE,
                                "rehearsal_sha256":REHEARSAL,"kit_revision":REV},"criteria":R._matrix(status)}
    c={"schema":C.SCHEMA,"scope":"generated_offline_capability_evidence_only","archive_sha256":ARCHIVE,
       "revision":REV,"all_trials_independently_verified_equal":True,"authorization":dict(C.AUTHORIZATION),
       "measurement_scope":"separate_nonreproducible_observations_not_hashed_here","repetitions":3,
       "exact_trial_evidence":{"generated_completion_sha256":ACCEPTANCE,"rehearsal_sha256":REHEARSAL},
       "logical_retained_bytes":{"each_trial_tree":210,"each_extracted_source_tree":100,
                                  "each_native_receipt_set":50,"each_rehearsal_manifest":10,"all_trial_trees":630}}
    pp,oo=p/"protocol.json",p/"observations.json"
    pp.write_bytes((ROOT/"scripts/fixtures/ux_task_protocol_demo.json").read_bytes())
    oo.write_bytes((ROOT/"scripts/fixtures/ux_task_observations_demo.json").read_bytes())
    u=json.loads(U.receipt_bytes(pp.read_bytes(),oo.read_bytes()))
    uf=p/"ux.json"
    sp=p/"policy.json"
    sp.write_bytes((ROOT/"reports/commercial_source_policy.json").read_bytes())
    pins={"acceptance":ACCEPTANCE,"archive":ARCHIVE,"rehearsal":REHEARSAL,
          "readiness":put(rd/R.MANIFEST,r),"capability":put(cd/C.COMPLETE,c),"ux_receipt":put(uf,u),
          "ux_protocol":B.sha(pp.read_bytes()),"ux_observations":B.sha(oo.read_bytes()),
          "source_policy":B.sha(sp.read_bytes())}
    body={"schema":preview.INPUT,"scope":"generated_only_local_preview_no_external_shipment",
          "revision":REV,"pins":pins}
    manifest=p/"manifest.json"
    pin=put(manifest,body)
    e=preview.Evidence(manifest,pin,rd,p/"acceptance",p/"archive.zip",p/"repo",p/"rehearsal",cd,uf,pp,oo,sp)

    def verify_r(directory,expected,*args):
        assert directory==rd and expected==pins["readiness"]
        assert args==(e.acceptance_dir,ACCEPTANCE,e.archive,ARCHIVE,e.repo,REV,e.rehearsal_dir,REHEARSAL)
        return {"verified":True,"review_sha256":expected,"commercial_release_cleared":False,
                "external_sharing_cleared":False}

    def verify_c(archive,expected,repo,revision,directory,outpin):
        assert (archive,expected,repo,revision,directory,outpin)==(e.archive,ARCHIVE,e.repo,REV,cd,pins["capability"])
        return {"verified":True,"capability_receipt_sha256":outpin,"commercial_release_cleared":False,
                "external_sharing_cleared":False,"operational_observation_authenticity_verified":False,
                "observation_structure_and_summary_verified":True}

    monkeypatch.setattr(R,"verify",verify_r)
    monkeypatch.setattr(C,"verify",verify_c)
    return p,e,r,c,u,body


def test_exact_preview_repeat_privacy_scope(case):
    p,e,_,_,_,_=case
    a,b=p/"a",p/"b"
    x,y=preview.create(a,e),preview.create(b,e)
    assert x==y
    assert (a/preview.PROOF).read_bytes()==(b/preview.PROOF).read_bytes()
    assert {f.name:f.read_bytes() for f in (a/preview.PREVIEW).iterdir()}=={
        f.name:f.read_bytes() for f in (b/preview.PREVIEW).iterdir()}
    assert preview.verify(a,x["private_proof_sha256"],e)==x
    data=json.loads((a/preview.PREVIEW/preview.JSON).read_bytes())
    assert data["buyer_readiness"]=="not_established"
    assert not any(data["authorization"].values())
    assert data["capability"]["logical_bytes_per_trial_tree"]==210
    assert data["ux"]["tasks"]["buyer_readiness"]["synthetic_exercise_scope"]=="no_exercise_attempts"
    for f in (a/preview.PREVIEW).iterdir():
        raw=f.read_bytes()
        for forbidden in (REV,ARCHIVE,ACCEPTANCE,REHEARSAL,e.manifest_sha256,"P101","9647/10","source_policy_sha256",
                          "elapsed_wall_ns","median_baseline_minus_quantai_ms","https://","<script"):
            assert forbidden.encode() not in raw
    assert B.sha((a/preview.PREVIEW/preview.HTML).read_bytes()) in (a/preview.PROOF).read_text()
    with pytest.raises(FileExistsError):
        preview.create(a,e)


@pytest.mark.parametrize("target,mutation",[
    ("r",lambda d:d.update(technical_acceptance="withheld_or_mismatch")),
    ("r",lambda d:d.update(buyer_readiness="approved")),
    ("r",lambda d:d["authorization"].update(external_sharing=True)),
    ("r",lambda d:d["criteria"].pop()),
    ("r",lambda d:d["criteria"][0].update(status="missing_external_evidence")),
    ("r",lambda d:d["evidence_commitments"].update(acceptance_sha256="0"*64)),
    ("c",lambda d:d.update(scope="production")),
    ("c",lambda d:d.update(revision="0"*40)),
    ("c",lambda d:d.update(archive_sha256="0"*64)),
    ("c",lambda d:d["exact_trial_evidence"].update(rehearsal_sha256="0"*64)),
    ("c",lambda d:d["exact_trial_evidence"].update(generated_completion_sha256="0"*64)),
    ("c",lambda d:d.update(all_trials_independently_verified_equal=False)),
    ("c",lambda d:d["logical_retained_bytes"].update(all_trial_trees=0)),
    ("c",lambda d:d.update(repetitions=0)),
    ("u",lambda d:d.update(mode="authorized_local_design_partner")),
    ("u",lambda d:d.update(duration_basis="measured")),
    ("u",lambda d:d["authorization"].update(customer_adoption=True)),
    ("u",lambda d:d["task_results"]["paired_nav"]["paired_conditional_timing"].update(measurement_scope="actual")),
    ("u",lambda d:d["task_results"].pop("buyer_readiness")),
    ("u",lambda d:d.update(protocol_sha256="0"*64)),
])
def test_cross_evidence_semantics_reject_consistent_looking_wrong_evidence(case,target,mutation):
    _,e,r,c,u,body=case
    mutation({"r":r,"c":c,"u":u}[target])
    # Direct native-verified-body boundary test. Native recomputation is separately verified.
    source=preview.policy.load_policy(e.source_policy)
    with pytest.raises((ValueError,KeyError)):
        preview._rows(r,c,u,source,REV,body["pins"])


@pytest.mark.parametrize("mutation",["extra","missing","html","json","proof","resealed","directory"])
def test_preview_tamper(case,mutation):
    p,e,*_=case
    out=p/"out"
    pin=preview.create(out,e)["private_proof_sha256"]
    if mutation=="extra":
        (out/"extra").write_bytes(b"x")
    elif mutation=="missing":
        (out/preview.PREVIEW/preview.JSON).unlink()
    elif mutation=="html":
        (out/preview.PREVIEW/preview.HTML).write_bytes(b"<script>")
    elif mutation=="json":
        (out/preview.PREVIEW/preview.JSON).write_bytes(b"{}")
    elif mutation=="directory":
        (out/preview.PREVIEW/"extra").mkdir()
    else:
        (out/preview.PROOF).write_bytes(b"{}")
        if mutation=="resealed":
            pin=B.sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        preview.verify(out,pin,e)


@pytest.mark.parametrize("kind",["readiness","capability","ux","policy","manifest"])
def test_input_pin_tamper_no_output(case,kind):
    p,e,*_=case
    f={"readiness":e.readiness_dir/R.MANIFEST,"capability":e.capability_dir/C.COMPLETE,
       "ux":e.ux_receipt,"policy":e.source_policy,"manifest":e.manifest}[kind]
    f.write_bytes(b"{}")
    with pytest.raises(ValueError):
        preview.create(p/"out",e)
    assert not (p/"out").exists()


def test_native_ux_resealed_false_claim_rejected(case):
    from dataclasses import replace
    p,e,_,_,u,body=case
    u["task_results"]["paired_nav"]["paired_success"]["joint_attempts"]=99
    body["pins"]["ux_receipt"]=put(e.ux_receipt,u)
    new=replace(e,manifest_sha256=put(e.manifest,body))
    with pytest.raises(ValueError):
        preview.create(p/"out",new)
    assert not (p/"out").exists()


def test_partial_proof_write_failure(case,monkeypatch):
    p,e,*_=case
    original=preview.write_receipt
    def fail(path,blob):
        if path.name==preview.PROOF:
            raise OSError("injected partial failure")
        original(path,blob)
    monkeypatch.setattr(preview,"write_receipt",fail)
    out=p/"out"
    with pytest.raises(OSError):
        preview.create(out,e)
    assert (out/preview.PREVIEW/preview.HTML).exists()
    assert not(out/preview.PROOF).exists()
    with pytest.raises(OSError):
        preview.verify(out,"0"*64,e)
