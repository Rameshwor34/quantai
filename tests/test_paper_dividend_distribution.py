import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_dividend_distribution.model import load_fixture, parse_fixture
from quantai.paper_dividend_distribution.replay import receipt_bytes, verify
from quantai.paper_dividend_distribution.review import study
from quantai.quote_stream.model import canonical, sha

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_dividend_distribution.json"
PIN="59c439989298f22488b3d88666357cab6323a408c85547d0c421bd4a73d23e92"


def fixture():
    return load_fixture(FIXTURE,PIN)


def reviews(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def test_record_entitlement_and_missing_statement():
    for a in reviews()[0]["actions"]:
        assert a["gross_entitlement_minor"]==1000
        assert a["statement_status"]=="missing_statement"
        assert a["reconciled_net_source_minor"] is None


def test_same_currency_gross_net_deduction_and_due():
    a=reviews()[1]["actions"][0]
    assert a["gross_entitlement_minor"]==1000
    assert a["stated_withheld_minor"]==150
    assert a["stated_fee_minor"]==10
    assert a["reconciled_net_source_minor"]==840
    assert a["payout_status"]=="due_unobserved"
    assert a["due_payout_unobserved"] is True
    a=reviews()[2]["actions"][0]
    assert a["payout_status"]=="matched"
    assert a["payout_source_late"] is True


def test_independently_late_fx_and_currency_minor_unit_math():
    _,due,early,late,*_=reviews()
    assert due["actions"][1]["due_payout_unobserved"] is True
    a=early["actions"][1]
    assert a["observed_payout_claim_minor"]==1280
    assert a["expected_payout_minor"] is None
    assert a["payout_status"]=="missing_fx"
    a=late["actions"][1]
    assert a["reconciled_net_source_minor"]==800
    assert a["exact_converted_minor"]=={"numerator":"1280","denominator":"1"}
    assert a["expected_payout_minor"]==1280
    assert a["payout_status"]=="matched"


def test_refund_duplicate_and_excess_remain_separate():
    a,b=reviews()[4]["actions"]
    assert a["observed_payout_claim_minor"]==840
    assert a["reconciled_recorded_refund_source_minor"]==50
    assert a["withheld_less_recorded_refunds_source_minor"]==100
    assert a["duplicate_deliveries"]["refund"]==1
    assert b["refund_status"]=="refund_exceeds_stated_withholding"
    assert b["reconciled_recorded_refund_source_minor"] is None
    assert b["observed_payout_claim_minor"]==1280


def test_partial_statement_withholds_current_distribution():
    a=reviews()[-1]["actions"][0]
    assert a["gross_entitlement_minor"]==1000
    assert a["statement_status"]=="partial_statement_scope"
    assert a["reconciled_net_source_minor"] is None
    assert a["refund_status"]=="original_distribution_unresolved"


def test_gross_and_statement_arithmetic_mismatch():
    d=fixture()
    d["events"][4]["gross_minor"]=999
    assert reviews(d)[4]["actions"][0]["statement_status"]=="gross_mismatch"
    d=fixture()
    d["events"][4]["fee_minor"]=11
    assert reviews(d)[4]["actions"][0]["statement_status"]=="statement_arithmetic_mismatch"


def test_fractional_conversion_and_stale_quote():
    d=fixture()
    d["events"][8]["denominator"]=3
    assert reviews(d)[4]["actions"][1]["payout_status"]=="fractional_destination_minor_unsupported"
    d=fixture()
    d["events"][8]["expires_at"]="2026-01-05T14:00:21Z"
    assert reviews(d)[4]["actions"][1]["payout_status"]=="conversion_clock_unsupported"


def test_strict_pair_clock_currency_and_quantity():
    d=fixture()
    d["events"][8]["from_currency"]="JPY"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][2]["source_at"]="2026-01-05T14:00:09Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][7]["currency"]="EUR"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][4]["withheld_minor"]=True
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_refund_clock_and_conflicting_identity():
    d=fixture()
    d["events"][9]["source_at"]="2026-01-05T14:00:20Z"
    d["events"][10]["source_at"]="2026-01-05T14:00:20Z"
    assert reviews(d)[4]["actions"][0]["refund_status"]=="refund_clock_not_after_payment"
    d=fixture()
    d["events"][10]["credit_minor"]=55
    assert reviews(d)[4]["actions"][0]["refund_status"]=="conflicting_refund_identity"


def test_payout_clock_and_mismatch():
    d=fixture()
    d["events"][6]["source_at"]="2026-01-05T14:00:15Z"
    assert reviews(d)[4]["actions"][0]["payout_status"]=="payment_clock_not_after_statement"
    d=fixture()
    d["events"][6]["credit_minor"]=839
    assert reviews(d)[4]["actions"][0]["payout_status"]=="payout_mismatch"


def test_prefix_and_source_pin():
    d=fixture()
    prefix=copy.deepcopy(d)
    prefix["events"]=prefix["events"][:8]
    prefix["reviews"]=prefix["reviews"][:3]
    assert reviews(prefix)==reviews(d)[:3]
    with pytest.raises(ValueError):
        load_fixture(FIXTURE,"0"*64)
    d["reviews"][0]["through_ordinal"]=3
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_exact_receipt_and_non_authority(tmp_path):
    raw=receipt_bytes(fixture(),PIN)
    path=tmp_path/"receipt.json"
    path.write_bytes(raw)
    r=verify(path,hashlib.sha256(raw).hexdigest(),fixture(),PIN)
    body=r.pop("receipt_sha256")
    assert body==sha(r)
    assert not any(r[k] for k in ("tax_rule_inferred","cash_transferred","refund_entitlement_inferred"))
    r["tax_rule_inferred"]=True
    changed=canonical(r)+b"\n"
    path.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(path,hashlib.sha256(changed).hexdigest(),fixture(),PIN)
