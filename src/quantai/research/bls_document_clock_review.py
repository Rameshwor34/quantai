"""Planned vs actual document embargo, never authenticated release/ingest time."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

from quantai.research import bls_release_gap_surprise as native

SCHEDULE_SHA="ad5aed104f058d5cf5ca10b4906d21d3fe1948507fe05e01ce08cd12df75cb4a"
SCHEMA="quantai.bls-cpi-preceding-archive-schedule-2025-v1"


def _clock(value,target):
    native._need(type(value) is str,"scheduled clock required")
    when=datetime.fromisoformat(value)
    local=when.astimezone(native.NY)
    native._need(when.tzinfo is not None and local.isoformat()==value
                 and local.date().replace(day=1)==native._next_month(native._month(target))
                 and (local.hour,local.minute,local.second,local.microsecond)==(8,30,0,0),
                 "scheduled ET clock/date mismatch")
    return when.astimezone(UTC)


def review_rows(rows,schedules):
    native._keys(schedules,{"schema","source","rights_source","archive_index","transcription_review_date","rows"})
    native._need(schedules["schema"]==SCHEMA and schedules["source"]=="U.S. Bureau of Labor Statistics"
                 and schedules["rights_source"]==native.RIGHTS and schedules["archive_index"]==native.INDEX
                 and schedules["transcription_review_date"]=="2026-12-27"
                 and tuple(r.month for r in rows)==native.AXIS and type(schedules["rows"]) is list
                 and len(schedules["rows"])==12,"fixed public source, review date and axes required")
    out=[]
    for i,s in enumerate(schedules["rows"],12):
        native._keys(s,{"target_month","preceding_reference_month","schedule_status","scheduled_et","source_html","source_pdf"})
        target,prior=rows[i],rows[i-1]
        native._need(s["target_month"]==target.month and s["preceding_reference_month"]==prior.month,
                     "target must match immediate preceding native month")
        status=s["schedule_status"]
        if prior.event_utc is None:
            native._need(prior.status=="not_published" and status=="preceding_document_not_published"
                         and s["scheduled_et"] is None and s["source_pdf"] is None and s["source_html"]==native.INDEX,
                         "absent preceding document cannot supply schedule")
            planned=None
        else:
            source_base=prior.source_pdf.removesuffix(".pdf#page=1")
            native._need(s["source_html"]==source_base+".htm","schedule must come from preceding archived document")
            if status=="not_found_in_preceding_document_review":
                native._need(s["scheduled_et"] is None and s["source_pdf"]==source_base+".pdf",
                             "missing schedule cannot be imputed")
                planned=None
            else:
                native._need(status=="declared_in_preceding_document" and type(s["source_pdf"]) is str
                             and re.fullmatch(re.escape(source_base)+r"\.pdf#page=[1-9][0-9]*",s["source_pdf"]),
                             "specific official scheduled-date source page required")
                planned=_clock(s["scheduled_et"],target.month)
                native._need(prior.event_utc<planned,"planned future release must follow prior document")
        actual=target.event_utc
        comparison="withheld_missing_planned_clock" if planned is None else (
            "withheld_missing_document_clock" if actual is None else "matched" if actual==planned else
            "documented_embargo_later" if actual>planned else "documented_embargo_earlier")
        # Strict documentary proxy only. Passing this necessary clock check says
        # nothing about actual original publication, user ingestion or revision.
        boundary=None
        if planned is not None:
            cutoff=planned+timedelta(seconds=1)
            boundary={"scheduled_plus_one_second_utc":cutoff.isoformat(),
                      "schedule_only_clock_elapsed":True,
                      "actual_document_clock_strictly_elapsed":actual is not None and actual<cutoff,
                      "one_month_target_document_supported":target.status=="one_month_reported" and actual is not None and actual<cutoff,
                      "actual_historical_availability_verified":False}
        out.append({
            "reference_month":target.month,"preceding_reference_month":prior.month,"schedule_status":status,
            "preceding_document_embargo_utc":None if prior.event_utc is None else prior.event_utc.isoformat(),
            "preceding_schedule_source_html":s["source_html"],"preceding_schedule_source_pdf":s["source_pdf"],
            "planned_release_utc":None if planned is None else planned.isoformat(),
            "actual_document_embargo_utc":None if actual is None else actual.isoformat(),
            "actual_document_source_pdf":target.source_pdf,"native_release_status":target.status,
            "actual_original_publication_utc":None,"actual_original_ingest_utc":None,"verified_revision_utc":None,
            "current_archive_transcription_review_date":"2026-12-27",
            "comparison":comparison,
            "document_minus_planned_seconds":None if actual is None or planned is None else int((actual-planned).total_seconds()),
            "documentary_boundary":boundary,
        })
    summary={"native_months":len(out),
             "planned_clock_documented":sum(r["planned_release_utc"] is not None for r in out),
             "planned_clock_missing":sum(r["planned_release_utc"] is None for r in out),
             "matching_document_clocks":sum(r["comparison"]=="matched" for r in out),
             "late_document_clocks":sum(r["comparison"]=="documented_embargo_later" for r in out),
             "early_document_clocks":sum(r["comparison"]=="documented_embargo_earlier" for r in out),
             "schedule_only_premature_documentary_boundaries":sum(
                 r["documentary_boundary"] is not None and not r["documentary_boundary"]["actual_document_clock_strictly_elapsed"] for r in out),
             "not_published":sum(r["native_release_status"]=="not_published" for r in out),
             "two_month_only":sum(r["native_release_status"]=="two_month_only" for r in out)}
    return {"summary":summary,"rows":out}


def audit(raw24,raw25,schedule_raw):
    rows=native.parse_2024(native._load(raw24,native.BASE_2024_SHA))+native.parse_2025(native._load(raw25,native.PUBLIC_2025_SHA))
    schedule=native._load(schedule_raw,SCHEDULE_SHA)
    body={"schema":"quantai-bls-2025-document-clock-review-v1",
          "scope":"Actual archived BLS prior planned clocks vs later documented embargo; retrospective document evidence, not historical first availability",
          "source":"U.S. Bureau of Labor Statistics","rights_source":native.RIGHTS,
          "transcription_pins":{"2024":native.BASE_2024_SHA,"2025":native.PUBLIC_2025_SHA,"planned":SCHEDULE_SHA},
          "actual_ingest_revision_publication_verified":False,"market_predictive_claim":False,
          **review_rows(rows,schedule)}
    return {**body,"body_sha256":hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
