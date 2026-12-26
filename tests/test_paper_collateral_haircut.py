"""Exact fictional collateral, asynchronous mark/FX and no cross-pool offset tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_borrow_evidence.review import study as borrow_study
from quantai.paper_collateral_haircut.model import parse_fixture
from quantai.paper_collateral_haircut.replay import load_inputs, receipt_bytes, verify
from quantai.paper_collateral_haircut.review import evaluate_window, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="83245a9dcd51d3cf3b7bed98529d6834dacc0e8b3a5af59cd0a0592f33bc3029"
B="44e2d42e5b9bb9de09ad408d10d30658a960351b72191661af94cfd44357385d"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_collateral_haircut.json",P,F/"paper_borrow_evidence.json",B)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_exact_currency_minor_units_haircuts_and_ineligible_cash(inputs):
    first=study(*inputs)["windows"][0]
    a,b=first["pools"]
    assert a["total_eligible_credit_usd_cents"]==676
    assert b["total_eligible_credit_usd_cents"]==420
    eur=a["asset_evidence"][1]
    jpy=b["asset_evidence"][0]
    assert eur["unhaircut_base_minor"]=={"numerator":220,"denominator":1}
    assert eur["haircut_credit_usd_cents"]==176
    assert jpy["unhaircut_base_minor"]=={"numerator":600,"denominator":1}
    assert jpy["haircut_credit_usd_cents"]==420
    assert b["asset_evidence"][1]["eligibility_status"]=="explicitly_ineligible_zero_credit"


def test_fractional_credit_floors_exactly(inputs):
    d=deepcopy(inputs[0])
    d["assets"][1]["units"]=201
    d["observations"][2]["bid_minor_per_unit"]=101
    a,b=variant(inputs,d)["windows"][0]["pools"]
    assert a["asset_evidence"][1]["unhaircut_base_minor"]=={"numerator":2211,"denominator":10}
    assert a["asset_evidence"][1]["haircut_credit_usd_cents"]==176
    assert b["asset_evidence"][0]["unhaircut_base_minor"]=={"numerator":606,"denominator":1}
    assert b["asset_evidence"][0]["haircut_credit_usd_cents"]==424


def test_isolated_shortfall_not_netting_other_pool(inputs):
    windows=study(*inputs)["windows"]
    a,b=windows[2]["pools"]
    assert a["isolated_shortfall_usd_cents"]==224
    assert b["total_eligible_credit_usd_cents"]==420
    assert b["review_state"]=="fictional_isolated_requirement_met_only"
    a,b=windows[4]["pools"]
    assert a["total_eligible_credit_usd_cents"]==660 and a["required_usd_cents"]==540
    assert b["isolated_shortfall_usd_cents"]==120
    assert a["borrow_review_state_separate"]=="withheld_unknown_recall_or_collateral"
    assert windows[4]["pooled_collateral_or_cross_pool_offset_inferred"] is False


def test_stale_mark_fx_and_unknown_requirement_not_zero(inputs):
    a,b=study(*inputs)["windows"][3]["pools"]
    assert a["known_credit_lower_bound_usd_cents"]==500
    assert a["total_eligible_credit_usd_cents"] is None
    assert a["required_usd_cents"] is None
    assert a["asset_evidence"][1]["eligibility_status"]=="fx_stale_market_evidence"
    assert b["asset_evidence"][0]["eligibility_status"]=="security_stale_market_evidence"
    assert b["total_eligible_credit_usd_cents"] is None


def test_missing_fx_not_cured_by_one_hundred_percent_haircut(inputs):
    d=deepcopy(inputs[0])
    d["assets"][1]["haircut_bps"]=10000
    d["observations"]=[r for r in d["observations"] if r["id"]!="eur-0"]
    a=variant(inputs,d)["windows"][0]["pools"][0]
    assert a["asset_evidence"][1]["eligibility_status"]=="fx_missing_market_evidence"
    assert a["total_eligible_credit_usd_cents"] is None


def test_posted_cash_only_from_exact_borrow_scope(inputs):
    r=study(*inputs)
    a=r["windows"][-2]["pools"][0]
    assert a["known_credit_lower_bound_usd_cents"]==160
    assert a["asset_evidence"][0]["eligibility_status"]=="borrow_posted_cash_scope_unknown"
    assert a["total_eligible_credit_usd_cents"] is None
    assert r["restricted_short_proceeds_or_free_cash_used_as_posted_collateral"] is False


def test_conflicting_fx_identity_quarantines_not_reselect(inputs):
    d=deepcopy(inputs[0])
    r=deepcopy(d["observations"][0])
    r["bid_numerator"]=12
    d["observations"].insert(1,r)
    a=variant(inputs,d)["windows"][0]["pools"][0]
    assert a["asset_evidence"][1]["eligibility_status"]=="fx_conflicting_market_evidence"
    assert a["total_eligible_credit_usd_cents"] is None


def test_duplicate_asset_allocation_rejected(inputs):
    d=deepcopy(inputs[0])
    r=deepcopy(d["assets"][1])
    r["pool"]="pool-isolated"
    d["assets"].append(r)
    with pytest.raises(ValueError,match="duplicate asset allocation"):
        parse_fixture(d)


def test_partial_scope_remains_unknown_even_known_lower_bound(inputs):
    a,b=study(*inputs)["windows"][-1]["pools"]
    assert a["total_eligible_credit_usd_cents"]==660
    assert b["known_credit_lower_bound_usd_cents"]==315
    assert b["total_eligible_credit_usd_cents"] is None
    assert b["isolated_shortfall_usd_cents"] is None


def test_future_append_does_not_change_prior_review(inputs):
    d=deepcopy(inputs[0])
    borrow=borrow_study(*inputs[2:])["windows"][0]
    w=d["reviews"][0]
    expected=evaluate_window(d,w,borrow)
    d["observations"][-1]["bid_minor_per_unit"]=99
    assert evaluate_window(d,w,borrow)==expected


def test_exact_borrow_review_clock_and_receipt_pins(inputs):
    d=deepcopy(inputs[0])
    d["reviews"][0]["at"]="2026-01-09T09:00:02Z"
    with pytest.raises(ValueError,match="matching review clock"):
        variant(inputs,d)
    d=deepcopy(inputs[0])
    d["borrow_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="borrow receipt"):
        variant(inputs,d)


def test_receipt_recomputation_and_nonexecution(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["fx_conversion_performed"] is False and r["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"676",b"677"))
    with pytest.raises(ValueError,match="exact collateral recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
