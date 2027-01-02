"""Consecutive archived CPI headline-vintage comparison; no revision inference."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta

from quantai.research import bls_release_gap_surprise as native

SCHEMA="quantai.bls-cpi-archived-prior-month-statements-2024-2025-v1"
STATEMENTS_SHA="4ffa28e55e10ec7cac539979ef624e71a28affc98d6ae76548794009ecbb5bf9"


def review_rows(rows,doc):
    native._keys(doc,{"schema","source","rights_source","transcription_review_date","seed","rows"})
    native._need(doc["schema"]==SCHEMA and doc["source"]=="U.S. Bureau of Labor Statistics"
                 and doc["rights_source"]==native.RIGHTS and doc["transcription_review_date"]=="2026-12-27"
                 and tuple(r.month for r in rows)==native.AXIS and type(doc["rows"]) is list
                 and len(doc["rows"])==24,"fixed actual archive crosswalk identity")
    s=native._keys(doc["seed"],{"month","headline_mom_bp","embargo_et","release_id","source_pdf","source_html"})
    native._need(s["month"]=="2023-12","specific preceding December archive required")
    seed=native.Release(s["month"],"one_month_reported",native._headline(s["headline_mom_bp"]),None,None,
                        native._event(s["month"],s["embargo_et"],s["release_id"],s["source_pdf"],s["source_html"]),
                        s["release_id"],s["source_pdf"],s["source_html"],"not_assessed",None)
    earlier=(seed,*rows[:-1])
    results=[]
    for prior,later,claim in zip(earlier,rows,doc["rows"],strict=True):
        native._keys(claim,{"later_month","previous_month","status","previous_month_bp_as_stated",
                            "later_source_pdf","later_source_html","annual_seasonal_revision_context_not_causal_proof"})
        native._need(claim["later_month"]==later.month and claim["previous_month"]==prior.month
                     and claim["later_source_pdf"]==later.source_pdf
                     and claim["annual_seasonal_revision_context_not_causal_proof"] is (later.month in ("2024-01","2025-01")),
                     "later document, native periods or annual context mismatch")
        expected_html=(later.source_pdf.removesuffix(".pdf#page=1")+".htm"
                       if later.source_pdf is not None else native.INDEX)
        native._need(claim["later_source_html"]==expected_html,"exact later official HTML link mismatch")
        if later.status=="not_published":
            expected_status="later_document_not_published"
        elif later.status=="two_month_only":
            expected_status="later_two_month_only"
        elif prior.status!="one_month_reported":
            expected_status="preceding_one_month_target_unavailable"
        else:
            expected_status="prior_one_month_statement"
        native._need(claim["status"]==expected_status,"incompatible prior/later period cannot be compared")
        if expected_status=="prior_one_month_statement":
            value=native._headline(claim["previous_month_bp_as_stated"])
            native._need(prior.event_utc is not None and later.event_utc is not None
                         and prior.event_utc<later.event_utc and prior.one_month_bp is not None,
                         "strictly ordered original/later document required")
            delta=value-prior.one_month_bp
            # No first-release proof. For changed displayed headline, it would
            # be premature even on documentary clocks to substitute the later
            # document during this earlier documentary interval.
            probe=later.event_utc-timedelta(seconds=1)
            native._need(prior.event_utc<probe,"earlier vintage not yet supported at test boundary")
            availability={"one_second_before_later_document_utc":probe.isoformat(),
                          "original_document_clock_elapsed":prior.event_utc<probe,
                          "later_document_clock_elapsed":later.event_utc<probe,
                          "later_value_as_prior_vintage_allowed":False,
                          "actual_ingestion_verified":False}
        else:
            native._need(claim["previous_month_bp_as_stated"] is None,"no inferred missing or two-month prior headline")
            value=delta=availability=None
        results.append({"reference_month":prior.month,"later_reference_month":later.month,
                        "status":expected_status,"earlier_archive_headline_bp":prior.one_month_bp,
                        "later_document_previous_month_bp":value,"later_minus_earlier_displayed_bp":delta,
                        "earlier_document_embargo_utc":None if prior.event_utc is None else prior.event_utc.isoformat(),
                        "later_document_embargo_utc":None if later.event_utc is None else later.event_utc.isoformat(),
                        "earlier_source_pdf":prior.source_pdf,"later_source_pdf":later.source_pdf,
                        "later_source_html":claim["later_source_html"],
                        "annual_seasonal_revision_context_not_causal_proof":claim["annual_seasonal_revision_context_not_causal_proof"],
                        "documentary_boundary_probe":availability,
                        "actual_original_publication_or_revision_timestamp_verified":False,
                        "provider_error_established":False})
    common=[row for row in results if row["status"]=="prior_one_month_statement"]
    return {"summary":{"native_later_months":len(results),"comparable_previous_month_statements":len(common),
                       "withheld":len(results)-len(common),
                       "unchanged_displayed_headlines":sum(row["later_minus_earlier_displayed_bp"]==0 for row in common),
                       "changed_displayed_headlines":sum(row["later_minus_earlier_displayed_bp"]!=0 for row in common)},
            "rows":results}


def audit(raw24,raw25,statements):
    rows=native.parse_2024(native._load(raw24,native.BASE_2024_SHA))+native.parse_2025(native._load(raw25,native.PUBLIC_2025_SHA))
    body={"schema":"quantai-bls-archive-vintage-crosswalk-v1",
          "scope":"Same-provider archived prior-month statement comparison, not independent vendor truth or historical receipt",
          "source":"U.S. Bureau of Labor Statistics","rights_source":native.RIGHTS,
          "source_transcription_pins":{"2024":native.BASE_2024_SHA,"2025":native.PUBLIC_2025_SHA,"statements":STATEMENTS_SHA},
          "independent_provider_correctness_verified":False,"historical_knowledge_clock_verified":False,
          **review_rows(rows,native._load(statements,STATEMENTS_SHA))}
    return {**body,"body_sha256":hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
