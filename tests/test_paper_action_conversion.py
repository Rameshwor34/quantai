"""Generated mixed consideration and unknown untradeable recovery lifecycle."""
from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path

import pytest

from quantai.paper_action_entitlement.model import V2, parse_fixture
from quantai.paper_action_entitlement.replay import load_inputs, receipt_bytes
from quantai.paper_action_entitlement.review import evaluate_window, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"
S="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_action_entitlement.json",P,F/"paper_tiered_fee_parity.json",S)


def v2_fixture(base):
    data=deepcopy(base)
    data["schema"]=V2
    data["new_symbols"]=["SUCCESSOR"]
    data["events"]=[
        {"id":"mix","kind":"conversion","observed_at":"2026-01-05T10:00:00Z","announced_at":"2026-01-05T09:30:00Z",
         "effective_at":"2026-01-06T09:00:00Z","scheduled_settle_at":"2026-01-08T12:00:00Z","reason":"merger",
         "symbol":"ALPHA","units_exchanged":5,"successor_symbol":"SUCCESSOR","ratio_numerator":1,"ratio_denominator":2,"cash_cents_per_unit":10},
        {"id":"mix-pay","kind":"conversion_settlement","action_id":"mix","observed_at":"2026-01-08T12:05:00Z",
         "paid_at":"2026-01-08T12:00:00Z","received_whole_successor_units":2,"received_cash_consideration_cents":50,
         "fraction_numerator":1,"fraction_denominator":2,"cash_in_lieu_cents":7}
    ]
    data["reviews"]=[{"id":i,"at":at,"action_coverage":"complete_generated_scope","payment_coverage":"complete_generated_scope"}
                     for i,at in [("before","2026-01-05T11:00:00Z"),("pending","2026-01-06T10:00:00Z"),
                                  ("due","2026-01-08T12:03:00Z"),("settled","2026-01-08T12:06:00Z")]]
    return data


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_mixed_merger_pending_cash_and_shares_then_exact_settlement(inputs):
    data=v2_fixture(inputs[0])
    out=variant(inputs,data)
    a,b,c,d=out["windows"]
    assert out["schema"].endswith(".v2")
    assert a["conditional_generated_whole_unit_cash_ledger"]["whole_units"]=={"ALPHA":5,"BETA":10,"SUCCESSOR":0}
    assert b["observed_whole_units_diagnostic"]=={"ALPHA":0,"BETA":10,"SUCCESSOR":0}
    claim=b["pending_conversion_entitlements"][0]
    assert claim["whole_successor_due"]==2 and claim["fraction_due"]=={"numerator":1,"denominator":2}
    assert claim["cash_consideration_due_cents"]==50 and not claim["settlement_due_at_review"]
    assert b["explicit_cash_credits_diagnostic_cents"]==0 and b["conditional_generated_whole_unit_cash_ledger"] is None
    assert c["pending_conversion_entitlements"][0]["settlement_due_at_review"]
    assert c["conditional_generated_whole_unit_cash_ledger"] is None
    assert d["conditional_generated_whole_unit_cash_ledger"]=={"cash_cents":49088,"whole_units":{"ALPHA":0,"BETA":10,"SUCCESSOR":2}}
    assert d["adjusted_nav_cents"] is None and d["actual_settlement_inferred"] is False


def test_partial_tender_all_cash_no_successor_and_unsettled_release(inputs):
    data=v2_fixture(inputs[0])
    data["events"][0].update(reason="tender",units_exchanged=2,successor_symbol=None,ratio_numerator=0,ratio_denominator=1,cash_cents_per_unit=100)
    data["events"][1].update(received_whole_successor_units=0,received_cash_consideration_cents=200,fraction_numerator=0,fraction_denominator=1,cash_in_lieu_cents=0)
    run=variant(inputs,data)["windows"]
    assert run[1]["observed_whole_units_diagnostic"]["ALPHA"]==3
    assert run[1]["explicit_cash_credits_diagnostic_cents"]==0
    assert run[-1]["conditional_generated_whole_unit_cash_ledger"]["cash_cents"]==49231
    assert run[-1]["observed_whole_units_diagnostic"]["ALPHA"]==3


def test_unknown_delisting_then_explicit_final_distribution(inputs):
    data=v2_fixture(inputs[0])
    unknown={"kind":"unknown_exit","id":"unknown","symbol":"ALPHA","announced_at":"2026-01-05T09:30:00Z",
             "effective_at":"2026-01-06T08:00:00Z","observed_at":"2026-01-06T08:30:00Z"}
    data["events"][0].update(reason="delisting_final_distribution",announced_at="2026-01-06T08:30:00Z",
                             observed_at="2026-01-06T11:00:00Z",effective_at="2026-01-06T11:00:00Z",
                             successor_symbol=None,ratio_numerator=0,ratio_denominator=1,cash_cents_per_unit=0)
    data["events"].insert(0,unknown)
    data["events"][-1].update(received_whole_successor_units=0,received_cash_consideration_cents=0,
                              fraction_numerator=0,fraction_denominator=1,cash_in_lieu_cents=0)
    r=variant(inputs,data)["windows"]
    assert r[1]["unresolved_exit_symbols"]==["ALPHA"]
    assert r[1]["untradeable_units_diagnostic"]=={"ALPHA":5}
    assert r[1]["conditional_generated_whole_unit_cash_ledger"] is None
    assert r[-1]["unresolved_exit_symbols"]==[]
    assert r[-1]["conditional_generated_whole_unit_cash_ledger"]["cash_cents"]==49031
    assert r[-1]["untradeable_units_diagnostic"]=={"ALPHA":0}


def test_mismatch_does_not_credit_partial_or_unknown_payment(inputs):
    data=v2_fixture(inputs[0])
    data["events"][1]["received_whole_successor_units"]=1
    r=variant(inputs,data)["windows"][-1]
    assert r["outcome_counts"]["conversion_settlement_missing_or_mismatched_unknown"]==1
    assert r["explicit_cash_credits_diagnostic_cents"]==0
    assert r["observed_whole_units_diagnostic"]["SUCCESSOR"]==0
    assert r["conditional_generated_whole_unit_cash_ledger"] is None


def test_duplicate_settlement_idempotence_and_prefix_invariance(inputs):
    data=v2_fixture(inputs[0])
    before=evaluate_window(data,data["reviews"][1])
    duplicate=deepcopy(data["events"][-1])
    duplicate["observed_at"]="2026-01-08T12:06:00Z"
    data["events"].append(duplicate)
    r=variant(inputs,data)["windows"][-1]
    assert r["explicit_cash_credits_diagnostic_cents"]==57
    assert r["outcome_counts"]["idempotent_notice_or_payment_redelivery"]==1
    assert evaluate_window(data,data["reviews"][1])==before


def test_pending_successor_event_withheld_and_conflicting_same_time(inputs):
    data=v2_fixture(inputs[0])
    div={"id":"successor-div","kind":"dividend","symbol":"SUCCESSOR","observed_at":"2026-01-05T11:00:00Z",
         "announced_at":"2026-01-05T10:30:00Z","record_at":"2026-01-07T10:00:00Z","scheduled_pay_at":"2026-01-10T12:00:00Z","cents_per_unit":2}
    data["events"].insert(1,div)
    r=variant(inputs,data)["windows"][-1]
    assert r["outcome_counts"]["action_with_unresolved_reorganization_unknown"]==1
    assert r["conditional_generated_whole_unit_cash_ledger"] is None
    div["record_at"]="2026-01-06T09:00:00Z"
    r=variant(inputs,data)["windows"][-1]
    assert r["outcome_counts"]["ambiguous_same_time_operation"]==2
    assert r["conditional_generated_whole_unit_cash_ledger"] is None


def test_invalid_conversion_terms_refused_and_legacy_output_unchanged(inputs):
    data=v2_fixture(inputs[0])
    data["events"][0]["successor_symbol"]="ALPHA"
    with pytest.raises(ValueError,match="successor"):
        parse_fixture(data)
    old=receipt_bytes(*inputs)
    assert b'"schema":"quantai.generated-action-entitlement.receipt.v1"' in old
    assert b'pending_conversion_entitlements' not in old
