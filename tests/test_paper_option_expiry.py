import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_option_expiry.model import load_fixture, parse_fixture
from quantai.paper_option_expiry.replay import receipt_bytes, verify
from quantai.paper_option_expiry.review import study
from quantai.quote_stream.model import canonical, sha

FIXTURE=Path(__file__).resolve().parents[1]/"scripts/fixtures/paper_option_expiry.json"
PIN="c2f2d10a9d3947802b47f2ea0ef8c4b3b468e673ab301dbf545c52a1ef930ff9"


def fixture():
    return load_fixture(FIXTURE,PIN)


def reviews(d=None):
    return study(fixture() if d is None else d,PIN)["reviews"]


def test_physical_call_long_and_explicit_expiry():
    c=reviews()[0]["contracts"][0]
    assert c["expected_signed_cash_minor"]==-1000
    assert c["expected_signed_underlying_units"]==10
    assert c["all_dispositions_reconciled"] is True
    assert c["dispositions"][1]["status"]=="explicit_expiry_no_delivery"


def test_short_put_assignment_unallocated_then_exact_delivery():
    early,_,due,expiry,partial,final=reviews()
    c=early["contracts"][1]
    assert c["unallocated_contracts"]==1
    assert c["expected_signed_cash_minor"] is None
    assert due["contracts"][1]["unallocated_contracts"]==1
    c=expiry["contracts"][1]
    assert c["pending_signed_cash_minor"]==-5000
    assert c["pending_signed_underlying_units"]==25
    assert c["signed_cash_minor_bridge"] is True
    assert partial["contracts"][1]["expected_signed_cash_minor"] is None
    c=final["contracts"][1]
    assert c["matched_signed_cash_minor"]==-5000
    assert c["matched_signed_underlying_units"]==25
    assert c["duplicate_settlements"]==1
    assert c["dispositions"][0]["settlement_source_late"] is True


def test_cash_reference_delay_and_amount_mismatch():
    early,ref,*_=reviews()
    c=early["contracts"][2]
    assert c["dispositions"][0]["expected_signed_cash_minor"] is None
    assert c["dispositions"][0]["observed_signed_cash_minor"]==-301
    c=ref["contracts"][2]
    assert c["expected_signed_cash_minor"]==-300
    assert c["expected_signed_underlying_units"]==0
    assert c["dispositions"][0]["status"]=="settlement_mismatch"
    assert c["signed_cash_minor_bridge"] is None


def test_overallocation_withholds_and_conflicting_identity():
    d=fixture()
    d["events"][0]["contracts"]=2
    c=reviews(d)[-1]["contracts"][0]
    assert c["overallocated"] is True
    assert c["unallocated_contracts"] is None
    d=fixture()
    d["events"][1]["id"]="ce"
    c=reviews(d)[-1]["contracts"][0]
    assert c["conflicting_disposition_identities"]==1
    assert c["complete_disposition_obligations"] is False


def test_wrong_cash_physical_orphan_and_conflicts():
    d=fixture()
    d["events"][9]["signed_underlying_units"]=24
    assert reviews(d)[-1]["contracts"][1]["dispositions"][0]["status"]=="conflicting_settlement"
    d=fixture()
    for r in d["events"][-2:]:
        r["disposition_id"]="unknown"
    c=reviews(d)[-1]["contracts"][1]
    assert c["orphan_settlement_targets"]==1
    assert c["signed_cash_minor_bridge"] is None


def test_unexpected_expiry_settlement():
    d=fixture()
    d["events"][4]["disposition_id"]="cx"
    c=reviews(d)[-1]["contracts"][0]
    assert c["dispositions"][1]["status"]=="unexpected_settlement_for_expiry"
    assert c["all_dispositions_reconciled"] is False


def test_short_physical_call_and_cash_put_sign():
    d=fixture()
    d["contracts"][1]["type"]="call"
    c=reviews(d)[-1]["contracts"][1]
    assert c["expected_signed_cash_minor"]==5000
    assert c["expected_signed_underlying_units"]==-25
    d=fixture()
    d["contracts"][2]["type"]="put"
    d["events"][7]["price_minor_per_unit"]=70
    assert reviews(d)[-1]["contracts"][2]["expected_signed_cash_minor"]==-300


def test_out_of_money_no_inferred_disposition_and_zero_requires_explicit():
    d=fixture()
    d["events"][7]["price_minor_per_unit"]=50
    c=reviews(d)[-1]["contracts"][2]
    assert c["expected_signed_cash_minor"]==0
    assert c["dispositions"][0]["status"]=="settlement_mismatch"
    assert c["dispositions"][0]["action"]=="assignment"


def test_strict_contract_clock_currency_and_action():
    d=fixture()
    d["events"][0]["action"]="assignment"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][4]["currency"]="JPY"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][0]["source_at"]="2026-01-05T14:00:09Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["contracts"][1]["minor_units"]=2
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_prefix_time_and_source_pin():
    d=fixture()
    prefix=copy.deepcopy(d)
    prefix["events"]=prefix["events"][:8]
    prefix["reviews"]=prefix["reviews"][:3]
    assert reviews(prefix)==reviews(d)[:3]
    d["reviews"][0]["through_ordinal"]=5
    with pytest.raises(ValueError):
        parse_fixture(d)
    with pytest.raises(ValueError):
        load_fixture(FIXTURE,"0"*64)


def test_settlement_clock_and_strict_unit_type():
    d=fixture()
    d["events"][4]["source_at"]="2026-01-05T14:00:10Z"
    with pytest.raises(ValueError):
        parse_fixture(d)
    d=fixture()
    d["events"][4]["signed_underlying_units"]=True
    with pytest.raises(ValueError):
        parse_fixture(d)


def test_receipt_exact_independent_recompute(tmp_path):
    raw=receipt_bytes(fixture(),PIN)
    p=tmp_path/"receipt.json"
    p.write_bytes(raw)
    r=verify(p,hashlib.sha256(raw).hexdigest(),fixture(),PIN)
    body=r.pop("receipt_sha256")
    assert body==sha(r)
    assert not any(r[k] for k in ("actual_exercise_performed","cash_or_underlying_transferred","margin_or_risk_model"))
    r["actual_exercise_performed"]=True
    changed=canonical(r)+b"\n"
    p.write_bytes(changed)
    with pytest.raises(ValueError):
        verify(p,hashlib.sha256(changed).hexdigest(),fixture(),PIN)
