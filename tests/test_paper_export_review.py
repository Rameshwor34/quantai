"""Independent discrepancy and missing-evidence review tests."""
from __future__ import annotations

import copy
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper_export_review.model import parse_plan, transform
from quantai.paper_export_review.replay import load_inputs, receipt_bytes, verify_receipt
from quantai.paper_export_review.review import study
from quantai.quote_stream.model import sha

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"scripts"/"fixtures"
PLAN="0d7e03cb76c367cff584fc716ad0b420b050d1f11debd884de1fb07969042190"
EXPORT="fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb"
SIGNALS="67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d"
QUOTES="3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0"
PAPER="3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(FIX/"paper_export_review_plan.json",PLAN,FIX/"paper_neutral_export.json",EXPORT,
                       FIX/"multi_paper_signals.json",SIGNALS,FIX/"multi_paper_quotes.json",QUOTES,PAPER)


@pytest.fixture(scope="module")
def cases(inputs):
    return {r["case_id"]:r for r in study(*inputs)["cases"]}


def _categories(case):
    return {r["category"]:r for r in case["findings"]}


def test_baseline_clear_exact(cases):
    c=cases["BASE"]
    assert c["status"]=="clear_exact" and not c["known_comparable_discrepancy"]
    assert c["complete_coverage"] and c["known_prefix_rows"]==24
    assert not c["findings"] and not c["auto_repair_performed"]


def test_fee_discrepancy_cash_escalation(cases):
    c=cases["FEE"]
    assert c["status"]=="hold_for_discrepancy"
    assert _categories(c)["fee_cents"]["first_ordinal"]==9
    assert _categories(c)["cash_ledger"]["severity"]=="critical"
    assert c["observed_delta_summary"]["fee_cents"]["signed_sum"]==1
    assert c["complete_ledger_deltas"]["aggregate_signed_deltas"]["cash_cents"]==-1


def test_redistributed_fills_same_total_not_clear(cases):
    c=cases["REDISTRIBUTED-QUANTITY"]
    assert c["known_discrepant_row_count"]==2 and c["status"]=="hold_for_discrepancy"
    assert _categories(c)["quantity_lots"]["severity"]=="critical"
    assert c["observed_delta_summary"]["lots"]=={"signed_sum":0,"absolute_sum":2,
                                                "max_absolute":1,"comparable_differing_fields":2}
    assert all(v==0 for v in c["complete_ledger_deltas"]["aggregate_signed_deltas"].values())


def test_clock_subsecond_exact_ns(cases):
    c=cases["CLOCK"]
    assert _categories(c)["source_clock"]["severity"]=="high"
    assert c["observed_delta_summary"]["source_clock_ns"]["signed_sum"]==500_000_000
    assert c["complete_coverage"] and c["known_discrepant_row_count"]==1


def test_state_mismatch_same_money(cases):
    c=cases["STATE"]
    assert {"lifecycle_state","state_ledger"}==set(_categories(c))
    assert c["complete_ledger_deltas"]["state_count_signed_deltas"]=={"cancelled":-1,"executed":0,"expired":1,"rejected":0}


def test_identity_ambiguous_no_fabricated_deltas(cases):
    c=cases["IDENTITY"]
    assert set(_categories(c))=={"order_identity"} and c["known_discrepant_row_count"]==2
    assert c["observed_delta_summary"]=={}


def test_gap_is_unknown_not_observed_discrepancy(cases):
    c=cases["GAP"]
    assert c["status"]=="hold_for_missing_evidence"
    assert not c["known_comparable_discrepancy"] and not c["complete_coverage"]
    assert c["known_prefix_rows"]==8 and c["quarantined_after_gap_rows"]==15
    assert c["complete_ledger_deltas"] is None
    assert _categories(c)["missing_coverage"]["first_ordinal"]==9


def test_both_known_fee_and_unknown_suffix(cases):
    c=cases["FEE-AND-GAP"]
    assert c["status"]=="hold_for_discrepancy_and_missing"
    assert c["known_comparable_discrepancy"] and not c["complete_coverage"]
    assert c["observed_delta_summary"]["fee_cents"]["signed_sum"]==1
    assert c["complete_ledger_deltas"] is None


def test_declared_prefix_even_all_rows_unknown(cases):
    c=cases["PREFIX-CLAIM"]
    assert c["known_prefix_rows"]==24 and c["status"]=="hold_for_missing_evidence"
    assert c["complete_ledger_deltas"] is None and _categories(c)["missing_coverage"]["first_ordinal"] is None


def test_invalid_structural_without_actual_comparative_claim(cases):
    c=cases["INVALID-PRINCIPAL"]
    assert c["status"]=="hold_for_invalid_export" and c["validation_stage"]=="schema_or_field"
    assert c["known_comparable_discrepancy"] is None and c["observed_delta_summary"] is None


def test_fixed_plan_and_original_source_immutable(inputs):
    plan,data=inputs[:2]
    original=sha(data)
    altered=transform(data,plan["cases"][1])
    assert sha(data)==original and sha(altered)!=original
    assert all(r["fee_cents"]==3 for r in altered["rows"] if r["sequence"]==9)
    bad=copy.deepcopy(plan["cases"][1])
    bad["patches"][0]["before"]=99
    with pytest.raises(ValueError,match="precondition"):
        transform(data,bad)
    bad_plan=copy.deepcopy(plan)
    bad_plan["cases"][1]["patches"].append(bad_plan["cases"][1]["patches"][0])
    with pytest.raises(ValueError,match="ambiguous"):
        parse_plan(bad_plan)


def test_independent_pin_and_receipt_redaction(inputs,tmp_path):
    with pytest.raises(ValueError):
        study(*inputs[:-1],"0"*64)
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    for forbidden in (b'"event_id"',b'"order_id"',b'"ALPHA"',b'"BETA"',b'"source_at"',b'"buy-a"',b'"sell-a"'):
        assert forbidden not in raw
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    assert verify_receipt(p,hashlib.sha256(raw).hexdigest(),*inputs)["case_count"]==10
    p.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify_receipt(p,hashlib.sha256(raw+b" ").hexdigest(),*inputs)


def test_cli_no_overwrite(tmp_path):
    p=tmp_path/"receipt.json"
    p.write_bytes(b"retain")
    cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/"review_paper_export.py"),"run",
         "--plan",str(FIX/"paper_export_review_plan.json"),"--expected-plan-sha256",PLAN,
         "--export",str(FIX/"paper_neutral_export.json"),"--expected-export-sha256",EXPORT,
         "--signals",str(FIX/"multi_paper_signals.json"),"--expected-signals-sha256",SIGNALS,
         "--quotes",str(FIX/"multi_paper_quotes.json"),"--expected-quotes-sha256",QUOTES,
         "--expected-paper-receipt-sha256",PAPER,"--out",str(p)]
    result=subprocess.run(cmd,capture_output=True,check=False,timeout=30)
    assert result.returncode==1 and p.read_bytes()==b"retain"
