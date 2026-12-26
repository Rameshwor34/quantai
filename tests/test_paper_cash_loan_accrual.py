import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_cash_loan_accrual.model import load_fixture, parse_fixture
from quantai.paper_cash_loan_accrual.replay import receipt_bytes, verify
from quantai.paper_cash_loan_accrual.review import study
from quantai.quote_stream.model import canonical, sha

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_cash_loan_accrual.json"
PIN="be56d2186151e871fe8d0f98516d62eb07b0cbc303cd72eafdbfd098b955393d"


def fixture():
    return load_fixture(FIXTURE,PIN)


def reviews(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def test_exact_fraction_and_rounding_ceiling():
    usd=reviews()[0]["loans"][0]
    assert usd["conditional_principal_minor"]==150000
    assert usd["completed_periods"][0]["raw_interest_minor"]=={"numerator":"25","denominator":"2"}
    assert usd["rounded_accrued_interest_minor"]==13
    assert usd["pending_interest_minor"]==13
    assert usd["completed_periods"][0]["status"]=="due_unobserved"
    assert usd["accrual_equals_matched_plus_pending"] is True


def test_jpy_repaid_principal_but_interest_separate():
    jpy=reviews()[0]["loans"][1]
    assert jpy["minor_units"]==0
    assert jpy["conditional_principal_minor"]==0
    assert jpy["observed_principal_repayment_minor"]==200000
    assert jpy["rounded_accrued_interest_minor"]==20
    assert jpy["matched_debit_minor"]==20


def test_late_debit_duplicate_and_no_capitalization():
    usd=reviews()[1]["loans"][0]
    assert usd["conditional_principal_minor"]==150000
    assert usd["matched_debit_minor"]==13
    assert usd["pending_interest_minor"]==0
    assert usd["duplicate_debit"]==1
    assert usd["completed_periods"][0]["debit_source_late"] is True


def test_late_rate_does_not_reconstruct_earlier_review_and_mismatch():
    _,_,early,late,_=reviews()
    a=early["loans"][0]
    assert a["completed_periods"][1]["accrual_unknown_reason"]=="missing_rate"
    assert a["completed_periods"][1]["observed_debit_minor"]==14
    assert a["rounded_accrued_interest_minor"] is None
    b=late["loans"][0]
    assert b["conditional_principal_minor"]==100000
    assert b["rounded_accrued_interest_minor"]==26
    assert b["completed_periods"][1]["raw_interest_minor"]=={"numerator":"25","denominator":"2"}
    assert b["completed_periods"][1]["status"]=="debit_mismatch"
    assert b["matched_debit_minor"]==13
    assert b["accrual_equals_matched_plus_pending"] is None


def test_partial_coverage_and_rate_or_debit_scope():
    usd=reviews()[-1]["loans"][0]
    assert usd["conditional_principal_minor"] is None
    assert usd["rounded_accrued_interest_minor"] is None
    d=fixture()
    d["reviews"][0]["coverage"]["generated-usd"]["rate"]="partial_generated_scope"
    assert reviews(d)[0]["loans"][0]["completed_periods"][0]["accrual_unknown_reason"]=="partial_rate_scope"
    d=fixture()
    d["reviews"][1]["coverage"]["generated-usd"]["debit"]="partial_generated_scope"
    assert reviews(d)[1]["loans"][0]["accrual_equals_matched_plus_pending"] is None


def test_principal_underflow_and_ambiguous_clock_withhold():
    d=fixture()
    d["events"][7]["signed_minor"]=-150001
    assert reviews(d)[3]["loans"][0]["principal_unknown_reason"]=="principal_outside_supported_balance"
    d=fixture()
    d["events"][7]["source_at"]="2026-01-01T12:00:00Z"
    assert reviews(d)[3]["loans"][0]["principal_unknown_reason"]=="ambiguous_principal_source_clock"


def test_debit_conflict_and_rate_collision():
    d=fixture()
    d["events"][6]["debit_minor"]=12
    usd=reviews(d)[1]["loans"][0]
    assert usd["completed_periods"][0]["status"]=="conflicting_debit"
    assert usd["accrual_equals_matched_plus_pending"] is None
    d=fixture()
    d["events"][6]=dict(ordinal=7,id="ur-conflict",kind="rate",loan="generated-usd",
                        source_at="2026-01-01T00:00:00Z",observed_at="2026-01-02T03:00:00Z",
                        period=1,annual_bps=500)
    assert reviews(d)[1]["loans"][0]["completed_periods"][0]["accrual_unknown_reason"]=="conflicting_rate"


def test_boundary_change_counts_next_period_not_previous():
    d=fixture()
    d["events"][7]["source_at"]="2026-01-02T00:00:00Z"
    usd=reviews(d)[3]["loans"][0]
    assert usd["completed_periods"][0]["rounded_interest_minor"]==13
    assert usd["completed_periods"][1]["rounded_interest_minor"]==10


def test_strict_currency_rate_days_and_clock():
    d=fixture()
    d["events"][4]["currency"]="USD"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][0]["annual_bps"]=-1
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["loans"][0]["periods"][1]["starts_at"]="2026-01-02T01:00:00Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][4]["source_at"]="2026-01-02T00:00:00Z"
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_prefix_and_receipt_input_pin():
    d=fixture()
    prefix=copy.deepcopy(d)
    prefix["events"]=prefix["events"][:7]
    prefix["reviews"]=prefix["reviews"][:2]
    assert reviews(prefix)==reviews(d)[:2]
    with pytest.raises(ValueError):
        load_fixture(FIXTURE,"0"*64)
    d["reviews"][0]["through_ordinal"]=4
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_no_explicit_zero_debit_inference():
    d=fixture()
    d["events"][0]["annual_bps"]=0
    usd=reviews(d)[0]["loans"][0]
    assert usd["rounded_accrued_interest_minor"]==0
    assert usd["completed_periods"][0]["status"]=="due_unobserved"
    assert usd["completed_periods"][0]["observed_debit_minor"] is None


def test_independent_receipt_exact_verification(tmp_path):
    raw=receipt_bytes(fixture(),PIN)
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    r=verify(p,hashlib.sha256(raw).hexdigest(),fixture(),PIN)
    result=r.pop("receipt_sha256")
    assert result==sha(r)
    assert not any(r[k] for k in ("actual_funds_transferred","interest_capitalized","margin_or_liquidation_computed"))
    r["actual_funds_transferred"]=True
    changed=canonical(r)+b"\n"
    p.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(p,hashlib.sha256(changed).hexdigest(),fixture(),PIN)
