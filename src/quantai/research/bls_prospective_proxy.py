"""Frozen public CPI-U proxy study for a genuinely future target.

The plan is immutable by exact pin. The separate outcome is a source
transcription declaration, not an authenticated receipt or market forecast.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from fractions import Fraction as F
from zoneinfo import ZoneInfo

from quantai.research import bls_release_gap_surprise as archive

PLAN_SHA="67d55be4e5e2f80fcf6fbc95f7a0a9ea461dfa945f7eb99a29a5cc5ecaee256b"
STUDY="bls-cpi-u-dec2026-archive-proxy-v1"
TARGET="2026-12"
SCHEDULE="https://www.bls.gov/schedule/2027/01_sched_list.htm"
CURRENT_PDF="https://www.bls.gov/news.release/pdf/cpi.pdf"
CURRENT_HTML="https://www.bls.gov/news.release/cpi.nr0.htm"
NY=ZoneInfo("America/New_York")


def _need(ok,msg):
    if not ok:
        raise ValueError(msg)


def _keys(row,fields):
    _need(type(row) is dict and set(row)==set(fields),"invalid exact prospective record")
    return row


def _hash(body):
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def _utc(value):
    _need(type(value) is str,"explicit UTC review clock required")
    d=datetime.fromisoformat(value)
    _need(d.tzinfo is not None and d.utcoffset()==timedelta(0)
          and d.isoformat()==value,"explicit canonical UTC clock required")
    return d


def _clock(value):
    _need(type(value) is str,"explicit document clock required")
    d=datetime.fromisoformat(value)
    _need(d.tzinfo is not None and d.astimezone(NY).isoformat()==value
          and (d.hour,d.minute,d.second,d.microsecond)==(8,30,0,0),
          "documented ET embargo clock mismatch")
    return d


def _links(edition,local,release_id,pdf,html):
    _need(type(release_id) is str and re.fullmatch(rf"USDL-{local.year%100:02d}-[0-9]{{4}}",release_id) is not None,
          "release ID and document year mismatch")
    base=archive.ARCHIVE+local.strftime("%m%d%Y")
    if edition=="archived":
        _need(pdf==base+".pdf#page=1" and html==base+".htm","archive URL and document date mismatch")
    elif edition=="current_mutable_document":
        _need(pdf==CURRENT_PDF and html==CURRENT_HTML,"invalid current official release URLs")
    else:
        raise ValueError("unknown official document edition declaration")


def _load(blob,pin):
    _need(type(blob) is bytes and 0<len(blob)<=archive.MAX_BYTES and
          type(pin) is str and hashlib.sha256(blob).hexdigest()==pin,"independent exact artifact pin mismatch")
    return json.loads(blob.decode("utf-8"),object_pairs_hook=archive._unique,parse_constant=archive._bad)


def verify_plan(raw:bytes):
    p=_keys(_load(raw,PLAN_SHA),{"schema","study_id","source","rights_source","series","input_review_at_utc",
                               "target_month","target_scheduled_embargo_et","schedule_source","target_outcome_accessed",
                               "target_outcome_value","prior_release_inputs","frozen_rules","frozen_predictions_bp"})
    _need(p["schema"]=="quantai.bls-cpi-proxy-prospective-freeze-v1" and p["study_id"]==STUDY
          and p["source"]=="U.S. Bureau of Labor Statistics" and p["rights_source"]==archive.RIGHTS
          and p["series"]==archive.SERIES and p["target_month"]==TARGET and p["schedule_source"]==SCHEDULE
          and p["target_outcome_accessed"] is False and p["target_outcome_value"] is None,
          "frozen public plan identity or outcome already present")
    observed=_utc(p["input_review_at_utc"])
    scheduled=_clock(p["target_scheduled_embargo_et"]).astimezone(UTC)
    _need(observed<scheduled,"input review must precede scheduled target")
    rows=p["prior_release_inputs"]
    _need(type(rows) is list and len(rows)==3,"three contiguous prior releases required")
    values=[]
    previous=None
    for month,row in zip(("2026-09","2026-10","2026-11"),rows,strict=True):
        _keys(row,{"month","embargo_et","release_id","headline_mom_bp","edition_at_input_review",
                   "source_pdf","source_html"})
        local=_clock(row["embargo_et"])
        _need(row["month"]==month and local.date().replace(day=1)==archive._next_month(archive._month(month)),
              "prior native release month mismatch")
        _links(row["edition_at_input_review"],local,row["release_id"],row["source_pdf"],row["source_html"])
        event=local.astimezone(UTC)
        _need(event<observed and (previous is None or previous<event),"all prior documents must predate freeze review")
        previous=event
        values.append(archive._headline(row["headline_mom_bp"]))
    expected={"persistence":str(F(values[-1])),"trailing_three":str(F(sum(values),3))}
    _need(p["frozen_predictions_bp"]==expected,"fixed prediction arithmetic mismatch")
    return {"study_id":STUDY,"plan_sha256":PLAN_SHA,"target_month":TARGET,
            "declared_input_review_at_utc":p["input_review_at_utc"],
            "scheduled_embargo_et":p["target_scheduled_embargo_et"],"schedule_source":SCHEDULE,
            "frozen_predictions_bp":expected,"target_outcome_in_plan":False,
            "independent_timestamp_or_outcome_custody_verified":False,
            "market_consensus_or_trading_claim":False}


def score_outcome(plan_raw:bytes,outcome_raw:bytes,outcome_pin:str,*,allow_generated_test=False):
    p=verify_plan(plan_raw)
    row=_keys(_load(outcome_raw,outcome_pin),{"schema","scope","study_id","frozen_plan_sha256","target_month",
                                            "status","observed_at_utc","embargo_et","release_id","source_pdf",
                                            "source_html","edition_at_observation","headline_mom_bp",
                                            "document_identity_crosschecked","observation_note"})
    scope=row["scope"]
    _need(row["schema"]=="quantai.bls-cpi-proxy-outcome-observation-v1"
          and row["study_id"]==STUDY and row["target_month"]==TARGET and row["frozen_plan_sha256"]==PLAN_SHA
          and (scope=="official_public_release_observation" or (allow_generated_test is True and scope=="generated_test_only"))
          and row["document_identity_crosschecked"] is True,
          "exact separately observed target and scope required")
    observed=_utc(row["observed_at_utc"])
    frozen=_utc(p["declared_input_review_at_utc"])
    scheduled=_clock(p["scheduled_embargo_et"]).astimezone(UTC)
    _need(frozen<observed,"outcome review must follow input freeze")
    status=row["status"]
    if status=="not_published_confirmed":
        _need(observed>=scheduled and row["source_html"]==archive.INDEX and all(row[k] is None for k in
              ("embargo_et","release_id","source_pdf","edition_at_observation","headline_mom_bp")),
              "documented official no-publication record required")
        event=None
    else:
        _need(status in ("one_month_reported","no_one_month_target"),"unknown official outcome status")
        local=_clock(row["embargo_et"])
        event=local.astimezone(UTC)
        _links(row["edition_at_observation"],local,row["release_id"],row["source_pdf"],row["source_html"])
        _need(frozen<event<=observed and abs(event-scheduled)<=timedelta(days=60),
              "target document clock outside bounded post-freeze window")
    _need(row["observation_note"]=="first_encountered_official_document_not_authenticated_first_receipt",
          "explicit archive observation limitation required")
    if status=="one_month_reported":
        y=F(archive._headline(row["headline_mom_bp"]))
        metrics={}
        for name,pred in p["frozen_predictions_bp"].items():
            error=y-F(pred)
            metrics[name]={"prediction_bp":pred,"actual_minus_proxy_bp":str(error),
                           "absolute_error_bp":str(abs(error)),"squared_error_bp2":str(error*error)}
    else:
        _need(row["headline_mom_bp"] is None,"incompatible/unpublished target cannot supply one-month score")
        metrics=None
    body={"schema":"quantai-bls-cpi-proxy-prospective-score-v1","study_id":STUDY,"scope":scope,
          "plan_sha256":PLAN_SHA,"outcome_observation_sha256":outcome_pin,"target_month":TARGET,
          "outcome_status":status,"scheduled_embargo_et":p["scheduled_embargo_et"],
          "observed_document_embargo_utc":None if event is None else event.isoformat(),
          "observed_at_utc":row["observed_at_utc"],"release_id":row["release_id"],
          "document_source_pdf":row["source_pdf"],"document_source_html":row["source_html"],
          "headline_mom_bp":row["headline_mom_bp"],"scores":metrics,
          "official_source_authentication_and_first_receipt_verified":False,
          "independent_timestamp_or_outcome_custody_verified":False,
          "market_consensus_or_trading_claim":False,"statistical_superiority_claim":False}
    return {**body,"body_sha256":_hash(body)}
