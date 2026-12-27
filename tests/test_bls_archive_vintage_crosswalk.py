"""Actual public archive factual comparison and hostile-source controls."""
import json
from pathlib import Path

import pytest

from quantai.research import bls_archive_vintage_crosswalk as m

ROOT=Path(__file__).resolve().parents[1]/"scripts/fixtures"
R24=(ROOT/"bls_cpi_u_release_2024.public.json").read_bytes()
R25=(ROOT/"bls_cpi_u_release_2025.public.json").read_bytes()
S=(ROOT/"bls_cpi_2024_2025_prior_month_statements.public.json").read_bytes()


def test_actual_prior_month_revision_and_no_correctness_claim():
    r=m.audit(R24,R25,S)
    assert r["summary"]=={"native_later_months":24,"comparable_previous_month_statements":21,
                          "withheld":3,"unchanged_displayed_headlines":20,"changed_displayed_headlines":1}
    changed=[x for x in r["rows"] if x["later_minus_earlier_displayed_bp"] not in (0,None)]
    assert len(changed)==1 and changed[0]["reference_month"]=="2023-12"
    x=changed[0]
    assert x["earlier_archive_headline_bp"]==30 and x["later_document_previous_month_bp"]==20
    assert x["later_minus_earlier_displayed_bp"]==-10
    assert x["documentary_boundary_probe"]["original_document_clock_elapsed"]
    assert not x["documentary_boundary_probe"]["later_document_clock_elapsed"]
    assert not x["provider_error_established"] and not r["independent_provider_correctness_verified"]
    assert r==m.audit(R24,R25,S)


def test_absent_two_month_and_preceding_gap_not_reconstructed():
    r=m.audit(R24,R25,S)["rows"]
    assert [x["status"] for x in r[-3:]]==["later_document_not_published","later_two_month_only","preceding_one_month_target_unavailable"]
    assert all(x["later_minus_earlier_displayed_bp"] is None for x in r[-3:])


@pytest.mark.parametrize("mutation",["wrong_source","wrong_month","fill_october","fill_november","fill_december","invent_context"])
def test_invalid_prior_statement_rejected(mutation):
    rows=m.native.parse_2024(json.loads(R24))+m.native.parse_2025(json.loads(R25))
    doc=json.loads(S)
    if mutation=="wrong_source":
        doc["rows"][0]["later_source_pdf"]=doc["rows"][1]["later_source_pdf"]
    elif mutation=="wrong_month":
        doc["rows"][0]["previous_month"]="2023-11"
    elif mutation=="fill_october":
        doc["rows"][-3]["previous_month_bp_as_stated"]=30
    elif mutation=="fill_november":
        doc["rows"][-2]["previous_month_bp_as_stated"]=10
    elif mutation=="fill_december":
        doc["rows"][-1]["previous_month_bp_as_stated"]=10
    else:
        doc["rows"][2]["annual_seasonal_revision_context_not_causal_proof"]=True
    with pytest.raises(ValueError):
        m.review_rows(rows,doc)


def test_fixture_pin_refusal():
    with pytest.raises(ValueError,match="pin"):
        m.audit(R24,R25,S+b" ")
