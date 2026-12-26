"""Exact paired interval and concentration arithmetic with adverse bracket evidence."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.paper_pending_mark_brackets.model import parse_fixture
from quantai.paper_pending_mark_brackets.replay import load_inputs, receipt_bytes, verify
from quantai.paper_pending_mark_brackets.review import evaluate_window, linear_interval, study
from quantai.paper_post_outflow_valuation.review import study as valuation_study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="c9bda06f7be384d24787a536fb467219101d0867aae7dbe289aca605a685f0b1"
V="f487f12e9e2556c91b7f21a721311be599954ba02f937230e0186e2340ae0ab2"
U="a08d05cfb7d94455d988c6b7c482285c355d35ae6ebf10d4dad8f3a05d3f6cf7"
S="359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6"
E="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"
A="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_pending_mark_brackets.json",P,F/"paper_post_outflow_valuation.json",V,
                       F/"paper_cash_funding_review.json",U,F/"paper_settlement_boundary.json",S,
                       F/"paper_tiered_fee_parity.json",E,F/"paper_action_entitlement.json",A)


@pytest.fixture(scope="module")
def sources(inputs):
    return valuation_study(*inputs[2])["windows"]


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),inputs[2])


def test_hand_first_and_second_paired_ranges(inputs):
    first,second,*_=study(*inputs)["windows"]
    assert first["economic_proxy_interval_cents"]==[49931,50131]
    assert first["settled_only_proxy_interval_cents"]==[50000,50000]
    assert first["signed_pending_bridge_interval_cents"]==[-69,131]
    assert second["economic_proxy_interval_cents"]==[49961,50131]
    assert second["settled_only_proxy_interval_cents"]==[49972,50032]
    assert second["signed_pending_bridge_interval_cents"]==[-11,99]
    assert second["paired_same_mark_corner_count"]==4 and second["paired_corner_bridge_verified"]
    # Independent extrema subtraction would instead give [-71,159].
    assert second["independent_nav_extrema_subtracted"] is False


def test_missing_base_mark_and_unsupported_status_not_cured_by_fresh_bracket(inputs):
    stale,unsupported,overdue=study(*inputs)["windows"][2:5]
    assert stale["economic_proxy_interval_cents"] is None
    assert stale["settled_only_proxy_interval_cents"] is None
    assert stale["signed_pending_bridge_interval_cents"]==[14,114]
    assert stale["paired_corner_bridge_verified"] is False
    assert unsupported["instrument_bracket_evidence"][1]["bracket_status"]=="predecessor_status_unsupported_basis"
    assert unsupported["settled_only_proxy_interval_cents"]==[50009,50009]
    assert unsupported["economic_proxy_interval_cents"] is None
    assert overdue["settled_only_proxy_interval_cents"]==[50008,50108]


def test_partial_source_and_stale_bracket_with_valid_base(inputs):
    partial,paid,final=study(*inputs)["windows"][-3:]
    assert partial["economic_proxy_interval_cents"] is None
    assert partial["signed_pending_bridge_interval_cents"] is None
    assert paid["economic_proxy_interval_cents"]==paid["settled_only_proxy_interval_cents"]==[4031,4231]
    assert final["instrument_bracket_evidence"][1]["observed_point_unit_cents"]==56
    assert final["instrument_bracket_evidence"][1]["bracket_status"]=="stale_bracket_evidence"
    assert final["economic_proxy_interval_cents"] is None
    assert final["signed_pending_bridge_interval_cents"]==[0,0]


def test_concentration_exact_limits_straddle(inputs):
    first=study(*inputs)["windows"][0]["concentration_interval_review"]["cash"]
    assert first["conditional_interval_status"]=="all_rectangular_values_above_fictional_limit"
    final=study(*inputs)["windows"][-2]["concentration_interval_review"]["cash"]
    assert Fraction(**final["lower"])==Fraction(3031,4231)
    assert Fraction(**final["upper"])==Fraction(3031,4031)
    assert final["conditional_interval_status"]=="fictional_limit_straddled"


def test_signed_pending_coefficients_exact_not_independent_extrema():
    assert linear_interval(-461,{"A":5,"B":-10},{"A":(90,112),"B":(48,54)})==(-551,-381)
    assert linear_interval(0,{"A":0,"B":0},{})==(0,0)


def test_paired_negative_pending_leg(inputs,sources):
    source=deepcopy(sources[1])
    row=source["instrument_evidence"][1]
    row["settled_units"]=20
    row["pending_net_units"]=-10
    row["settled_marked_cents"]=1020
    row["pending_signed_marked_cents"]=-510
    source["settled_only_valuation_proxy_cents"]=50512
    source["pending_signed_mark_value_cents"]=0
    source["exact_pending_cash_and_position_bridge_cents"]=-461
    r=evaluate_window(inputs[0],inputs[0]["reviews"][1],source)
    assert r["signed_pending_bridge_interval_cents"]==[-551,-381]
    assert r["paired_corner_bridge_verified"]


def test_observed_point_outside_bracket_not_silently_expanded(inputs):
    d=deepcopy(inputs[0])
    d["brackets"][0]["high_unit_cents"]=95
    r=variant(inputs,d)["windows"][0]
    assert r["instrument_bracket_evidence"][0]["bracket_status"]=="observed_point_outside_declared_bracket"
    assert r["economic_proxy_interval_cents"] is None


def test_conflicting_bracket_and_partial_declared_scope(inputs):
    d=deepcopy(inputs[0])
    row=deepcopy(d["brackets"][0])
    row["low_unit_cents"]=91
    d["brackets"].insert(1,row)
    first=variant(inputs,d)["windows"][0]
    assert first["instrument_bracket_evidence"][0]["bracket_status"]=="conflicting_bracket_evidence"
    assert first["economic_proxy_interval_cents"] is None
    d=deepcopy(inputs[0])
    d["reviews"][0]["bracket_scope"]="partial_generated_scope"
    first=variant(inputs,d)["windows"][0]
    assert first["economic_proxy_interval_cents"] is None


def test_future_bracket_does_not_change_prior_review(inputs,sources):
    d=deepcopy(inputs[0])
    expected=evaluate_window(d,d["reviews"][0],sources[0])
    d["brackets"][-1]["high_unit_cents"]=130
    assert evaluate_window(d,d["reviews"][0],sources[0])==expected


def test_wrong_clock_or_predecessor_pin_rejected(inputs):
    d=deepcopy(inputs[0])
    d["reviews"][0]["at"]="2026-01-05T10:00:01Z"
    with pytest.raises(ValueError,match="review clock"):
        variant(inputs,d)
    d=deepcopy(inputs[0])
    d["valuation_receipt_sha256"]="0"*64
    with pytest.raises(ValueError,match="valuation receipt"):
        variant(inputs,d)


def test_invalid_bracket_currency_basis_or_range(inputs):
    d=deepcopy(inputs[0])
    d["brackets"][0]["high_unit_cents"]=89
    with pytest.raises(ValueError,match="upper bracket"):
        parse_fixture(d)
    d=deepcopy(inputs[0])
    d["brackets"][0]["currency"]="EUR"
    with pytest.raises(ValueError,match="currency"):
        parse_fixture(d)


def test_exact_receipt_tamper_and_nonexecution(inputs,tmp_path):
    raw=receipt_bytes(*inputs)
    assert raw==receipt_bytes(*inputs)
    f=tmp_path/"receipt.json"
    f.write_bytes(raw)
    pin=hashlib.sha256(raw).hexdigest()
    r=verify(f,pin,*inputs)
    assert r["actual_liquidation_or_risk_guarantee"] is False and r["actual_order_authorized"] is False
    f.write_bytes(raw.replace(b"4031",b"4032"))
    with pytest.raises(ValueError,match="exact bracket recomputation"):
        verify(f,hashlib.sha256(f.read_bytes()).hexdigest(),*inputs)
