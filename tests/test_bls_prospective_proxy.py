"""Synthetic future-outcome controls; no actual December 2026 outcome supplied."""
import hashlib
import json
from pathlib import Path

import pytest

from quantai.research import bls_prospective_proxy as m

ROOT=Path(__file__).resolve().parents[1]
PLAN=(ROOT/"scripts/fixtures/bls_cpi_dec2026_proxy_frozen.public.json").read_bytes()


def generated():
    # Fictional outcome value and ID solely to exercise post-release scoring.
    return {"schema":"quantai.bls-cpi-proxy-outcome-observation-v1","scope":"generated_test_only",
            "study_id":m.STUDY,"frozen_plan_sha256":m.PLAN_SHA,"target_month":"2026-12",
            "status":"one_month_reported","observed_at_utc":"2027-01-13T14:00:00+00:00",
            "embargo_et":"2027-01-13T08:30:00-05:00","release_id":"USDL-27-9999",
            "source_pdf":m.CURRENT_PDF,"source_html":m.CURRENT_HTML,
            "edition_at_observation":"current_mutable_document","headline_mom_bp":20,
            "document_identity_crosschecked":True,
            "observation_note":"first_encountered_official_document_not_authenticated_first_receipt"}


def score(row,allow=True):
    raw=json.dumps(row,sort_keys=True).encode()
    return m.score_outcome(PLAN,raw,hashlib.sha256(raw).hexdigest(),allow_generated_test=allow)


def test_frozen_actual_public_inputs_only_no_target():
    report=m.verify_plan(PLAN)
    assert report["frozen_predictions_bp"]=={"persistence":"-10","trailing_three":"30"}
    assert not report["target_outcome_in_plan"] and not report["independent_timestamp_or_outcome_custody_verified"]
    with pytest.raises(ValueError,match="pin"):
        m.verify_plan(PLAN+b" ")


def test_synthetic_scoring_only_with_test_opt_in():
    row=generated()
    with pytest.raises(ValueError,match="scope"):
        score(row,False)
    r=score(row)
    assert r["scope"]=="generated_test_only"
    assert r["scores"]["persistence"]=={"prediction_bp":"-10","actual_minus_proxy_bp":"30","absolute_error_bp":"30","squared_error_bp2":"900"}
    assert r["scores"]["trailing_three"]["actual_minus_proxy_bp"]=="-10"
    assert not r["market_consensus_or_trading_claim"] and not r["statistical_superiority_claim"]


@pytest.mark.parametrize("mutation",["wrong_target","early_review","wrong_pin","wrong_link","not_crosschecked","not_monthly_value"])
def test_refuse_incompatible_outcome(mutation):
    row=generated()
    if mutation=="wrong_target":
        row["target_month"]="2026-11"
    elif mutation=="early_review":
        row["observed_at_utc"]="2027-01-13T13:29:59+00:00"
    elif mutation=="wrong_pin":
        row["frozen_plan_sha256"]="a"*64
    elif mutation=="wrong_link":
        row["source_pdf"]="https://example.invalid/fake.pdf"
    elif mutation=="not_crosschecked":
        row["document_identity_crosschecked"]=False
    else:
        row["status"]="no_one_month_target"
    with pytest.raises(ValueError):
        score(row)


def test_missing_target_withheld_and_reschedule_not_retune():
    row=generated()
    row.update(status="no_one_month_target",headline_mom_bp=None)
    assert score(row)["scores"] is None
    row.update(status="one_month_reported",headline_mom_bp=20,embargo_et="2027-01-14T08:30:00-05:00",
               observed_at_utc="2027-01-14T14:00:00+00:00")
    r=score(row)
    assert r["scheduled_embargo_et"]=="2027-01-13T08:30:00-05:00"
    assert r["scores"]["persistence"]["prediction_bp"]=="-10"


def test_cli_plan_only_matches_exact_freeze():
    import subprocess
    import sys

    script=ROOT/"scripts/review_bls_prospective_proxy.py"
    result=subprocess.run([sys.executable,"-I","-B",str(script),"--plan",
                           str(ROOT/"scripts/fixtures/bls_cpi_dec2026_proxy_frozen.public.json")],
                          capture_output=True,check=True)
    assert json.loads(result.stdout)==m.verify_plan(PLAN)
