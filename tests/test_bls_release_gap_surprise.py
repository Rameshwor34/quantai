"""Fixed attributed public facts and gap-preserving forecast-like proxies."""
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from quantai.research import bls_release_gap_surprise as m

ROOT=Path(__file__).resolve().parents[1]/"scripts/fixtures"
RAW24=(ROOT/"bls_cpi_u_release_2024.public.json").read_bytes()
RAW25=(ROOT/"bls_cpi_u_release_2025.public.json").read_bytes()


def all_rows():
    return m.parse_2024(json.loads(RAW24))+m.parse_2025(json.loads(RAW25))


def test_actual_fixed_cohort_and_previous_2024_metrics_preserved():
    r=m.audit(RAW24,RAW25)
    a,b,total=r["cohorts"]
    assert (a["common_support"],a["persistence"]["mae_bp"],a["trailing_three"]["mae_bp"])==(9,"100/9","430/27")
    assert b["native_month_count"]==12 and b["one_month_targets"]==10
    assert b["not_published"]==b["two_month_only"]==1
    assert b["common_support"]==9 and total["common_support"]==18
    assert r==m.audit(RAW24,RAW25)
    assert not r["market_consensus_available"] and not r["archive_original_receipt_verified"]


def test_october_absent_november_two_month_and_december_no_bridge():
    r=m.audit(RAW24,RAW25)["rows"]
    octo,nov,dec=r[-3:]
    assert octo["month"]=="2025-10" and octo["status"]=="not_published"
    assert octo["documented_embargo_utc"] is None and octo["headline_mom_bp"] is None
    assert nov["status"]=="two_month_only" and nov["headline_two_month_bp"]==20
    assert nov["headline_mom_bp"] is None and nov["persistence_proxy_bp"] is None
    assert dec["headline_mom_bp"]==30 and dec["persistence_proxy_bp"] is None and dec["trailing_three_proxy_bp"] is None
    assert dec["support_status"]=="withheld_missing_or_late_contiguous_prior"


def test_utc_dst_and_earlier_document_only():
    rows=all_rows()
    assert rows[12].event_utc.isoformat()=="2025-02-12T13:30:00+00:00"
    assert rows[13].event_utc.isoformat()=="2025-03-12T12:30:00+00:00"
    assert rows[20].event_utc.isoformat()=="2025-10-24T12:30:00+00:00"
    changed=list(rows)
    # Earlier August release postponed to exactly the retrospective September
    # proxy issue; it remains ordered but must not be used as known prior.
    changed[19]=replace(changed[19],event_utc=changed[20].event_utc-timedelta(days=1))
    report=m.evaluate(tuple(changed))["rows"][20]
    assert report["persistence_proxy_bp"] is None and report["trailing_three_proxy_bp"] is None


@pytest.mark.parametrize("case",["october_fill","november_monthly","bad_dst","bad_pdf","bad_id","duplicate_month","wrong_horizon"])
def test_invalid_gap_clock_and_identity_rejected(case):
    doc=json.loads(RAW25)
    if case=="october_fill":
        doc["rows"][9]["headline_mom_bp"]=0
    elif case=="november_monthly":
        doc["rows"][10]["headline_mom_bp"]=10
    elif case=="bad_dst":
        doc["rows"][2]["embargo_et"]="2025-04-10T08:30:00-05:00"
    elif case=="bad_pdf":
        doc["rows"][0]["source_pdf"]=doc["rows"][1]["source_pdf"]
    elif case=="bad_id":
        doc["rows"][-1]["release_id"]="USDL-25-0042"
    elif case=="duplicate_month":
        doc["rows"][1]["month"]="2025-01"
    else:
        doc["rows"][10]["two_month_start"]="2025-10"
    with pytest.raises(ValueError):
        m.parse_2025(doc)


def test_fixed_public_fact_pin_rejects_mutation():
    with pytest.raises(ValueError,match="pin"):
        m.audit(RAW24,RAW25+b" ")


def test_actual_2025_exact_error_oracle_and_dated_age():
    r=m.audit(RAW24,RAW25)
    b=r["cohorts"][1]
    assert b["persistence"]["mae_bp"]=="170/9" and b["trailing_three"]["mae_bp"]=="130/9"
    assert b["persistence"]["mse_bp2"]=="1300/3" and b["trailing_three"]["mse_bp2"]=="35300/81"
    for row in r["rows"]:
        if row["common_support"]:
            assert row["persistence_prior_document_age_seconds"]>0
            assert all(x>0 for x in row["trailing_three_prior_document_ages_seconds"])
        elif row["month"]=="2025-12":
            assert row["persistence_prior_document_age_seconds"] is None
            assert row["trailing_three_prior_document_ages_seconds"] is None


def test_public_cli_exact_replay():
    import subprocess
    import sys

    script=ROOT.parents[1]/"scripts/audit_bls_release_gap_surprise.py"
    command=[sys.executable,"-I","-B",str(script),"--archive-2024",str(ROOT/"bls_cpi_u_release_2024.public.json"),
             "--archive-2025",str(ROOT/"bls_cpi_u_release_2025.public.json")]
    one=subprocess.run(command,capture_output=True,check=True)
    two=subprocess.run(command,capture_output=True,check=True)
    assert one.stdout==two.stdout
    assert json.loads(one.stdout)==m.audit(RAW24,RAW25)
