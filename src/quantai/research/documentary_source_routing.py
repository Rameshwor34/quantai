"""Supplementary conservative routing for documentary research, not the pinned product policy."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

MANIFEST_SHA="329be5f2bd498350a9e605931c3c7ba8577be06621dae115061c08710041bca3"
CLASSES={"government-documentary","conditional-reference","issuer-documentary","identifier-notice",
         "calendar-documentary","private-sponsor-display","access-blocked"}
FIELDS={"id","class","source","terms","reports","boundary"}
PURPOSES={"private_documentary_review","public_limited_documentary_summary","commercial_internal",
          "paid_customer_report","raw_redistribution","derived_data_export","model_training",
          "identifier_database","source_acquisition"}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result={}
    for k,v in pairs:
        require(k not in result,"duplicate manifest key")
        result[k]=v
    return result


def https(value):
    if type(value) is not str or len(value)>2048:
        return False
    parsed=urlsplit(value)
    return parsed.scheme=="https" and bool(parsed.hostname) and parsed.username is None and parsed.password is None


def load_documentary_manifest(path:Path)->dict:
    with path.open("rb") as f:
        raw=f.read(65537)
    require(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==MANIFEST_SHA,"exact documentary manifest pin")
    obj=json.loads(raw,object_pairs_hook=unique)
    require(type(obj) is dict and set(obj)=={"schema","checked_on","scope","sources"}
            and obj["schema"]=="quantai-documentary-source-routing-v1"
            and obj["checked_on"]=="2026-12-28","exact documentary source schema and date")
    require(type(obj["sources"]) is list and 0<len(obj["sources"])<=100,"bounded source manifest")
    rows={}
    for s in obj["sources"]:
        require(type(s) is dict and set(s)==FIELDS,"exact documentary source fields")
        key=s["id"]
        require(type(key) is str and bool(re.fullmatch(r"[a-z0-9-]{1,64}",key)) and key not in rows,
                "unique registered source ID")
        require(s["class"] in CLASSES and https(s["source"]) and https(s["terms"]),
                "explicit registered class, source and terms")
        require(type(s["reports"]) is list and 0<len(s["reports"])<=20
                and all(type(x) is str and bool(re.fullmatch(r"[a-z0-9_]+\.md",x)) for x in s["reports"]),
                "explicit report filename references only")
        require(type(s["boundary"]) is str and bool(s["boundary"]),"nonempty conservative boundary")
        rows[key]=s
    return rows


def assess_documentary_route(path:Path,source_ids:tuple[str,...],purpose:str)->dict:
    """No allowed state: only review-needed documentary routing or fail-closed."""
    require(type(purpose) is str and purpose in PURPOSES,"explicit recognized purpose")
    require(type(source_ids) is tuple and 0<len(source_ids)<=100
            and all(type(s) is str and s for s in source_ids)
            and len(set(source_ids))==len(source_ids),"nonempty unique explicit source lineage")
    sources=load_documentary_manifest(path)
    decisions={}
    for s in source_ids:
        row=sources.get(s)
        if row is None:
            decisions[s]="unknown_source_blocked"
        elif row["class"]=="access-blocked":
            decisions[s]="source_access_blocked_no_retry"
        elif purpose=="private_documentary_review":
            decisions[s]="review_required_documentary_only_not_a_grant"
        elif purpose=="public_limited_documentary_summary":
            decisions[s]=("source_and_derived_output_review_required_no_raw_display"
                          if row["class"]!="private-sponsor-display" else
                          "specific_sponsor_summary_permission_review_required_no_raw_display")
        else:
            decisions[s]="blocked_pending_separate_source_permission_and_purpose_review"
    status="blocked" if any("blocked" in x for x in decisions.values()) else "manual_review_required"
    return {"status":status,"purpose":purpose,"source_decisions":decisions,
            "manifest_sha256":MANIFEST_SHA,"permission_verified":False,"commercial_clearance":False,
            "raw_redistribution_cleared":False,"derived_export_cleared":False,
            "actual_historical_source_receipt_verified":False}
