"""Exact generated isolated default and recovery-timing witnesses."""

import copy
import hashlib
import json
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

from quantai.portfolio.counterparty_recovery_review import MODES, evaluate

ROOT = Path(__file__).parents[1]
FIXTURE = ROOT / "scripts/fixtures/financial_counterparty_recovery_generated.json"


@pytest.fixture
def doc():
    return json.loads(FIXTURE.read_bytes())


def run(doc):
    return evaluate(json.dumps(doc).encode())


def f(x):
    return None if x is None else F(**x)


def test_exact_isolated_legal_entity_and_pool_netting(doc):
    r = run(doc)
    assert f(r["opening_nominal_equity"]) == 2860
    s = r["scenarios"]["ISOLATED-A"]
    assert s["all_affected_pools"] == ["POOL-A1", "POOL-A2"]
    assert s["all_affected_venues"] == ["VENUE-A", "VENUE-A-SUB"]
    g, n = [s["modes"][m] for m in MODES]
    # A1 custody 1000 × .4 + gross receivable 300 × .5 - full liability 200 =350;
    # net derivative receivable only (300-200)×.5 and no derivative liability =450.
    a, b, c = g["pool_results"]
    assert f(a["conditional_terminal_nominal_net_reference"]) == 350
    assert f(n["pool_results"][0]["conditional_terminal_nominal_net_reference"]) == 450
    assert f(n["pool_results"][0]["positive_closeout_claim_principal"]) == 100
    assert f(n["pool_results"][0]["full_negative_closeout_liability"]) == 0
    assert (
        f(a["conditional_custody_nominal_recovery"])
        == f(n["pool_results"][0]["conditional_custody_nominal_recovery"])
        == 400
    )
    # A2 is separate in same legal entity and not eligible to net.
    assert f(b["conditional_terminal_nominal_net_reference"]) == 255
    assert b == n["pool_results"][1]
    assert c == n["pool_results"][2] and not c["default_affected"]
    assert f(c["conditional_terminal_nominal_net_reference"]) == 980
    assert f(g["conditional_terminal_nominal_equity_before_independent_cash_demands"]) == 1885
    assert f(n["conditional_terminal_nominal_equity_before_independent_cash_demands"]) == 1985
    assert f(g["conditional_economic_loss_before_independent_cash_demands"]) == 975
    assert f(n["conditional_economic_loss_before_independent_cash_demands"]) == 875
    assert f(s["netting_minus_gross_nominal_loss"]) == -100


def test_cash_timing_before_nominal_recovery_and_earlier_gap(doc):
    s = run(doc)["scenarios"]["ISOLATED-A"]["modes"]
    gross, net = [s[m] for m in MODES]
    assert [f(x["conditional_full_net_cash"]) for x in gross["timeline"]] == [30, -70, 330, 80, 255, 555]
    assert [f(x["conditional_full_net_cash"]) for x in net["timeline"]] == [230, 130, 530, 280, 355, 655]
    assert f(gross["timeline"][0]["known_nominal_recoveries_not_yet_scheduled_settled"]) == 875
    assert f(gross["timeline"][0]["known_cumulative_scheduled_recovery_cash"]) == 0
    assert f(gross["timeline"][1]["conditional_full_funding_gap"]) == 70
    assert f(gross["timeline"][2]["conditional_full_funding_gap"]) == 0
    assert f(gross["timeline"][2]["conditional_pre_receipt_funding_gap"]) == 70
    assert gross["first_known_conditional_pre_receipt_funding_gap_checkpoint"].startswith("2025-01-03")
    assert net["first_known_conditional_pre_receipt_funding_gap_checkpoint"] is None


def test_unknown_recovery_amount_and_timing_withholds_full_values(doc):
    r = run(doc)["scenarios"]["ISOLATED-A-UNRESOLVED"]
    g, n = [r["modes"][m] for m in MODES]
    assert r["netting_minus_gross_nominal_loss"] is None
    assert g["conditional_terminal_nominal_equity_before_independent_cash_demands"] is None
    assert [f(v) for v in g["nominal_economic_loss_bounds_min_max"]] == [375, 1375]
    assert [f(v) for v in n["nominal_economic_loss_bounds_min_max"]] == [275, 1275]
    assert all(x["conditional_full_net_cash"] is None for x in g["timeline"])
    assert f(g["timeline"][3]["known_net_cash_lower_bound"]) == -320
    assert f(g["timeline"][3]["conservative_funding_gap_upper_bound"]) == 320
    assert g["timeline"][3]["unresolved_recovery_cash_leg_count"] == 2
    # Amount-known, date-unknown closeout is not counted as available cash.
    assert f(g["pool_results"][1]["conditional_positive_closeout_nominal_recovery"]) == 25


@pytest.mark.parametrize("mode", ["unknown", "late"])
def test_unknown_netting_withholds_eligible_mode_not_gross(doc, mode):
    n = doc["pools"][0]["netting"]
    if mode == "unknown":
        n["status"] = "unknown"
    else:
        n["observed_utc"] = doc["opening_utc"]
    r = run(doc)["scenarios"]["ISOLATED-A"]["modes"]
    assert f(r[MODES[0]]["conditional_economic_loss_before_independent_cash_demands"]) == 975
    x = r[MODES[1]]
    assert x["unresolved_netting_pools"] == ["POOL-A1"]
    assert x["nominal_economic_loss_bounds_min_max"] is None
    assert all(p["known_net_cash_lower_bound"] is None for p in x["timeline"])


def test_default_other_entity_has_distinct_losses_and_cash(doc):
    s = run(doc)["scenarios"]["ISOLATED-B"]
    assert s["all_affected_pools"] == ["POOL-B1"]
    g, n = [s["modes"][m] for m in MODES]
    assert f(g["conditional_economic_loss_before_independent_cash_demands"]) == 255
    assert f(n["conditional_economic_loss_before_independent_cash_demands"]) == 240
    assert g["first_known_conditional_pre_receipt_funding_gap_checkpoint"].startswith("2025-01-05")
    assert n["first_known_conditional_pre_receipt_funding_gap_checkpoint"].startswith("2025-01-05")


def test_same_clock_outflows_before_recovery_not_implicitly_funded(doc):
    s = doc["scenarios"][0]
    s["pool_terms"][0]["custody_recovery"]["settlement_utc"] = s["default_utc"]
    s["independent_cash_demands"][0]["due_utc"] = s["default_utc"]
    g = run(doc)["scenarios"]["ISOLATED-A"]["modes"][MODES[0]]["timeline"][0]
    assert f(g["conditional_full_net_cash"]) == 330
    assert f(g["conditional_full_funding_gap"]) == 0
    assert f(g["conditional_pre_receipt_funding_gap"]) == 70


def test_zero_recovery_is_known_loss_not_unknown(doc):
    s = doc["scenarios"][0]
    s["pool_terms"][0]["custody_recovery"] = {"fraction": "0", "settlement_utc": None}
    r = run(doc)["scenarios"]["ISOLATED-A"]["modes"][MODES[0]]
    assert f(r["conditional_economic_loss_before_independent_cash_demands"]) == 1375
    assert all(p["unresolved_recovery_cash_leg_count"] == 0 for p in r["timeline"])


def test_negative_closeout_is_full_liability_not_recovery(doc):
    doc["pools"][0]["receivable"] = "100"
    r = run(doc)["scenarios"]["ISOLATED-A"]["modes"][MODES[1]]["pool_results"][0]
    assert f(r["positive_closeout_claim_principal"]) == 0
    assert f(r["full_negative_closeout_liability"]) == 100
    assert f(r["conditional_positive_closeout_nominal_recovery"]) == 0
    assert f(r["conditional_terminal_nominal_net_reference"]) == 300


@pytest.mark.parametrize(
    "mutation",
    [
        "wrong_class",
        "negative_cash",
        "duplicate_pool",
        "venue_entity_conflict",
        "wrong_entity",
        "missing_pool",
        "unexpected_pool",
        "early_payment",
        "early_due",
        "early_default",
        "missing_cash_event_checkpoint",
        "duplicate_demand",
        "unordered_checkpoint",
        "fraction_over_one",
        "opening_late",
        "opening_partial",
        "duplicate_scenario",
        "unknown_netting_label",
        "missing_event_day",
    ],
)
def test_malformed_or_incomplete_roster_fails_closed(doc, mutation):
    s = doc["scenarios"][0]
    if mutation == "wrong_class":
        doc["classification"] = "actual_market"
    elif mutation == "negative_cash":
        doc["free_cash"] = "-1"
    elif mutation == "duplicate_pool":
        doc["pools"].append(copy.deepcopy(doc["pools"][0]))
    elif mutation == "venue_entity_conflict":
        doc["pools"][-1]["venue_id"] = doc["pools"][0]["venue_id"]
    elif mutation == "wrong_entity":
        s["isolated_default_legal_entity_id"] = "MISSING"
    elif mutation == "missing_pool":
        s["pool_terms"].pop()
    elif mutation == "unexpected_pool":
        s["pool_terms"].append(doc["scenarios"][2]["pool_terms"][0])
    elif mutation == "early_payment":
        s["pool_terms"][0]["custody_recovery"]["settlement_utc"] = doc["opening_utc"]
    elif mutation == "early_due":
        s["pool_terms"][0]["liability_due_utc"] = doc["opening_utc"]
    elif mutation == "early_default":
        s["default_utc"] = doc["opening_utc"]
    elif mutation == "missing_cash_event_checkpoint":
        s["checkpoints"].pop(2)
    elif mutation == "duplicate_demand":
        s["independent_cash_demands"].append(copy.deepcopy(s["independent_cash_demands"][0]))
    elif mutation == "unordered_checkpoint":
        s["checkpoints"][2], s["checkpoints"][3] = s["checkpoints"][3], s["checkpoints"][2]
    elif mutation == "fraction_over_one":
        s["pool_terms"][0]["custody_recovery"]["fraction"] = "1.2"
    elif mutation == "opening_late":
        doc["opening_claim"]["observed_utc"] = doc["opening_utc"]
    elif mutation == "opening_partial":
        doc["opening_claim"]["coverage"] = "partial"
    elif mutation == "duplicate_scenario":
        doc["scenarios"].append(copy.deepcopy(s))
    elif mutation == "unknown_netting_label":
        doc["pools"][0]["netting"]["status"] = "automatically_net"
    else:
        s["independent_cash_demands"][0]["due_utc"] = "2025-01-03T12:00:00Z"
    with pytest.raises(ValueError):
        run(doc)


def test_numeric_receipt_and_cli_repeat():
    x = evaluate(FIXTURE.read_bytes())
    digest = x.pop("receipt_sha256")
    assert digest == hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    cmd = [
        sys.executable,
        "-I", "-B",
        str(ROOT / "scripts/audit_counterparty_recovery_review.py"),
        "--input",
        str(FIXTURE),
    ]
    a = subprocess.check_output(cmd)
    b = subprocess.check_output(cmd)
    assert a == b
    assert json.loads(a)["receipt_sha256"] == digest
