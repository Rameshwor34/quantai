"""Generated right positions, explicit resolution and expiry cash ledger."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import pytest

from quantai.paper_action_entitlement.model import V3, parse_fixture
from quantai.paper_action_entitlement.replay import load_inputs, receipt_bytes
from quantai.paper_action_entitlement.review import evaluate_window, study
from quantai.quote_stream.model import canonical

F=Path(__file__).resolve().parents[1]/"scripts"/"fixtures"
P="ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3"
S="54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51"


@pytest.fixture(scope="module")
def inputs():
    return load_inputs(F/"paper_action_entitlement.json",P,F/"paper_tiered_fee_parity.json",S)


def v3_fixture(base):
    data=copy.deepcopy(base)
    data["schema"]=V3
    data["new_symbols"]=["SUBSCRIPTION"]
    data["events"]=[
        {"id":"right","kind":"rights_notice","right_type":"subscription_right","symbol":"ALPHA","subscription_symbol":"SUBSCRIPTION",
         "announced_at":"2026-01-05T09:30:00Z","observed_at":"2026-01-05T10:00:00Z","record_at":"2026-01-06T09:00:00Z",
         "expires_at":"2026-01-09T12:00:00Z","rights_numerator":1,"rights_denominator":2,"shares_per_right":1,"subscription_cents_per_share":500},
        {"id":"exercise","kind":"rights_resolution","action_id":"right","outcome":"exercise","resolved_at":"2026-01-07T09:00:00Z",
         "observed_at":"2026-01-07T10:00:00Z","resolved_whole_rights":1,"fraction_numerator":0,"fraction_denominator":1,
         "received_shares":1,"cash_credit_cents":0,"cash_debit_cents":500},
        {"id":"sale","kind":"rights_resolution","action_id":"right","outcome":"sale","resolved_at":"2026-01-08T09:00:00Z",
         "observed_at":"2026-01-08T10:00:00Z","resolved_whole_rights":1,"fraction_numerator":0,"fraction_denominator":1,
         "received_shares":0,"cash_credit_cents":70,"cash_debit_cents":0},
        {"id":"lapse","kind":"rights_resolution","action_id":"right","outcome":"lapse","resolved_at":"2026-01-09T12:00:00Z",
         "observed_at":"2026-01-09T12:05:00Z","resolved_whole_rights":0,"fraction_numerator":1,"fraction_denominator":2,
         "received_shares":0,"cash_credit_cents":0,"cash_debit_cents":0}]
    data["reviews"]=[{"id":i,"at":at,"action_coverage":"complete_generated_scope","payment_coverage":"complete_generated_scope"}
                     for i,at in [("record","2026-01-06T10:00:00Z"),("exercise","2026-01-07T11:00:00Z"),
                                  ("sale","2026-01-08T11:00:00Z"),("expired","2026-01-09T12:03:00Z"),
                                  ("resolved","2026-01-09T12:06:00Z")]]
    return data


def variant(inputs,d):
    return study(d,hashlib.sha256(canonical(d)+b"\n").hexdigest(),*inputs[2:])


def test_exercise_sale_and_explicit_expiry_separate_from_stock(inputs):
    data=v3_fixture(inputs[0])
    out=variant(inputs,data)
    a,b,c,expired,final=out["windows"]
    assert out["schema"].endswith(".v3")
    assert a["rights_entitlement_witness"][0]["exact_rights"]=={"numerator":5,"denominator":2}
    assert a["observed_whole_units_diagnostic"]["ALPHA"]==5
    assert a["observed_whole_units_diagnostic"]["SUBSCRIPTION"]==0
    assert b["observed_whole_units_diagnostic"]["SUBSCRIPTION"]==1
    assert b["explicit_cash_debits_diagnostic_cents"]==500
    assert c["explicit_cash_credits_diagnostic_cents"]==70 and c["net_cash_change_diagnostic_cents"]==-430
    assert expired["conditional_generated_whole_unit_cash_ledger"] is None
    assert expired["pending_subscription_or_warrant_rights"][0]["expiry_reached"]
    assert expired["pending_subscription_or_warrant_rights"][0]["fraction"]=={"numerator":1,"denominator":2}
    assert final["conditional_generated_whole_unit_cash_ledger"]=={"cash_cents":48601,"whole_units":{"ALPHA":5,"BETA":10,"SUBSCRIPTION":1}}
    assert len(final["rights_resolution_witness"])==3 and final["adjusted_nav_cents"] is None


def test_unknown_exercise_cash_or_overresolution_not_credited(inputs):
    d=v3_fixture(inputs[0])
    d["events"][1]["cash_debit_cents"]=499
    r=variant(inputs,d)["windows"][1]
    assert r["outcome_counts"]["rights_resolution_terms_clock_or_cash_unknown"]==1
    assert r["observed_whole_units_diagnostic"]["SUBSCRIPTION"]==0 and r["explicit_cash_debits_diagnostic_cents"]==0
    d=v3_fixture(inputs[0])
    d["events"][2]["resolved_whole_rights"]=2
    r=variant(inputs,d)["windows"][2]
    assert r["outcome_counts"]["rights_resolution_missing_or_excess_unknown"]==1
    assert r["explicit_cash_credits_diagnostic_cents"]==0


def test_cannot_assume_expiry_disposition_or_exercise_after_expiry(inputs):
    d=v3_fixture(inputs[0])
    d["events"].pop()
    r=variant(inputs,d)["windows"][-1]
    assert r["pending_subscription_or_warrant_rights"][0]["expiry_reached"]
    assert r["conditional_generated_whole_unit_cash_ledger"] is None
    d=v3_fixture(inputs[0])
    d["events"][0]["expires_at"]="2026-01-07T08:59:00Z"
    r=variant(inputs,d)["windows"][1]
    assert r["outcome_counts"]["rights_resolution_terms_clock_or_cash_unknown"]==1


def test_fraction_cash_payment_exact_and_duplicate_prefix_unchanged(inputs):
    d=v3_fixture(inputs[0])
    before=evaluate_window(d,d["reviews"][0])
    d["events"][-1].update(outcome="fraction_cash",cash_credit_cents=11)
    duplicate=copy.deepcopy(d["events"][-1])
    duplicate["observed_at"]="2026-01-09T12:06:00Z"
    d["events"].append(duplicate)
    r=variant(inputs,d)["windows"][-1]
    assert r["explicit_cash_credits_diagnostic_cents"]==81
    assert r["net_cash_change_diagnostic_cents"]==-419
    assert r["outcome_counts"]["idempotent_notice_or_payment_redelivery"]==1
    assert evaluate_window(d,d["reviews"][0])==before


def test_invalid_expiry_and_legacy_v1_preserved(inputs):
    d=v3_fixture(inputs[0])
    d["events"][0]["expires_at"]="2026-01-06T08:00:00Z"
    with pytest.raises(ValueError,match="expiry"):
        parse_fixture(d)
    assert hashlib.sha256(receipt_bytes(*inputs)).hexdigest()=="61645eff91a957dc63e7de7dc6d468d74443d6d9ea15175fe8a5d40da0f38323"


def test_stipulated_warrant_exercise_requires_funded_cash(inputs):
    d=v3_fixture(inputs[0])
    d["events"][0].update(right_type="warrant",subscription_cents_per_share=100000)
    d["events"][1]["cash_debit_cents"]=100000
    r=variant(inputs,d)["windows"][1]
    assert r["pending_subscription_or_warrant_rights"][0]["right_type"]=="warrant"
    assert r["outcome_counts"]["rights_resolution_terms_clock_or_cash_unknown"]==1
    assert r["observed_whole_units_diagnostic"]["SUBSCRIPTION"]==0
    assert r["net_cash_change_diagnostic_cents"]==0
