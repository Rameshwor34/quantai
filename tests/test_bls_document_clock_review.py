"""Actual official numeric schedule/source facts plus hostile declaration controls."""
import json
from pathlib import Path

import pytest

from quantai.research import bls_document_clock_review as m

ROOT=Path(__file__).resolve().parents[1]/"scripts/fixtures"
R24=(ROOT/"bls_cpi_u_release_2024.public.json").read_bytes()
R25=(ROOT/"bls_cpi_u_release_2025.public.json").read_bytes()
S=(ROOT/"bls_cpi_2025_preceding_schedule.public.json").read_bytes()


def rows():
    return m.native.parse_2024(json.loads(R24))+m.native.parse_2025(json.loads(R25))


def test_actual_schedule_delay_and_native_missing_dates():
    out=m.audit(R24,R25,S)
    assert out["summary"]=={"native_months":12,"planned_clock_documented":10,"planned_clock_missing":2,
                           "matching_document_clocks":9,"late_document_clocks":1,"early_document_clocks":0,
                           "schedule_only_premature_documentary_boundaries":1,"not_published":1,"two_month_only":1}
    sep,octo,nov,dec=out["rows"][8:]
    assert sep["document_minus_planned_seconds"]==9*86400
    assert sep["planned_release_utc"]=="2025-10-15T12:30:00+00:00"
    assert sep["actual_document_embargo_utc"]=="2025-10-24T12:30:00+00:00"
    assert sep["documentary_boundary"]["schedule_only_clock_elapsed"]
    assert not sep["documentary_boundary"]["actual_document_clock_strictly_elapsed"]
    assert not sep["documentary_boundary"]["one_month_target_document_supported"]
    assert octo["planned_release_utc"] is None and octo["actual_document_embargo_utc"] is None
    assert nov["planned_release_utc"] is None and nov["native_release_status"]=="two_month_only"
    assert dec["comparison"]=="matched"
    assert all(r["actual_original_ingest_utc"] is None and r["actual_original_publication_utc"] is None
               and r["verified_revision_utc"] is None for r in out["rows"])
    assert not out["actual_ingest_revision_publication_verified"] and out==m.audit(R24,R25,S)


@pytest.mark.parametrize("mutation",["wrong_source","wrong_month","incorrect_dst","fill_missing","invent_november"])
def test_invalid_prior_schedule_fails_closed(mutation):
    p=json.loads(S)
    if mutation=="wrong_source":
        p["rows"][0]["source_html"]=p["rows"][1]["source_html"]
    elif mutation=="wrong_month":
        p["rows"][1]["preceding_reference_month"]="2024-12"
    elif mutation=="incorrect_dst":
        p["rows"][2]["scheduled_et"]="2025-04-10T08:30:00-05:00"
    elif mutation=="fill_missing":
        p["rows"][9]["scheduled_et"]="2025-11-13T08:30:00-05:00"
    else:
        p["rows"][10]["source_pdf"]="https://www.bls.gov/news.release/archives/cpi_11132025.pdf"
    with pytest.raises(ValueError):
        m.review_rows(rows(),p)


def test_actual_schedule_fixture_pin_required():
    with pytest.raises(ValueError,match="pin"):
        m.audit(R24,R25,S+b" ")
