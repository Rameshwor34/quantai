import copy
import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from quantai.research.fictional_lending_economics import evaluate

PATH = Path(__file__).parents[1] / "scripts/fixtures/financial_fictional_lending.json"


@pytest.fixture
def doc():
    return json.loads(PATH.read_bytes())


def run(doc):
    return evaluate(json.dumps(doc).encode())


def f(x):
    return None if x is None else F(x["numerator"], x["denominator"])


def test_exact_distinct_claim_debt_and_fee_bridge(doc):
    r = run(doc)
    assert r["complete_conditional_path"]
    opening = r["opening"]
    assert f(opening["conditional_equity_reference"]) == 740
    assert f(opening["eligible_collateral_reference"]) == 800
    a, b, c = r["periods"]
    assert f(a["supply_interest_units"]) == F(1, 10)
    assert f(a["debt_interest_units"]) == F(4, 5)
    assert f(a["closing_supply_claim_units"]) == F(1001, 10)
    assert f(b["debt_interest_units"]) == F(1002, 625)
    assert f(c["closing_supply_claim_units"]) == F(100) * F(1001, 1000) ** 2 * F(1002, 1000)
    assert f(c["closing_debt_units"]) == F(400) * F(1002, 1000) * F(1004, 1000) * F(1003, 1000)
    for row in r["periods"]:
        bridge = row["pnl_bridge"]
        assert sum(f(v) for k, v in bridge.items() if k != "equity_change") == f(bridge["equity_change"])
    assert f(c["state_before_any_unmodeled_resolution"]["free_cash_reference"]) == 11


def test_simple_vs_declared_compound_and_day_count(doc):
    comp = run(doc)
    doc["accrual_convention"] = "simple_on_opening_principal"
    simple = run(doc)
    assert f(simple["periods"][-1]["closing_supply_claim_units"]) == F(502, 5)
    assert f(simple["periods"][-1]["closing_debt_units"]) == F(2018, 5)
    assert f(comp["periods"][-1]["closing_debt_units"]) > f(simple["periods"][-1]["closing_debt_units"])
    doc["day_count"] = "ACT/365F"
    assert f(run(doc)["periods"][0]["supply_interest_units"]) == F(36, 365)


def test_distinct_pledged_vs_unpledged_and_impairment(doc):
    r = run(doc)
    terminal = r["periods"][-1]["state_before_any_unmodeled_resolution"]
    drop, claim, joint = [x["conditional_fixed_book_state"] for x in r["scenarios"]]
    assert drop["below_stipulated_threshold"] and joint["below_stipulated_threshold"]
    assert not claim["below_stipulated_threshold"]
    assert f(claim["eligible_collateral_reference"]) == f(terminal["eligible_collateral_reference"])
    assert f(claim["supply_claim_reference"]) == f(terminal["supply_claim_reference"]) / 4
    assert f(claim["debt_reference"]) == f(terminal["debt_reference"])
    assert f(drop["conditional_collateral_shortfall"]) == f(drop["threshold_required_reference"]) - 560
    assert all(s["outcome_after_unresolved_liquidation"] is None for s in r["scenarios"])


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_rate",
        "late_rate",
        "rate_ends_early",
        "missing_mark",
        "late_mark",
        "late_fee",
        "insufficient_cash",
        "opening_late",
        "opening_missing_mark",
    ],
)
def test_withhold_after_unsupported_prefix(doc, mutation):
    p = doc["periods"][1]
    idx = 1
    if mutation == "missing_rate":
        p["debt_rate"] = None
    elif mutation == "late_rate":
        p["supply_rate"]["observed_utc"] = p["start_utc"]
    elif mutation == "rate_ends_early":
        p["supply_rate"]["effective_until_utc"] = "2025-01-15T00:00:00Z"
    elif mutation == "missing_mark":
        p["closing_marks"]["collateral"] = None
    elif mutation == "late_mark":
        p["closing_marks"]["supply"]["observed_utc"] = doc["report_utc"]
    elif mutation == "late_fee":
        p["hypothetical_fee"]["observed_utc"] = doc["report_utc"]
    elif mutation == "insufficient_cash":
        p["hypothetical_fee"]["stipulated_units"] = "100"
    elif mutation == "opening_late":
        doc["opening"]["observed_utc"] = doc["opening"]["effective_utc"]
        idx = 0
    else:
        doc["opening"]["opening_marks"]["debt"] = None
        idx = 0
    r = run(doc)
    assert not r["complete_conditional_path"]
    assert r["periods"][idx]["state_before_any_unmodeled_resolution"] is None
    assert all(p["closing_debt_units"] is None for p in r["periods"][idx:])
    assert all(s["conditional_fixed_book_state"] is None for s in r["scenarios"])


def test_observed_threshold_breach_stops_even_if_later_recovers(doc):
    doc["periods"][1]["closing_marks"]["collateral"]["value"] = "40"
    r = run(doc)
    assert r["periods"][0]["status"] == "conditional_supported"
    assert r["periods"][1]["status"] == "stipulated_threshold_breach_resolution_unknown"
    assert r["periods"][1]["state_before_any_unmodeled_resolution"]["below_stipulated_threshold"]
    assert r["periods"][2]["closing_supply_claim_units"] is None
    assert r["economic_resolution_after_breach"] is None


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_units",
        "unknown_scope",
        "negative_debt",
        "negative_fee",
        "wrong_mark_endpoint",
        "future_published_fee",
        "gap",
        "duplicate_period",
        "duplicate_stress",
        "excess_recovery",
        "interval_rate_negative",
        "wrong_convention",
        "unknown_extra",
    ],
)
def test_invalid_contract(doc, mutation):
    p = doc["periods"][0]
    if mutation == "duplicate_units":
        doc["opening"]["supply_id"] = doc["opening"]["collateral_id"]
    elif mutation == "unknown_scope":
        doc["classification"] = "market"
    elif mutation == "negative_debt":
        doc["opening"]["debt_principal_units"] = "-1"
    elif mutation == "negative_fee":
        p["hypothetical_fee"]["stipulated_units"] = "-1"
    elif mutation == "wrong_mark_endpoint":
        p["closing_marks"]["supply"]["source_utc"] = p["start_utc"]
    elif mutation == "future_published_fee":
        p["hypothetical_fee"]["published_utc"] = p["start_utc"]
    elif mutation == "gap":
        doc["periods"][1]["start_utc"] = "2025-01-12T00:00:00Z"
    elif mutation == "duplicate_period":
        doc["periods"][1]["period_id"] = p["period_id"]
    elif mutation == "duplicate_stress":
        doc["scenarios"].append(copy.deepcopy(doc["scenarios"][0]))
    elif mutation == "excess_recovery":
        doc["scenarios"][0]["collateral_recovery_fraction"] = "1.1"
    elif mutation == "interval_rate_negative":
        p["supply_rate"]["annual_rate_bp"] = -1
    elif mutation == "wrong_convention":
        doc["accrual_convention"] = "unknown"
    else:
        doc["wallet"] = "not_supported"
    with pytest.raises(ValueError):
        run(doc)


def test_generated_receipt_recomputes():
    import hashlib

    x = evaluate(PATH.read_bytes())
    sha = x.pop("receipt_sha256")
    assert hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == sha
