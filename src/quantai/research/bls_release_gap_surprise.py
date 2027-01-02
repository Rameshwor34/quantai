"""Archive-only CPI-U headline proxy surprises; keep native release gaps.

Neither documented embargo nor a retrospective archive proves historical
receipt or a market consensus expectation. No revised series is substituted.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction as F
from zoneinfo import ZoneInfo

BASE_2024_SHA="43f846d0e34a50b889c46bc222e12b4ea131cb5d5c857f678b24716c310f7775"
PUBLIC_2025_SHA="0dd0883d126854896e550e5fe89b16fbe9655970080beda2f519a00d16149b1c"
RIGHTS="https://www.bls.gov/opub/copyright-information.htm"
INDEX="https://www.bls.gov/bls/news-release/cpi.htm"
ARCHIVE="https://www.bls.gov/news.release/archives/cpi_"
SERIES="CPI-U, all items, U.S. city average, seasonally adjusted one-month change; reported to 0.1 percentage point"
NY=ZoneInfo("America/New_York")
MAX_BYTES=64*1024
AXIS=tuple(f"{y}-{m:02d}" for y in (2024,2025) for m in range(1,13))


def _need(ok,msg):
    if not ok:
        raise ValueError(msg)


def _keys(x,fields):
    _need(type(x) is dict and set(x)==set(fields),"invalid exact archive record")
    return x


def _unique(pairs):
    out={}
    for key,value in pairs:
        _need(key not in out,"duplicate JSON key")
        out[key]=value
    return out


def _bad(_):
    raise ValueError("nonfinite JSON")


def _load(blob,pin):
    _need(type(blob) is bytes and 0<len(blob)<=MAX_BYTES
          and hashlib.sha256(blob).hexdigest()==pin,"fixed archive transcription pin mismatch")
    return json.loads(blob.decode("utf-8"),object_pairs_hook=_unique,parse_constant=_bad)


def _month(s):
    _need(type(s) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}",s) is not None,"invalid native month")
    return date.fromisoformat(s+"-01")


def _next_month(day):
    return date(day.year+int(day.month==12),1 if day.month==12 else day.month+1,1)


def _headline(x):
    _need(type(x) is int and x%10==0 and -1000<=x<=1000,"rounded headline bp required")
    return x


def _event(month,embargo,release_id,pdf,html=None):
    ref=_month(month)
    _need(type(embargo) is str,"document embargo missing")
    when=datetime.fromisoformat(embargo)
    local=when.astimezone(NY)
    _need(when.tzinfo is not None and local.isoformat()==embargo
          and local.date().replace(day=1)==_next_month(ref)
          and (local.hour,local.minute,local.second,local.microsecond)==(8,30,0,0),
          "documented New York embargo clock mismatch")
    base=ARCHIVE+local.strftime("%m%d%Y")
    _need(pdf==base+".pdf#page=1" and (html is None or html==base+".htm"),
          "archived document link disagrees with clock")
    _need(type(release_id) is str
          and re.fullmatch(rf"USDL-{local.year%100:02d}-[0-9]{{4}}",release_id) is not None,
          "release ID clock year mismatch")
    return when.astimezone(UTC)


@dataclass(frozen=True)
class Release:
    month: str
    status: str
    one_month_bp: int|None
    two_month_bp: int|None
    two_month_start: str|None
    event_utc: datetime|None
    release_id: str|None
    source_pdf: str|None
    source_html: str|None
    reissue_note: str|None
    gap_reason: str|None


def parse_2024(doc):
    _keys(doc,{"schema","source","transcription_review_date","rights_source","series","rows"})
    _need(doc["schema"]=="quantai.bls-archived-headline-cpi-u-sa-2024-v1"
          and doc["source"]=="U.S. Bureau of Labor Statistics" and doc["rights_source"]==RIGHTS
          and doc["series"]==SERIES and doc["transcription_review_date"]=="2026-12-27"
          and type(doc["rows"]) is list and len(doc["rows"])==12,"2024 fixed archive identity")
    out=[]
    for month,row in zip(AXIS[:12],doc["rows"],strict=True):
        _keys(row,{"month","embargo_et","release_id","headline_mom_bp","source","reissue_note"})
        _need(row["month"]==month and row["reissue_note"] in ("not_noted","same_day_reissued_cpi_w_not_headline",
                "same_day_reissued_inpatient_hospital_not_headline"),"2024 fixed month/reissue label")
        event=_event(month,row["embargo_et"],row["release_id"],row["source"])
        out.append(Release(month,"one_month_reported",_headline(row["headline_mom_bp"]),None,None,
                           event,row["release_id"],row["source"],None,row["reissue_note"],None))
    return tuple(out)


def parse_2025(doc):
    _keys(doc,{"schema","source","transcription_review_date","rights_source","archive_index","series","rows"})
    _need(doc["schema"]=="quantai.bls-archived-headline-cpi-u-sa-2025-v1" and doc["source"]=="U.S. Bureau of Labor Statistics"
          and doc["rights_source"]==RIGHTS and doc["archive_index"]==INDEX and doc["series"]==SERIES
          and doc["transcription_review_date"]=="2026-12-27" and type(doc["rows"]) is list
          and len(doc["rows"])==12,"2025 fixed archive identity")
    out=[]
    for month,row in zip(AXIS[12:],doc["rows"],strict=True):
        _keys(row,{"month","release_status","embargo_et","release_id","headline_mom_bp","headline_two_month_bp",
                   "two_month_start","source_pdf","source_html","reissue_note","gap_reason"})
        _need(row["month"]==month,"full native month axis required")
        status=row["release_status"]
        if month=="2025-10":
            _need(status=="not_published" and row["source_html"]==INDEX
                  and row["gap_reason"]=="not_published_lapse_in_appropriations"
                  and all(row[k] is None for k in ("embargo_et","release_id","headline_mom_bp",
                        "headline_two_month_bp","two_month_start","source_pdf","reissue_note")),
                  "October documented absent release cannot be imputed")
            event=None
        else:
            _need(type(row["source_html"]) is str,"matching official HTML link required")
            event=_event(month,row["embargo_et"],row["release_id"],row["source_pdf"],row["source_html"])
            _need(row["reissue_note"]=="not_found_in_archive_pdf_text_review","explicit limited reissue review status required")
            if month=="2025-11":
                _need(status=="two_month_only" and row["headline_mom_bp"] is None
                      and row["two_month_start"]=="2025-09"
                      and row["gap_reason"]=="october_survey_not_collected_lapse_in_appropriations",
                      "November two-month headline cannot be treated as one month")
                _headline(row["headline_two_month_bp"])
            else:
                _need(status=="one_month_reported" and row["headline_two_month_bp"] is None
                      and row["two_month_start"] is None and row["gap_reason"] is None,"one-month horizon mismatch")
                _headline(row["headline_mom_bp"])
        out.append(Release(month,status,row["headline_mom_bp"],row["headline_two_month_bp"],
                           row["two_month_start"],event,row["release_id"],row["source_pdf"],row["source_html"],
                           row["reissue_note"],row["gap_reason"]))
    return tuple(out)


def _text(x):
    return None if x is None else str(x)


def _metrics(errors):
    if not errors:
        return {"count":0,"mae_bp":None,"mse_bp2":None,"mean_actual_minus_proxy_bp":None}
    n=len(errors)
    return {"count":n,"mae_bp":str(sum(abs(v) for v in errors)/n),"mse_bp2":str(sum(v*v for v in errors)/n),
            "mean_actual_minus_proxy_bp":str(sum(errors)/n)}


def evaluate(rows):
    _need(tuple(r.month for r in rows)==AXIS,"complete fixed 2024-2025 month axis required")
    last=None
    ids=set()
    for r in rows:
        _need(r.status in ("one_month_reported","not_published","two_month_only"),"unknown release support status")
        if r.event_utc is not None:
            _need(r.event_utc.tzinfo is not None and (last is None or last<r.event_utc)
                  and r.release_id not in ids,"documented release chronology or identity invalid")
            last=r.event_utc
            ids.add(r.release_id)
        if r.status=="one_month_reported":
            _headline(r.one_month_bp)
            _need(r.event_utc is not None,"one-month value needs documented clock")
        else:
            _need(r.one_month_bp is None,"nonmonthly release cannot supply one-month target")
    results=[]
    for i,r in enumerate(rows):
        base={"month":r.month,"status":r.status,"headline_mom_bp":r.one_month_bp,
              "headline_two_month_bp":r.two_month_bp,"two_month_start":r.two_month_start,
              "release_id":r.release_id,"documented_embargo_utc":None if r.event_utc is None else r.event_utc.isoformat(),
              "source_pdf":r.source_pdf,"source_html":r.source_html,"reissue_note":r.reissue_note,"gap_reason":r.gap_reason,
              "issue_proxy_utc":None,"persistence_prior_month":None,"trailing_three_prior_months":None,
              "persistence_prior_document_age_seconds":None,"trailing_three_prior_document_ages_seconds":None,
              "persistence_proxy_bp":None,"trailing_three_proxy_bp":None,
              "persistence_actual_minus_proxy_bp":None,"trailing_three_actual_minus_proxy_bp":None,
              "common_support":False,"support_status":"target_not_one_month"}
        if r.status=="one_month_reported":
            issue=r.event_utc-timedelta(days=1)
            base["issue_proxy_utc"]=issue.isoformat()
            def eligible(prior, issue=issue):
                return (prior.status=="one_month_reported" and prior.one_month_bp is not None
                        and prior.event_utc is not None and prior.event_utc<issue)
            persistence=F(rows[i-1].one_month_bp) if i>=1 and eligible(rows[i-1]) else None
            prior3=rows[i-3:i] if i>=3 else ()
            trailing=F(sum(p.one_month_bp for p in prior3),3) if len(prior3)==3 and all(eligible(p) for p in prior3) else None
            y=F(r.one_month_bp)
            base.update(persistence_proxy_bp=_text(persistence),trailing_three_proxy_bp=_text(trailing),
                        persistence_prior_month=rows[i-1].month if persistence is not None else None,
                        trailing_three_prior_months=[p.month for p in prior3] if trailing is not None else None,
                        persistence_prior_document_age_seconds=int((issue-rows[i-1].event_utc).total_seconds()) if persistence is not None else None,
                        trailing_three_prior_document_ages_seconds=[int((issue-p.event_utc).total_seconds()) for p in prior3] if trailing is not None else None,
                        persistence_actual_minus_proxy_bp=_text(y-persistence if persistence is not None else None),
                        trailing_three_actual_minus_proxy_bp=_text(y-trailing if trailing is not None else None),
                        common_support=persistence is not None and trailing is not None,
                        support_status="matched_prior_only" if persistence is not None and trailing is not None else
                        "withheld_missing_or_late_contiguous_prior")
        results.append(base)
    cohorts=[]
    for name,sub in (("2024",results[:12]),("2025",results[12:]),("2024-2025",results)):
        common=[r for r in sub if r["common_support"]]
        cohorts.append({"cohort":name,"native_month_count":len(sub),
                        "one_month_targets":sum(r["status"]=="one_month_reported" for r in sub),
                        "not_published":sum(r["status"]=="not_published" for r in sub),
                        "two_month_only":sum(r["status"]=="two_month_only" for r in sub),
                        "persistence_supported":sum(r["persistence_proxy_bp"] is not None for r in sub),
                        "trailing_three_supported":sum(r["trailing_three_proxy_bp"] is not None for r in sub),
                        "common_support":len(common),
                        "persistence":_metrics([F(r["persistence_actual_minus_proxy_bp"]) for r in common]),
                        "trailing_three":_metrics([F(r["trailing_three_actual_minus_proxy_bp"]) for r in common])})
    return {"rows":results,"cohorts":cohorts}


def audit(data_2024:bytes,data_2025:bytes):
    rows=parse_2024(_load(data_2024,BASE_2024_SHA))+parse_2025(_load(data_2025,PUBLIC_2025_SHA))
    result=evaluate(rows)
    original=result["cohorts"][0]
    _need(original["common_support"]==9 and original["persistence"]["mae_bp"]=="100/9"
          and original["trailing_three"]["mae_bp"]=="430/27","legacy archive baseline changed")
    body={"schema":"quantai-bls-2024-2025-release-gap-proxy-surprise-v1",
          "source":"U.S. Bureau of Labor Statistics","rights_source":RIGHTS,"archive_index":INDEX,
          "source_transcription_pins":{"2024":BASE_2024_SHA,"2025":PUBLIC_2025_SHA},
          "transcription_review_date":"2026-12-27","source_document_vintage":"archived_public_presentation_not_original_retrieval",
          "scope":"Retrospective archived one-month CPI-U headline only, 24 fixed native months. No revised values, historical receipt evidence, or consensus.",
          "forecast_proxy_clock":"one UTC day before documented target embargo; not an independently observed historical issue",
          "rules":"persistence and preceding 3 contiguous native archive releases, all documented strictly before proxy issue; no gap filling, no two-month substitution",
          "archive_original_receipt_verified":False,"market_consensus_available":False,
          "prospective_skill_or_market_return_established":False,**result}
    return {**body,"body_sha256":hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
