"""Generated SDK archive privacy gate, non-destructive local inspection only."""
import copy
import hashlib
import json
import runpy
from pathlib import Path

import pytest

from quantai import sdk_job_archive as archive
from quantai.sdk_archive_lifecycle import SCHEMA, review

ROOT=Path(__file__).parent


def pin(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture(scope="module")
def redacted(tmp_path_factory):
    root=tmp_path_factory.mktemp("generated-archive")
    gen=runpy.run_path(str(ROOT/"test_sdk_job_archive.py"))["generated"]
    _,_,source,completion=gen(root/"case",private=False)
    path=root/"archive.zip"
    result=archive.pack(source,completion,path)
    return path,result["archive_sha256"]


@pytest.fixture(scope="module")
def private(tmp_path_factory):
    root=tmp_path_factory.mktemp("generated-private-archive")
    gen=runpy.run_path(str(ROOT/"test_sdk_job_archive.py"))["generated"]
    _,_,source,completion=gen(root/"case",private=True)
    path=root/"archive.zip"
    result=archive.pack(source,completion,path,allow_private=True)
    return path,result["archive_sha256"]


def plan(sha):
    primary={"copy_alias":"primary","kind":"primary_archive","state":"present","archive_sha256":sha,
             "copy_deadline_utc":"2026-02-01T00:00:00Z","storage_control":"owner_declared_encrypted_at_rest_and_restricted_access",
             "storage_evidence_sha256":"a"*64,"storage_reviewed_at_utc":"2026-01-10T00:00:00Z",
             "deletion_declared_at_utc":None,"deletion_evidence_sha256":None}
    backup={**primary,"copy_alias":"backup","kind":"backup_archive","copy_deadline_utc":"2026-01-21T00:00:00Z"}
    return {"schema":SCHEMA,"scope":"generated_only","archive_sha256":sha,"as_of_utc":"2026-01-12T00:00:00Z",
            "created_at_utc":"2026-01-02T00:00:00Z","retention_deadline_utc":"2026-02-01T00:00:00Z",
            "purpose":"internal_validation_review","copy_inventory_review":"owner_declared_complete",
            "derived_and_raw_inventory_review":"owner_declared_separately_accounted",
            "legal_hold":{"state":"none_declared","record_sha256":None},"copies":[primary,backup],
            "proposed_export":{"archive_sha256":sha,"recipient_alias":"fixture-reviewer",
                               "recipient_type":"internal_named_reviewer","purpose":"internal_validation_review",
                               "classification":"redacted_confidential","approved_at_utc":"2026-01-11T00:00:00Z",
                               "expires_at_utc":"2026-01-16T00:00:00Z","consent_record_sha256":"b"*64,
                               "transport_control":"owner_declared_encrypted_transport","transport_evidence_sha256":"c"*64,
                               "recipient_retention_deadline_utc":"2026-01-16T00:00:00Z"}}


def run(case,doc=None,allow=False):
    path,sha=case
    doc=plan(sha) if doc is None else doc
    raw=json.dumps(doc,sort_keys=True).encode()
    return review(path,sha,raw,pin(raw),allow_private_native=allow)


def test_review_candidate_never_authorizes_or_changes_archive(redacted):
    path,sha=redacted
    before=path.read_bytes()
    report=run(redacted)
    assert report["classification"]=="redacted_confidential"
    assert report["export_review_status"]=="declared_review_candidate_only"
    assert report["retention_blockers"]==report["consent_blockers"]==[]
    for key in ("storage_encryption_verified","access_controls_verified","inventory_completeness_verified",
                "consent_authenticity_verified","physical_deletion_verified","external_sharing_authorized",
                "external_sharing_performed","deletion_performed","other_copy_identity_verified"):
        assert report[key] is False
    assert path.read_bytes()==before and report==run(redacted)


@pytest.mark.parametrize("kind",["missing_consent","wrong_archive","wrong_purpose","wrong_class","expired","unknown_transport"])
def test_exact_consent_boundaries(redacted,kind):
    doc=plan(redacted[1])
    req=doc["proposed_export"]
    if kind=="missing_consent":
        doc["proposed_export"]=None
    elif kind=="wrong_archive":
        req["archive_sha256"]="e"*64
    elif kind=="wrong_purpose":
        req["purpose"]="operator_support"
    elif kind=="wrong_class":
        req["classification"]="private_native_aggregate"
    elif kind=="expired":
        doc["as_of_utc"]="2026-01-16T00:00:00Z"
    else:
        req.update(transport_control="unknown",transport_evidence_sha256=None)
    report=run(redacted,doc)
    assert report["export_review_status"]=="blocked_pending_owner_review"
    assert report["consent_blockers"]


def test_private_native_requires_read_opt_in_and_matching_consent(private):
    with pytest.raises(ValueError):
        run(private)
    doc=plan(private[1])
    assert run(private,doc,True)["export_review_status"]=="blocked_pending_owner_review"
    doc["proposed_export"]["classification"]="private_native_aggregate"
    assert run(private,doc,True)["export_review_status"]=="declared_review_candidate_only"
    assert not run(private,doc,True)["external_sharing_authorized"]


@pytest.mark.parametrize("kind",["unknown_inventory","unknown_derived","stale_storage","unknown_storage","unknown_backup","hold"])
def test_retention_storage_and_inventory_refusals(redacted,kind):
    doc=plan(redacted[1])
    backup=doc["copies"][1]
    if kind=="unknown_inventory":
        doc["copy_inventory_review"]="unknown"
    elif kind=="unknown_derived":
        doc["derived_and_raw_inventory_review"]="unknown"
    elif kind=="stale_storage":
        backup["storage_reviewed_at_utc"]="2026-01-02T00:00:00Z"
    elif kind=="unknown_storage":
        backup.update(storage_control="unknown",storage_evidence_sha256=None,storage_reviewed_at_utc=None)
    elif kind=="unknown_backup":
        backup.update(state="unknown",storage_control=None,storage_evidence_sha256=None,storage_reviewed_at_utc=None)
    else:
        doc["legal_hold"]={"state":"unknown","record_sha256":None}
    report=run(redacted,doc)
    assert report["retention_blockers"] and report["export_review_status"]=="blocked_pending_owner_review"


def test_expired_backup_manual_review_and_legal_hold_never_delete(redacted):
    doc=plan(redacted[1])
    doc["as_of_utc"]="2026-01-21T00:00:00Z"
    before=redacted[0].read_bytes()
    report=run(redacted,doc)
    assert report["due_copy_aliases"]==["backup"]
    assert report["manual_deletion_review_status"]=="manual_copy_deletion_review_only"
    doc["legal_hold"]={"state":"active_declared","record_sha256":"d"*64}
    held=run(redacted,doc)
    assert held["manual_deletion_review_status"]=="hold_requires_owner_review_no_deletion"
    assert not held["deletion_performed"] and redacted[0].read_bytes()==before


def test_owner_declared_deletion_is_not_physical_proof(redacted):
    doc=plan(redacted[1])
    doc["as_of_utc"]="2026-01-23T00:00:00Z"
    doc["copies"][1].update(state="deletion_declared",storage_control=None,storage_evidence_sha256=None,
                           storage_reviewed_at_utc=None,deletion_declared_at_utc="2026-01-22T00:00:00Z",
                           deletion_evidence_sha256="d"*64)
    report=run(redacted,doc)
    row=report["copy_inventory"][1]
    assert row["late_deletion_declared"] and not row["physical_deletion_verified"] and not row["retention_due"]


@pytest.mark.parametrize("kind",["duplicate","unbound_copy","too_long","wrong_pin","future_review","invalid_primary","public"])
def test_malformed_plan_fails_closed(redacted,kind):
    doc=plan(redacted[1])
    if kind=="duplicate":
        doc["copies"].append(copy.deepcopy(doc["copies"][1]))
    elif kind=="unbound_copy":
        doc["copies"][1]["archive_sha256"]="e"*64
    elif kind=="too_long":
        doc["retention_deadline_utc"]="2026-03-01T00:00:00Z"
    elif kind=="wrong_pin":
        doc["archive_sha256"]="e"*64
    elif kind=="future_review":
        doc["copies"][1]["storage_reviewed_at_utc"]="2026-01-20T00:00:00Z"
    elif kind=="invalid_primary":
        doc["copies"][0]["kind"]="backup_archive"
    elif kind=="public":
        doc["proposed_export"]["recipient_type"]="public"
    with pytest.raises(ValueError):
        run(redacted,doc)


def test_plan_pin_mismatch(redacted):
    raw=json.dumps(plan(redacted[1])).encode()
    with pytest.raises(ValueError):
        review(redacted[0],redacted[1],raw,"d"*64)


def test_cli_redacted_private_receipt_verified_no_overwrite(redacted,tmp_path):
    import subprocess
    import sys

    path,sha=redacted
    original=path.read_bytes()
    raw=json.dumps(plan(sha),sort_keys=True).encode()
    plan_path=tmp_path/"plan.json"
    plan_path.write_bytes(raw)
    script=ROOT.parent/"scripts/audit_sdk_archive_lifecycle.py"
    cmd=[sys.executable,"-I","-B",str(script),"--archive",str(path),"--archive-sha256",sha,
         "--plan",str(plan_path),"--plan-sha256",pin(raw)]
    r=subprocess.run(cmd,check=True,capture_output=True,text=True)
    assert "fixture-reviewer" not in r.stdout and sha not in r.stdout and "copy_alias" not in r.stdout
    summary=json.loads(r.stdout)
    assert not summary["external_sharing_authorized"]
    private_receipt=tmp_path/"lifecycle-receipt.json"
    result=subprocess.run([*cmd,"--write-private-receipt",str(private_receipt)],check=True,capture_output=True)
    assert pin(private_receipt.read_bytes())==summary["receipt_sha256"]==json.loads(result.stdout)["receipt_sha256"]
    verify=[*cmd,"--verify-private-receipt",str(private_receipt),"--expected-receipt-sha256",summary["receipt_sha256"]]
    assert subprocess.run(verify,capture_output=True).returncode==0
    assert subprocess.run([*cmd,"--write-private-receipt",str(private_receipt)],capture_output=True).returncode==2
    assert path.read_bytes()==original
