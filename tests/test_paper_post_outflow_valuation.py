"""Exact matched accounting versus valuation, unsupported and stale evidence tests."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.paper_cash_funding_review.review import study as funding_study
from quantai.paper_post_outflow_valuation.model import parse_fixture
from quantai.paper_post_outflow_valuation.replay import load_inputs, receipt_bytes, verify
from quantai.paper_post_outflow_valuation.review import evaluate_window, study
from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.quote_stream.model import canonical, sha

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="f487f12e9e2556c91b7f21a721311be599954ba02f937230e0186e2340ae0ab2"
U="a08d05cfb7d94455d988c6b7c482285c355d35ae6ebf10d4dad8f3a05d3f6cf7"
S="359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6"
E="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"
A="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_post_outflow_valuation.json",P,F/"paper_cash_funding_review.json",U,
                       F/"paper_settlement_boundary.json",S,F/"paper_tiered_fee_parity.json",E,
                       F/"paper_action_entitlement.json",A)


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


@pytest.fixture(scope="module")
def predecessors(inputs):
    return settlement_study(*inputs[4:])["windows"],funding_study(*inputs[2:])["windows"]


def test_exact_trade_close_and_partial_settlement_bridge(inputs):
    first,second,*_=study(*inputs)["windows"]
    assert first["economic_valuation_proxy_cents"]==50031
    assert first["settled_only_valuation_proxy_cents"]==50000
    assert first["exact_pending_cash_and_position_bridge_cents"]==31
    assert first["held_commitments_not_nav_debits_cents"]==46000
    assert second["economic_valuation_proxy_cents"]==50051
    assert second["settled_only_valuation_proxy_cents"]==50002
    assert second["exact_pending_cash_and_position_bridge_cents"]==49


def test_stale_and_unsupported_mark_unknown_not_zero(inputs):
    stale,unsupported,overdue=study(*inputs)["windows"][2:5]
    assert stale["instrument_evidence"][1]["mark_status"]=="mark_stale_evidence"
    assert stale["economic_valuation_proxy_cents"] is None
    assert stale["settled_only_valuation_proxy_cents"] is None
    assert unsupported["instrument_evidence"][1]["mark_status"]=="status_unsupported_basis"
    assert unsupported["economic_valuation_proxy_cents"] is None
    assert unsupported["settled_only_valuation_proxy_cents"]==50009
    assert overdue["settled_only_valuation_proxy_cents"]==50073
    assert overdue["economic_valuation_proxy_cents"] is None
    assert all(r["concentration_review"] is None for r in (stale,unsupported,overdue))


def test_fresh_marks_do_not_cure_partial_accounting_scope(inputs):
    row=study(*inputs)["windows"][5]
    assert all(i["mark_status"]=="observed_supported_mark" for i in row["instrument_evidence"])
    assert row["economic_valuation_proxy_cents"] is None
    assert row["settled_only_valuation_proxy_cents"] is None


def test_explicit_debit_adjustment_not_hold_and_no_action_merge(inputs):
    paid,final=study(*inputs)["windows"][-2:]
    assert paid["observed_explicit_debit_cents"]==46000
    assert paid["held_commitments_not_nav_debits_cents"]==1000
    assert paid["post_debit_economic_cash_diagnostic_cents"]==3031
    assert paid["economic_valuation_proxy_cents"]==paid["settled_only_valuation_proxy_cents"]==4131
    assert final["economic_valuation_proxy_cents"]==4151
    assert final["exact_pending_cash_and_position_bridge_cents"]==0
    assert final["incompatible_corporate_action_ledger_merged"] is False


def test_exact_concentration_mass_and_threshold(inputs):
    first=study(*inputs)["windows"][0]["concentration_review"]
    assert first["fictional_cash_limit_met"] is False
    final=study(*inputs)["windows"][-1]["concentration_review"]
    def fraction(v):
        return Fraction(v["numerator"],v["denominator"])
    assert fraction(final["cash_fraction"])+sum(fraction(v) for v in final["instrument_fractions"].values())==1
    assert final["fictional_cash_limit_met"] is True
    assert final["fictional_single_position_limit_met"] is True


def test_signed_pending_units_bridge_negative_leg(inputs,predecessors):
    s=deepcopy(predecessors[0][1])
    f=deepcopy(predecessors[1][1])
    # Arithmetic helper adversarial case: settled BETA inventory exceeds
    # economic holdings by 10 units (separately pending delivery).
    s["settled_units_diagnostic"]["BETA"]=20
    s["pending_net_units"]["BETA"]=-10
    f["settlement_review_sha256"]=sha(s)
    r=evaluate_window(inputs[0],inputs[0]["reviews"][1],s,f)
    assert r["instrument_evidence"][1]["pending_signed_marked_cents"]==-510
    assert r["economic_valuation_proxy_cents"]==r["settled_only_valuation_proxy_cents"]+r["exact_pending_cash_and_position_bridge_cents"]


def test_incompatible_review_clock_or_commitment_rejected(inputs,predecessors):
    s=deepcopy(predecessors[0][0])
    f=deepcopy(predecessors[1][0])
    f["settlement_review_sha256"]="0"*64
    with pytest.raises(ValueError,match="commitment"):
        evaluate_window(inputs[0],inputs[0]["reviews"][0],s,f)
    d=deepcopy(inputs[0])
    d["reviews"][0]["at"]="2026-01-05T10:00:01Z"
    with pytest.raises(ValueError,match="clock"):
        variant(inputs,d)


def test_broken_cash_or_unit_bridge_rejected(inputs,predecessors):
    s=deepcopy(predecessors[0][0])
    f=deepcopy(predecessors[1][0])
    s["pending_net_units"]["ALPHA"]=4
    f["settlement_review_sha256"]=sha(s)
    with pytest.raises(ArithmeticError,match="pending unit"):
        evaluate_window(inputs[0],inputs[0]["reviews"][0],s,f)
    s=deepcopy(predecessors[0][0])
    f=deepcopy(predecessors[1][0])
    f["mechanical_cash_after_explicit_debits_cents"]=49999
    with pytest.raises(ArithmeticError,match="cash bridge"):
        evaluate_window(inputs[0],inputs[0]["reviews"][0],s,f)


def test_missing_or_conflicting_status_cannot_use_fresh_mark(inputs):
    d=deepcopy(inputs[0])
    d["observations"]=[x for x in d["observations"] if x["id"]!="s-1-BETA"]
    first=variant(inputs,d)["windows"][0]
    assert first["instrument_evidence"][1]["mark_status"]=="status_missing_evidence"
    assert first["economic_valuation_proxy_cents"] is None
    d=deepcopy(inputs[0])
    x=deepcopy(d["observations"][1])
    x["valuation_status"]="unknown"
    d["observations"].insert(2,x)
    first=variant(inputs,d)["windows"][0]
    assert first["instrument_evidence"][1]["mark_status"]=="status_conflicting_evidence"
    assert first["economic_valuation_proxy_cents"] is None


def test_future_append_keeps_prior_and_wrong_basis_refused(inputs,predecessors):
    d=deepcopy(inputs[0])
    w=d["reviews"][0]
    before=evaluate_window(d,w,predecessors[0][0],predecessors[1][0])
    d["observations"][-1]["bid_unit_cents"]=99
    assert evaluate_window(d,w,predecessors[0][0],predecessors[1][0])==before
    d["observations"][-1]["price_basis"]="adjusted-action-ledger"
    with pytest.raises(ValueError,match="mark basis"):
        parse_fixture(d)


def test_wrong_expected_receipt_fails_closed(inputs):
    d=deepcopy(inputs[0])
    d["expected_receipts"]["funding"]="0"*64
    with pytest.raises(ValueError,match="predecessor receipts"):
        variant(inputs,d)


def test_exact_receipt_and_nonexecution(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_nav_or_execution_inferred"] is False and r["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"4151",b"4152"))
    with pytest.raises(ValueError,match="exact valuation recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
