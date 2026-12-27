"""Independent fictional signed-book accounting and financing witnesses."""

import json
import subprocess
import sys
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.portfolio.financing_exposure import audit

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "scripts/fixtures/financial_financing_exposure_synthetic.json"


def fixture():
    return json.loads(FIXTURE.read_bytes())


def run(data=None):
    return audit(FIXTURE.read_bytes() if data is None else json.dumps(data).encode())


def f(x):
    return None if x is None else Fraction(int(x["numerator"]), int(x["denominator"]))


def scenarios(data=None):
    return {r["id"]: r for r in run(data)["scenarios"]}


def test_hand_witness_base_and_stress():
    r = scenarios()
    base, stress = r["BASE"], r["ADVERSE"]
    # Long 100000, short liability 60000; 55000 owned cash + 5000
    # receivable, 4000 payable, 20000 debt and 1000 already accrued.
    assert f(base["equity_nav_minor"]) == 75000
    assert f(base["gross_risky_exposure_minor"]) == 160000
    assert f(base["net_risky_exposure_minor"]) == 40000
    assert f(base["gross_risky_exposure_to_equity"]) == Fraction(32, 15)
    assert f(base["net_risky_exposure_to_equity"]) == Fraction(8, 15)
    assert base["constraint_status"]["gross_risky_cap"] == "within_stipulated_limit"
    assert base["constraint_status"]["collateral"] == "within_stipulated_limit"
    assert base["constraint_status"]["free_cash_floor"] == "within_stipulated_limit"
    assert f(base["free_cash_available_minor"]) == 12000
    assert f(base["eligible_collateral_minor"]) == 40000
    assert f(base["required_collateral_minor"]) == 39000
    # 36-day ACT/360, -20% long/+30% short. Deposit/receivable
    # rates and loan/borrow costs are fixed opening-balance accrual.
    assert f(stress["long_market_value_minor"]) == 80000
    assert f(stress["short_marked_liability_minor"]) == 78000
    assert f(stress["accrual"]["income_minor"]) == 104
    assert f(stress["accrual"]["expense_minor"]) == 668
    assert f(stress["equity_nav_minor"]) == 36436
    assert f(stress["gross_risky_exposure_to_equity"]) == Fraction(158000, 36436)
    assert f(stress["net_risky_exposure_to_equity"]) == Fraction(2000, 36436)
    assert f(stress["eligible_collateral_minor"]) == 30000
    assert f(stress["required_collateral_minor"]) == 50700
    assert f(stress["collateral_shortfall_minor"]) == 20700
    assert f(stress["free_cash_available_minor"]) == 12000
    call = stress["hypothetical_cash_only_call"]
    assert call["required_new_cash_minor"] == 27600
    assert call["free_cash_gap_minor"] == 15600
    assert call["free_cash_gap_preserving_stipulated_floor_minor"] == 25600
    assert call["cash_or_collateral_moved"] is False
    assert stress["constraint_status"]["gross_risky_cap"] == "stipulated_limit_breached"
    assert stress["constraint_status"]["collateral"] == "stipulated_limit_breached"
    assert stress["overall_status"] == "stipulated_limit_breached"


def test_nav_includes_short_liability_but_not_duplicate_restricted_proceeds():
    d = fixture()
    d["balances"]["restricted_short_proceeds_minor"] += 1000
    b = scenarios(d)["BASE"]
    assert f(b["equity_nav_minor"]) == 76000
    assert f(b["free_cash_available_minor"]) == 12000
    assert f(b["gross_risky_exposure_minor"]) == 160000


def test_net_short_and_nonpositive_equity_are_distinct():
    d = fixture()
    d["positions"][1]["units"] = -900
    d["positions"][1]["borrow"]["outstanding_units"] = 900
    b = scenarios(d)["BASE"]
    assert f(b["net_risky_exposure_minor"]) == -80000
    assert f(b["equity_nav_minor"]) == -45000
    assert b["gross_risky_exposure_to_equity"] is None
    assert b["net_risky_exposure_to_equity"] is None
    assert b["constraint_status"]["positive_equity"] == "stipulated_limit_breached"
    assert b["overall_status"] == "stipulated_limit_breached"


@pytest.mark.parametrize(
    "case",
    [
        "missing_mark",
        "future_mark",
        "stale_mark",
        "missing_borrow",
        "future_borrow",
        "stale_borrow",
        "partial_ledger",
        "stale_ledger",
    ],
)
def test_incomplete_claims_never_pass(case):
    d = fixture()
    p = d["positions"][1]
    if case == "missing_mark":
        p["mark"] = None
    elif case == "future_mark":
        p["mark"]["observed_at"] = "2027-01-01T12:00:01Z"
    elif case == "stale_mark":
        p["mark"]["source_at"] = "2026-12-31T12:00:00Z"
    elif case == "missing_borrow":
        p["borrow"] = None
    elif case == "future_borrow":
        p["borrow"]["observed_at"] = "2027-01-01T12:00:01Z"
    elif case == "stale_borrow":
        p["borrow"]["source_at"] = "2026-12-31T12:00:00Z"
    elif case == "partial_ledger":
        d["opening_claim"]["coverage"] = "partial"
    else:
        d["opening_claim"]["source_at"] = "2026-12-31T12:00:00Z"
    r = run(d)
    assert not r["complete_opening_evidence"]
    for row in r["scenarios"]:
        assert row["equity_nav_minor"] is None
        assert row["gross_risky_exposure_to_equity"] is None
        assert row["overall_status"] == "unknown_incomplete_opening"
        assert set(row["constraint_status"].values()) == {"unknown"}
    assert f(r["opening_coverage"]["known_long_marked_minor_not_nav"]) == (
        None if case == "stale_ledger" else 100000
    )
    if case == "stale_mark":
        assert f(r["opening_coverage"]["obsolete_short_reference_minor_not_nav"]) == 60000
    elif case == "future_mark":
        assert r["opening_coverage"]["positions"][1]["opening_marked_minor"] is None
        assert r["opening_coverage"]["positions"][1]["mark_status"] == "not_yet_observed"


def test_known_borrow_deficit_and_recall_are_breaches_not_missing():
    d = fixture()
    d["positions"][1]["borrow"]["outstanding_units"] = 299
    d["positions"][1]["borrow"]["recalled_units"] = 10
    b = scenarios(d)["BASE"]
    assert b["constraint_status"]["borrow_coverage"] == "stipulated_limit_breached"
    assert b["constraint_status"]["no_recalled_borrow"] == "stipulated_limit_breached"
    assert b["borrow_shortage_units_by_instrument"] == {"SHORT": 1}
    assert f(b["equity_nav_minor"]) == 75000


def test_haircut_is_financing_eligibility_not_nav_loss():
    d = fixture()
    s = d["scenarios"][0]
    s["posted_collateral_eligible_bps"] = 0
    s["restricted_proceeds_eligible_bps"] = 0
    b = scenarios(d)["BASE"]
    assert f(b["equity_nav_minor"]) == 75000
    assert f(b["eligible_collateral_minor"]) == 0
    assert f(b["collateral_shortfall_minor"]) == 39000
    assert b["hypothetical_cash_only_call"]["status"] == "no_finite_cash_at_zero_eligibility"
    assert b["hypothetical_cash_only_call"]["required_new_cash_minor"] is None


def test_receivable_and_accrual_not_spendable():
    d = fixture()
    d["balances"]["free_minor"] = 0
    d["balances"]["receivable_minor"] += 100000
    b = scenarios(d)["ADVERSE"]
    assert f(b["equity_nav_minor"]) > 0
    assert f(b["free_cash_available_minor"]) == 0
    assert b["constraint_status"]["free_cash_floor"] == "stipulated_limit_breached"


def test_negative_deposit_rate_creates_expense_not_negative_income():
    d = fixture()
    d["scenarios"][1]["annual_rates_bps"]["free_minor"] = -100
    b = scenarios(d)["ADVERSE"]["accrual"]
    assert f(b["by_balance_minor"]["free_minor"]) == -12
    assert f(b["income_minor"]) >= 0
    assert f(b["expense_minor"]) >= 12


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["balances"].pop("receivable_minor"),
        lambda d: d["balances"].update(free_minor=True),
        lambda d: d["balances"].update(free_minor=-1),
        lambda d: d["balances"].update(total_minor=55000),
        lambda d: d["positions"].append(deepcopy(d["positions"][0])),
        lambda d: d["positions"][0].update(units=0),
        lambda d: d["positions"][0].update(borrow=deepcopy(d["positions"][1]["borrow"])),
        lambda d: d["positions"][0]["mark"].update(source_at="2027-01-01T12:00:00Z"),
        lambda d: d["positions"][0]["mark"].update(minor_per_unit=0),
        lambda d: d["positions"][1]["borrow"].update(recalled_units=301),
        lambda d: d["scenarios"][0]["mark_shocks_bps"].update(LONG=1),
        lambda d: d["scenarios"][1]["mark_shocks_bps"].pop("SHORT"),
        lambda d: d["scenarios"][1]["mark_shocks_bps"].update(OTHER=1),
        lambda d: d["scenarios"][1]["mark_shocks_bps"].update(SHORT=-10000),
        lambda d: d["scenarios"][1]["annual_rates_bps"].pop("posted_collateral_minor"),
        lambda d: d["scenarios"][1].update(posted_collateral_eligible_bps=10001),
        lambda d: d["scenarios"][1].update(day_count="unknown"),
        lambda d: d["scenarios"][1].update(net_min_bps=50000, net_max_bps=10000),
        lambda d: d["scenarios"][1].update(horizon_days=-1),
        lambda d: d["scenarios"].append(deepcopy(d["scenarios"][1])),
        lambda d: d.update(classification="live_account"),
    ],
)
def test_invalid_contract_rejected(mutate):
    d = fixture()
    mutate(d)
    with pytest.raises(ValueError):
        run(d)


def test_cli_pinned_fixture_and_output(tmp_path):
    cli = ROOT / "scripts/audit_financing_exposure.py"
    a = subprocess.run([sys.executable, str(cli), "--fixture", str(FIXTURE)], check=True, capture_output=True)
    b = subprocess.run([sys.executable, str(cli), "--fixture", str(FIXTURE)], check=True, capture_output=True)
    assert a.stdout == b.stdout
    assert json.loads(a.stdout) == run()
    assert run()["receipt_sha256"] == "8f9cd4c453613aca1ac62259a4411257f65dd207666ea4cd0605289d2910dc3b"
    md = subprocess.run(
        [sys.executable, str(cli), "--fixture", str(FIXTURE), "--format", "markdown"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "not buying power" in md
    assert "ADVERSE" in md and "stipulated_limit_breached" in md
    bad = tmp_path / "bad.json"
    bad.write_text('{"schema":"x","schema":"y"}')
    proc = subprocess.run([sys.executable, str(cli), "--fixture", str(bad)], capture_output=True, text=True)
    assert proc.returncode != 0 and "duplicate JSON" in proc.stderr


def test_excess_borrow_units_have_explicit_financing_cost():
    d = fixture()
    d["positions"][1]["borrow"]["outstanding_units"] = 400
    r = scenarios(d)["ADVERSE"]
    assert f(r["accrual"]["borrow_fee_signed_minor_by_instrument"]["SHORT"]) == -800
    assert f(r["equity_nav_minor"]) == 36236
    assert r["borrow_shortage_units_by_instrument"] == {"SHORT": 0}


def test_day_count_and_fractional_minor_exact():
    d = fixture()
    d["scenarios"][1]["day_count"] = "ACT/365F"
    r = scenarios(d)["ADVERSE"]
    assert f(r["accrual"]["income_minor"]) == Fraction(104 * 360, 365)
    assert f(r["equity_nav_minor"]) == 37000 - Fraction(564 * 360, 365)


def test_positive_equity_but_net_short_and_gross_diverge():
    d = fixture()
    d["positions"][1]["units"] = -550
    d["positions"][1]["borrow"]["outstanding_units"] = 550
    b = scenarios(d)["BASE"]
    assert f(b["equity_nav_minor"]) == 25000
    assert f(b["gross_risky_exposure_to_equity"]) == Fraction(42, 5)
    assert f(b["net_risky_exposure_to_equity"]) == Fraction(-2, 5)
    assert b["constraint_status"]["net_risky_range"] == "within_stipulated_limit"
    assert b["constraint_status"]["gross_risky_cap"] == "stipulated_limit_breached"
    assert b["constraint_status"]["debt_to_equity_cap"] == "stipulated_limit_breached"


def test_empty_positions_all_cash_no_invented_short():
    d = fixture()
    d["positions"] = []
    for s in d["scenarios"]:
        s["mark_shocks_bps"] = {}
        s["borrow_annual_bps"] = {}
    b = scenarios(d)["BASE"]
    assert f(b["equity_nav_minor"]) == 35000
    assert f(b["gross_risky_exposure_to_equity"]) == 0
    assert f(b["net_risky_exposure_to_equity"]) == 0
    assert b["borrow_shortage_units_by_instrument"] == {}
    assert f(b["required_collateral_minor"]) == 0


def test_input_receipt_and_unknown_liability_reference():
    d = fixture()
    d["positions"][1]["mark"]["basis"] = "long_asset_reference"
    with pytest.raises(ValueError):
        run(d)
    assert run()["fixture_file_sha256"] != run(fixture())["fixture_file_sha256"]
    assert scenarios()["BASE"] == scenarios(fixture())["BASE"]


def test_incomplete_fictional_fixture_preserves_stale_reference():
    path = ROOT / "scripts/fixtures/financial_financing_exposure_incomplete_synthetic.json"
    result = audit(path.read_bytes())
    assert result["complete_opening_evidence"] is False
    assert result["receipt_sha256"] == "0d7a11a5f951e6e0d776904b3d23b7ceadc508135eeb5b0ce2e700b3e694c395"
    c = result["opening_coverage"]
    assert f(c["obsolete_long_reference_minor_not_nav"]) == 100000
    assert c["obsolete_short_reference_minor_not_nav"] is None
    assert c["unknown_mark_count"] == 2 and c["unknown_borrow_count"] == 1
    assert all(s["equity_nav_minor"] is None for s in result["scenarios"])
    assert all(s["overall_status"] == "unknown_incomplete_opening" for s in result["scenarios"])


def test_exact_constraint_boundary_is_within():
    d = fixture()
    # Choose cash to give a round 80000 opening NAV, gross exactly 2x.
    d["balances"]["free_minor"] += 5000
    d["scenarios"][0].update(
        gross_cap_bps=20000,
        net_min_bps=5000,
        net_max_bps=5000,
        debt_to_equity_cap_bps=2500,
        minimum_free_cash_minor=17000,
        short_collateral_ratio_bps=6666,
    )
    b = scenarios(d)["BASE"]
    assert b["overall_status"] == "within_stipulated_limit"
    d["scenarios"][0]["gross_cap_bps"] -= 1
    assert scenarios(d)["BASE"]["constraint_status"]["gross_risky_cap"] == "stipulated_limit_breached"


def test_exact_fractional_mark_nav_and_gross_bridge():
    d = fixture()
    s = d["scenarios"][1]
    d["positions"][0]["mark"]["minor_per_unit"] = 101
    d["positions"][0]["units"] = 1001
    s["mark_shocks_bps"]["LONG"] = 1
    s["mark_shocks_bps"]["SHORT"] = -1
    row = scenarios(d)["ADVERSE"]
    lv = Fraction(101 * 1001 * 10001, 10000)
    sv = Fraction(200 * 300 * 9999, 10000)
    assert f(row["long_market_value_minor"]) == lv
    assert f(row["short_marked_liability_minor"]) == sv
    assert f(row["equity_nav_minor"]) == lv - sv + 35000 - 564
    assert f(row["gross_risky_exposure_minor"]) == lv + sv
    assert f(row["gross_assets_minor"]) - f(row["gross_liabilities_minor"]) == f(row["equity_nav_minor"])


def test_future_opening_claim_suppresses_unavailable_balances_and_quantities():
    d = fixture()
    d["opening_claim"]["observed_at"] = "2027-01-01T12:00:01Z"
    r = run(d)
    c = r["opening_coverage"]
    assert not r["complete_opening_evidence"]
    assert c["opening_balances_as_declared_not_independently_verified"] is None
    assert c["known_long_marked_minor_not_nav"] is None
    assert c["known_short_liability_minor_not_nav"] is None
    assert c["current_quantity_and_mark_unsupported_count"] == 2
    assert all(
        p["signed_opening_units"] is None and p["opening_marked_minor"] is None for p in c["positions"]
    )
    assert all(s["overall_status"] == "unknown_incomplete_opening" for s in r["scenarios"])


def test_hypothetical_call_rounds_to_minimum_integer_minor_and_keeps_cash_fixed():
    d = fixture()
    d["scenarios"][1]["posted_collateral_eligible_bps"] = 3333
    r = scenarios(d)["ADVERSE"]
    gap = f(r["collateral_shortfall_minor"])
    c = r["hypothetical_cash_only_call"]
    requirement = c["required_new_cash_minor"]
    eligibility = Fraction(3333, 10000)
    assert (requirement - 1) * eligibility < gap <= requirement * eligibility
    assert f(r["free_cash_available_minor"]) == 12000
    assert f(r["equity_nav_minor"]) == 36436
