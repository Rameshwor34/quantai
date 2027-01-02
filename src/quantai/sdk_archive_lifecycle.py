"""Local, non-destructive privacy lifecycle review of an exact SDK job archive.

Never transfers, encrypts, deletes, restores or attests storage. A declared
review candidate is not authorization for any operation or external sharing.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import timedelta
from pathlib import Path

from quantai import sdk_job_archive as archives
from quantai.data import private_market_ohlcv as market

SCHEMA="quantai-local-sdk-archive-lifecycle-plan-v1"
MAX_PLAN_BYTES=64*1024
MAX_COPIES=32
MAX_RETENTION=timedelta(days=30)
MAX_REVIEW_AGE=timedelta(days=7)
MAX_CONSENT=timedelta(days=7)
ALIAS=re.compile(r"[a-z][a-z0-9-]{0,47}\Z",re.ASCII)
PURPOSES=("internal_validation_review","operator_support","independent_reviewer_validation")


def _need(condition,message):
    if not condition:
        raise ValueError(message)


def _keys(value,expected):
    _need(type(value) is dict and set(value)==set(expected),"invalid exact lifecycle record")
    return value


def _alias(value):
    _need(type(value) is str and ALIAS.fullmatch(value) is not None,"bounded pseudonymous alias required")
    return value


def _digest(value):
    _need(type(value) is str and market.SHA.fullmatch(value) is not None,"independent record SHA-256 required")
    return value


def _stamp(value):
    return market._stamp(value)


def _parse(plan,pin):
    market._pin(plan,pin,MAX_PLAN_BYTES)
    try:
        raw=json.loads(plan.decode("ascii"),object_pairs_hook=market._object,parse_constant=market._bad)
    except (ValueError,UnicodeDecodeError,RecursionError) as exc:
        raise ValueError("invalid bounded lifecycle plan") from exc
    return _keys(raw,{
        "schema","scope","archive_sha256","as_of_utc","created_at_utc","retention_deadline_utc",
        "purpose","copy_inventory_review","derived_and_raw_inventory_review","legal_hold","copies",
        "proposed_export",
    })


def _copy(record,archive_pin,created,deadline,now):
    row=_keys(record,{"copy_alias","kind","state","archive_sha256","copy_deadline_utc",
                      "storage_control","storage_evidence_sha256","storage_reviewed_at_utc",
                      "deletion_declared_at_utc","deletion_evidence_sha256"})
    _alias(row["copy_alias"])
    _need(row["kind"] in ("primary_archive","backup_archive","additional_archive")
          and row["state"] in ("present","unknown","deletion_declared")
          and _digest(row["archive_sha256"])==archive_pin,"invalid copy role, state or archive identity")
    due=_stamp(row["copy_deadline_utc"])
    _need(created<due<=deadline,"copy expiry must be within archive retention")
    control=row["storage_control"]
    if row["state"]=="present":
        _need(row["deletion_declared_at_utc"] is None and row["deletion_evidence_sha256"] is None,
              "present copy cannot carry deletion declaration")
        if control=="owner_declared_encrypted_at_rest_and_restricted_access":
            _digest(row["storage_evidence_sha256"])
            reviewed=_stamp(row["storage_reviewed_at_utc"])
            _need(created<=reviewed<=now,"storage evidence clock invalid")
            protection="declared_current" if now-reviewed<=MAX_REVIEW_AGE else "declared_stale"
        else:
            _need(control=="unknown" and row["storage_evidence_sha256"] is None
                  and row["storage_reviewed_at_utc"] is None,"invalid unresolved storage declaration")
            protection="unknown"
        deletion=None
    else:
        _need(control is None and row["storage_evidence_sha256"] is None
              and row["storage_reviewed_at_utc"] is None,"nonpresent copy cannot assert active storage")
        protection="not_applicable_to_declared_state"
        if row["state"]=="deletion_declared":
            _digest(row["deletion_evidence_sha256"])
            deletion=_stamp(row["deletion_declared_at_utc"])
            _need(created<=deletion<=now,"invalid declared deletion clock")
        else:
            _need(row["deletion_declared_at_utc"] is None and row["deletion_evidence_sha256"] is None,
                  "unknown copy cannot carry deletion evidence")
            deletion=None
    return {"copy_alias":row["copy_alias"],"kind":row["kind"],"state":row["state"],
            "retention_due":row["state"]!="deletion_declared" and due<=now,
            "deadline_utc":row["copy_deadline_utc"],"storage_status":protection,
            "late_deletion_declared":deletion is not None and deletion>due,
            "physical_deletion_verified":False}


def _hold(value):
    row=_keys(value,{"state","record_sha256"})
    _need(row["state"] in ("none_declared","active_declared","unknown"),"invalid legal hold state")
    if row["state"]=="active_declared":
        _digest(row["record_sha256"])
    else:
        _need(row["record_sha256"] is None,"unexpected hold evidence")
    return row["state"]


def _export(request,archive_pin,classification,purpose,created,deadline,now):
    if request is None:
        return None,["no_export_consent_declared"]
    row=_keys(request,{"archive_sha256","recipient_alias","recipient_type","purpose",
                       "classification","approved_at_utc","expires_at_utc","consent_record_sha256",
                       "transport_control","transport_evidence_sha256","recipient_retention_deadline_utc"})
    _alias(row["recipient_alias"])
    _digest(row["archive_sha256"])
    _digest(row["consent_record_sha256"])
    _need(row["recipient_type"] in ("internal_named_reviewer","independent_named_reviewer")
          and row["classification"] in ("redacted_confidential","private_native_aggregate")
          and row["purpose"] in PURPOSES,"invalid recipient, scope or purpose")
    approved,expires,receiver_deadline=(_stamp(row[k]) for k in
          ("approved_at_utc","expires_at_utc","recipient_retention_deadline_utc"))
    _need(created<=approved<expires<=deadline and expires-approved<=MAX_CONSENT
          and approved<receiver_deadline<=deadline,"consent clocks exceed declared retention or bound")
    if row["transport_control"]=="owner_declared_encrypted_transport":
        _digest(row["transport_evidence_sha256"])
    else:
        _need(row["transport_control"]=="unknown" and row["transport_evidence_sha256"] is None,
              "invalid unresolved transport declaration")
    reasons=[]
    if row["archive_sha256"]!=archive_pin:
        reasons.append("consent_archive_identity_mismatch")
    if row["classification"]!=classification:
        reasons.append("consent_classification_mismatch")
    if row["purpose"]!=purpose:
        reasons.append("consent_purpose_mismatch")
    if not approved<=now<expires or receiver_deadline<=now:
        reasons.append("consent_or_recipient_retention_not_current")
    if row["transport_control"]!="owner_declared_encrypted_transport":
        reasons.append("transport_protection_unknown")
    return {"recipient_alias":row["recipient_alias"],"recipient_type":row["recipient_type"],
            "purpose":row["purpose"],"classification":row["classification"],
            "consent_expires_at_utc":row["expires_at_utc"],
            "recipient_retention_deadline_utc":row["recipient_retention_deadline_utc"],
            "consent_authenticity_verified":False,"transport_encryption_verified":False},reasons


def review(path:Path,archive_pin:str,plan:bytes,plan_pin:str,*,allow_private_native:bool=False):
    doc=_parse(plan,plan_pin)
    _need(doc["schema"]==SCHEMA and doc["scope"] in ("generated_only","private_authorized_local_review")
          and doc["purpose"] in PURPOSES and _digest(doc["archive_sha256"])==_digest(archive_pin),
          "exact archive scope/purpose/pin required")
    now,created,deadline=(_stamp(doc[k]) for k in ("as_of_utc","created_at_utc","retention_deadline_utc"))
    _need(created<=now and created<deadline<=created+MAX_RETENTION,"invalid retention declaration")
    _need(doc["copy_inventory_review"] in ("owner_declared_complete","unknown")
          and doc["derived_and_raw_inventory_review"] in ("owner_declared_separately_accounted","unknown"),
          "explicit inventory review status required")
    hold=_hold(doc["legal_hold"])
    _need(type(doc["copies"]) is list and 1<=len(doc["copies"])<=MAX_COPIES,"bounded explicit copy inventory required")
    copies=[_copy(row,archive_pin,created,deadline,now) for row in doc["copies"]]
    _need(len({x["copy_alias"] for x in copies})==len(copies),"duplicate copy alias")
    primary=[row for row in copies if row["kind"]=="primary_archive"]
    _need(len(primary)==1 and primary[0]["state"]=="present","one present primary archive required")
    # Structural and independently-pinned identity verification of the actual
    # selected local file. Other copies, OS protection and evidence records are
    # declarations only, never opened or sought outside this explicit file.
    archive=archives.inspect(path,archive_pin,allow_private=allow_private_native)
    classification="private_native_aggregate" if archive["private_native_present"] else "redacted_confidential"
    blockers=[]
    if doc["copy_inventory_review"]!="owner_declared_complete":
        blockers.append("copy_inventory_unknown")
    if doc["derived_and_raw_inventory_review"]!="owner_declared_separately_accounted":
        blockers.append("raw_or_derived_inventory_not_reviewed")
    if any(r["state"]=="unknown" for r in copies):
        blockers.append("copy_presence_unknown")
    if any(r["state"]=="present" and r["storage_status"]!="declared_current" for r in copies):
        blockers.append("storage_review_missing_or_stale")
    if any(r["retention_due"] for r in copies) or deadline<=now:
        blockers.append("retention_due")
    if hold!="none_declared":
        blockers.append("legal_hold_active_or_unknown")
    consent,consent_reasons=_export(doc["proposed_export"],archive_pin,classification,doc["purpose"],created,deadline,now)
    export_status="blocked_pending_owner_review" if blockers or consent_reasons else "declared_review_candidate_only"
    manual_due=[r["copy_alias"] for r in copies if r["retention_due"]]
    deletion_status=("no_due_declared_copies" if not manual_due else
                     "hold_requires_owner_review_no_deletion" if hold!="none_declared" else
                     "manual_copy_deletion_review_only")
    body={"schema":"quantai-private-sdk-archive-lifecycle-review-v1","scope":doc["scope"],
          "as_of_utc":doc["as_of_utc"],"archive_sha256":archive_pin,"plan_sha256":plan_pin,
          "classification":classification,"archive_file_count":archive["file_count"],
          "exact_primary_archive_identity_checked":True,"other_copy_identity_verified":False,
          "storage_encryption_verified":False,"access_controls_verified":False,
          "inventory_completeness_verified":False,"consent_authenticity_verified":False,
          "physical_deletion_verified":False,"external_sharing_authorized":False,
          "external_sharing_performed":False,"deletion_performed":False,
          "copy_inventory":copies,"legal_hold":hold,"retention_deadline_utc":doc["retention_deadline_utc"],
          "retention_blockers":blockers,"proposed_consent":consent,"consent_blockers":consent_reasons,
          "export_review_status":export_status,"manual_deletion_review_status":deletion_status,
          "due_copy_aliases":manual_due}
    return {**body,"body_sha256":hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
