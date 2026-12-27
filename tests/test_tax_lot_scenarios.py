"""Independent fixed-candidate, fictional tax-basis and cash witnesses."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from quantai.portfolio.tax_lot_scenarios import audit

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "scripts/fixtures/lot_rebalance_synthetic.json"
SPEC = ROOT / "scripts/fixtures/financial_tax_lot_synthetic.json"


def inputs():
    return json.loads(CASE.read_bytes()), json.loads(SPEC.read_bytes())


def run(case=None, spec=None):
    if case is None:
        return audit(CASE.read_bytes(), SPEC.read_bytes() if spec is None else json.dumps(spec).encode())
    c = json.dumps(case).encode()
    spec["rebalance_case_file_sha256"] = hashlib.sha256(c).hexdigest()
    return audit(c, json.dumps(spec).encode())


def f(v):
    return None if v is None else Fraction(int(v["numerator"]), int(v["denominator"]))


def plan(report, ident):
    return next(x for x in report["candidates"] if x["id"] == ident)


def profile(report, candidate, profile_id):
    return next(x for x in plan(report, candidate)["tax_profiles"] if x["id"] == profile_id)


def alternative(p, ident):
    return next(x for x in p["alternatives"] if x["allocation_policy"] == ident)


def test_same_trade_exact_tax_gain_cash_and_basis():
    p = profile(run(), "SELL3_BUY2", "STIPULATED")
    fifo = alternative(p, "OLDEST_FIRST")
    hifo = alternative(p, "HIGHEST_STATED_BASIS_FIRST")
    # B19: 3 at 100 gross; fee+spread=2; net 298. 2 units B cost 505.
    # Old lots basis 10/unit, new lots 110/unit.
    assert fifo["disposed_units_by_lot"] == {"NEW_A": 0, "OLD_A": 3}
    assert hifo["disposed_units_by_lot"] == {"NEW_A": 3, "OLD_A": 0}
    assert f(fifo["disposed_stated_basis_minor"]) == 30
    assert f(fifo["net_disposal_proceeds_minor"]) == 298
    assert f(fifo["realized_model_gain_minor"]) == 268
    assert f(fifo["unrounded_scenario_tax_minor"]) == Fraction(134, 5)
    assert fifo["modeled_tax_debit_minor"] == 27
    assert f(hifo["realized_model_gain_minor"]) == -32
    assert hifo["modeled_tax_debit_minor"] == 0
    assert f(fifo["remaining_stated_opening_basis_minor"]) == 340
    assert f(hifo["remaining_stated_opening_basis_minor"]) == 40
    assert fifo["new_hypothetical_purchase_basis_minor"] == 505
    assert f(fifo["closing_stated_plus_hypothetical_basis_minor"]) == 845
    assert fifo["after_tax"]["post_tax_nav_minor"] == 1866
    assert hifo["after_tax"]["post_tax_nav_minor"] == 1893
    assert fifo["after_tax"]["free_cash_minor"] == 466
    assert hifo["after_tax"]["free_cash_minor"] == 493
    assert fifo["after_tax"]["unsettled_minor"] == hifo["after_tax"]["unsettled_minor"] == 500
    assert p["exact_search"]["allocation_count"] == 4
    assert p["exact_search"]["minimum_modeled_tax_minor"] == 0
    assert p["exact_search"]["min_tax_allocation"]["disposed_units_by_lot"] == hifo["disposed_units_by_lot"]


def test_mixed_gain_loss_single_bucket_netting_and_distinct_policy():
    r = run()
    p = profile(r, "SELL6_BUY2", "SAME_BUCKET_NET")
    a = alternative(p, "HIGHEST_STATED_BASIS_FIRST")
    assert a["disposed_units_by_lot"] == {"NEW_A": 3, "OLD_A": 3}
    assert f(a["realized_model_gain_minor"]) == 236
    assert f(a["holding_buckets"]["long"]["taxable_gain_minor"]) == 236
    assert a["modeled_tax_debit_minor"] == 48
    assert p["exact_search"]["allocation_count"] == 2
    case, spec = inputs()
    spec["tax_profiles"][2]["loss_offset"] = "none"
    p = profile(run(case, spec), "SELL6_BUY2", "SAME_BUCKET_NET")
    assert alternative(p, "HIGHEST_STATED_BASIS_FIRST")["modeled_tax_debit_minor"] == 54


def test_hold_and_zero_tax_preserve_native_b19_cash_nav_terminal_and_target():
    r = run()
    for c in r["candidates"]:
        p = profile(r, c["id"], "ZERO")
        alt = alternative(p, "OLDEST_FIRST")
        pre = c["pre_tax_ledger"]
        post = alt["after_tax"]
        assert pre["postcost_nav_minor"] == post["post_tax_nav_minor"]
        assert pre["closing_free_cash_minor"] == post["free_cash_minor"]
        assert pre["closing_unsettled_minor"] == post["unsettled_minor"]
        assert pre["worst_terminal_nav_minor_x10000"] == post["worst_terminal_nav_minor_x10000"]
        assert (
            pre["target_deviation"]["half_l1_postcost_weight_deviation"]
            == post["half_l1_post_tax_weight_deviation"]
        )
    assert plan(r, "HOLD")["pre_tax_ledger"]["gross_trade_notional_minor"] == 0


def test_tax_debit_breaks_cash_floor_no_unsettled_cash_reuse():
    c, s = inputs()
    c["min_free_cash_weight_bps"] = 2500
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")
    assert a["after_tax"]["feasible"] is False
    assert "post-tax free cash floor breached" in a["after_tax"]["violations"]
    assert a["after_tax"]["unsettled_minor"] == 500
    assert a["after_tax"]["worst_terminal_nav_minor_x10000"] is None
    assert p["exact_search"]["min_tax_feasible_allocation"]["modeled_tax_debit_minor"] == 0


def test_no_full_enumeration_claim_when_bounded_search_exceeded():
    c, s = inputs()
    s["max_exact_allocations"] = 2
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    assert p["exact_search"]["status"] == "withheld_allocation_count_above_bound"
    assert p["exact_search"]["allocation_count"] is None
    assert p["exact_search"]["min_tax_allocation"] is None
    assert len(p["alternatives"]) == 2


def test_pre_tax_infeasible_candidate_does_not_infer_tax_plan():
    c, s = inputs()
    c["opening_free_cash_minor"] = 200
    p = plan(run(c, s), "SELL3_BUY2")
    assert p["pre_tax_ledger"]["feasible"] is False
    assert p["tax_profiles"] == []
    assert p["status"] == "withheld_pre_tax_infeasible"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda c, s: s.update(classification="actual_tax_advice"),
        lambda c, s: s.update(inventory_scope="partial"),
        lambda c, s: s.update(currency="EUR"),
        lambda c, s: s.update(decision_at="2020-01-01T12:00:01Z"),
        lambda c, s: s.update(opening_state_receipt_sha256="f" * 64),
        lambda c, s: s["lots"][0].update(units=3),
        lambda c, s: s["lots"][0].update(stated_adjusted_basis_minor=-1),
        lambda c, s: s["lots"][0].update(stated_adjusted_basis_minor=True),
        lambda c, s: s["lots"][0].update(acquired_at=c["decision_at"]),
        lambda c, s: s["lots"][0].update(basis_observed_at="2017-01-01T12:00:00Z"),
        lambda c, s: s["lots"][0].update(basis_observed_at="2020-01-01T12:00:01Z"),
        lambda c, s: s["lots"][0].update(basis_receipt_sha256="bad"),
        lambda c, s: s["lots"][0].update(id=s["lots"][1]["id"]),
        lambda c, s: s["lots"][0].update(symbol="OTHER"),
        lambda c, s: s["tax_profiles"][0].update(policy_observed_at="2020-01-01T12:00:00Z"),
        lambda c, s: s["tax_profiles"][0].update(holding_calendar_days_at_least=-1),
        lambda c, s: s["tax_profiles"][0].update(short_gain_rate_bps=10001),
        lambda c, s: s["tax_profiles"][0].update(loss_offset="credit"),
        lambda c, s: s["candidates"][0]["buy_lots"].update(FICT_B=1),
        lambda c, s: s["candidates"][1]["buy_lots"].pop("FICT_A"),
        lambda c, s: s["candidates"][2]["sell_lots"].update(FICT_A=3),
        lambda c, s: s["candidates"][2]["buy_lots"].update(FICT_A=1),
        lambda c, s: s.update(max_exact_allocations=2049),
    ],
)
def test_invalid_contracts_fail_closed(mutate):
    c, s = inputs()
    mutate(c, s)
    with pytest.raises(ValueError):
        run(c, s)


def test_rebalance_case_byte_pin_and_cli():
    with pytest.raises(ValueError, match="exact rebalance input"):
        audit(CASE.read_bytes() + b"\n", SPEC.read_bytes())
    cli = ROOT / "scripts/audit_tax_lot_scenarios.py"
    args = [sys.executable, str(cli), "--rebalance-case", str(CASE), "--tax-scenarios", str(SPEC)]
    o = subprocess.run(args, capture_output=True, check=True).stdout
    assert json.loads(o) == run()
    assert json.loads(o)["receipt_sha256"] == "bb7fe19e104b6c0bcc0082e78a8ba57067468b729271feaad01c512b6a3f9c26"
    assert subprocess.run(args, capture_output=True, check=True).stdout == o
    md = subprocess.run(args + ["--format", "markdown"], capture_output=True, check=True, text=True).stdout
    assert "not tax advice" in md and "SELL3_BUY2" in md and "STIPULATED" in md


def test_basis_pro_rata_fraction_and_declared_new_buy_basis():
    c, s = inputs()
    s["lots"][0]["stated_adjusted_basis_minor"] = 43
    a = alternative(profile(run(c, s), "SELL3_BUY2", "STIPULATED"), "OLDEST_FIRST")
    assert f(a["disposed_stated_basis_minor"]) == Fraction(129, 4)
    assert f(a["realized_model_gain_minor"]) == Fraction(1063, 4)
    assert f(a["unrounded_scenario_tax_minor"]) == Fraction(1063, 40)
    assert a["modeled_tax_debit_minor"] == 27
    assert a["new_hypothetical_purchase_lots"] == [
        {
            "symbol": "FICT_B",
            "modeled_purchase_units": 2,
            "modeled_purchase_at": c["decision_at"],
            "hypothetical_stated_basis_minor": 505,
            "actual_acquisition_or_tax_basis_claimed": False,
        }
    ]


def test_high_basis_heuristic_can_have_higher_tax_than_low_basis_old_lot():
    c, s = inputs()
    s["lots"][1]["stated_adjusted_basis_minor"] = 270
    s["tax_profiles"][1].update(long_gain_rate_bps=100, short_gain_rate_bps=3000)
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    assert alternative(p, "OLDEST_FIRST")["modeled_tax_debit_minor"] == 3
    assert alternative(p, "HIGHEST_STATED_BASIS_FIRST")["modeled_tax_debit_minor"] == 9
    assert p["exact_search"]["minimum_modeled_tax_minor"] == 3


def test_two_asset_cartesian_search_complete_and_global_bound():
    c, s = inputs()
    c["assets"][1]["opening_units"] = 4
    for key, basis, acquired in [
        ("OLD_B", 50, "2018-01-01T12:00:00Z"),
        ("NEW_B", 600, "2019-12-01T12:00:00Z"),
    ]:
        s["lots"].append(
            {
                "id": key,
                "symbol": "FICT_B",
                "units": 2,
                "stated_adjusted_basis_minor": basis,
                "acquired_at": acquired,
                "basis_observed_at": "2019-12-31T12:00:00Z",
                "basis_receipt_sha256": "e" * 64,
            }
        )
    s["candidates"].append(
        {"id": "SELL_BOTH", "buy_lots": {"FICT_A": 0, "FICT_B": 0}, "sell_lots": {"FICT_A": 1, "FICT_B": 1}}
    )
    p = profile(run(c, s), "SELL_BOTH", "STIPULATED")
    assert p["exact_search"]["allocation_count"] == 4 * 3
    assert p["exact_search"]["minimum_modeled_tax_minor"] == 0
    assert p["exact_search"]["min_tax_allocation"]["disposed_units_by_lot"] == {
        "NEW_A": 3,
        "OLD_A": 0,
        "NEW_B": 2,
        "OLD_B": 0,
    }
    s["max_exact_allocations"] = 11
    p = profile(run(c, s), "SELL_BOTH", "STIPULATED")
    assert p["exact_search"]["status"] == "withheld_allocation_count_above_bound"


def test_tax_debit_cash_deficit_withholds_projection_not_unsettled():
    c, s = inputs()
    c["opening_free_cash_minor"] = 510
    c["min_free_cash_weight_bps"] = 0
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")["after_tax"]
    assert a["free_cash_minor"] == -24
    assert a["unsettled_minor"] == 500
    assert a["cash_deficit_minor"] == 24
    assert not a["feasible"]
    assert a["terminal_nav_minor_x10000"] is None


def test_after_tax_weight_cap_rechecked():
    c, s = inputs()
    c["assets"][1]["max_weight_bps"] = 2650
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")["after_tax"]
    b = alternative(p, "HIGHEST_STATED_BASIS_FIRST")["after_tax"]
    assert not a["feasible"] and b["feasible"]
    assert "FICT_B: post-tax asset weight outside box" in a["violations"]
    assert f(a["post_tax_asset_weights"]["FICT_B"]) == Fraction(500, 1866)


def test_tax_changes_fixed_candidate_wealth_comparison_not_trade_recommendation():
    c, s = inputs()
    # An explicitly synthetic same-case sale saves three minor units of
    # stipulated marked loss, but incurs two of B19 costs. Tax can reverse
    # the one-unit modeled pretax improvement.
    for x in c["scenarios"]:
        x["asset_return_bps"] = {"FICT_A": -100, "FICT_B": 0}
        x["free_cash_return_bps"] = 0
    s["candidates"][2]["buy_lots"]["FICT_B"] = 0
    r = run(c, s)
    hold = plan(r, "HOLD")["pre_tax_ledger"]["worst_terminal_nav_minor_x10000"]
    p = profile(r, "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")
    b = alternative(p, "HIGHEST_STATED_BASIS_FIRST")
    assert plan(r, "SELL3_BUY2")["pre_tax_ledger"]["worst_terminal_nav_minor_x10000"] == hold + 10000
    assert a["after_tax"]["worst_terminal_nav_minor_x10000"] == hold - 26 * 10000
    assert b["after_tax"]["worst_terminal_nav_minor_x10000"] == hold + 10000
    cf = next(x for x in r["finite_reported_candidate_comparisons"] if x["profile_id"] == "STIPULATED")
    old = next(
        x
        for x in cf["alternatives"]
        if x["candidate_id"] == "SELL3_BUY2" and x["allocation_policy"] == "OLDEST_FIRST"
    )
    new = next(
        x
        for x in cf["alternatives"]
        if x["candidate_id"] == "SELL3_BUY2" and x["allocation_policy"] == "HIGHEST_STATED_BASIS_FIRST"
    )
    assert new["modeled_tax_debit_minor"] == 0 and old["modeled_tax_debit_minor"] == 27
    assert old["non_dominated_among_reported_feasible"] is False
    assert r["actual_trade_tax_payment_or_recommendation"] is False


def test_loss_offset_does_not_cross_holding_buckets():
    c, s = inputs()
    s["tax_profiles"][1]["loss_offset"] = "within_holding_bucket"
    a = alternative(profile(run(c, s), "SELL6_BUY2", "STIPULATED"), "HIGHEST_STATED_BASIS_FIRST")
    assert f(a["holding_buckets"]["long"]["taxable_gain_minor"]) == 268
    assert f(a["holding_buckets"]["short"]["gross_loss_absolute_minor"]) == 32
    assert a["modeled_tax_debit_minor"] == 27


def test_exhaustive_fixed_vector_can_improve_both_heuristics():
    c, s = inputs()
    c["assets"][0].update(lot_units=1, min_trade_notional_minor=100)
    old, new = s["lots"]
    old.update(units=2, stated_adjusted_basis_minor=20)
    new.update(stated_adjusted_basis_minor=240)
    s["lots"].append(
        {
            **old,
            "id": "MID_A",
            "units": 2,
            "stated_adjusted_basis_minor": 140,
            "acquired_at": "2018-06-01T12:00:00Z",
        }
    )
    s["tax_profiles"][1].update(long_gain_rate_bps=1000, short_gain_rate_bps=10000)
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    # Now one model unit is sold: gross 100, net 98. Tax each possible
    # choice independently: old 88 * .1, middle 28 * .1, new 18 * 1.
    expected = [Fraction(88, 10), Fraction(28, 10), Fraction(18)]
    assert alternative(p, "OLDEST_FIRST")["modeled_tax_debit_minor"] == 9
    assert alternative(p, "HIGHEST_STATED_BASIS_FIRST")["modeled_tax_debit_minor"] == 18
    x = p["exact_search"]
    assert x["allocation_count"] == 3
    assert f(x["min_tax_allocation"]["unrounded_scenario_tax_minor"]) == min(expected)
    assert x["minimum_modeled_tax_minor"] == 3
    assert x["min_tax_allocation"]["disposed_units_by_lot"] == {"MID_A": 1, "NEW_A": 0, "OLD_A": 0}
    assert not x["min_tax_allocation"]["after_tax"]["future_scenario_returns_taxed"]


def test_held_days_boundary_is_explicit_utc_calendar_not_inferred_rule():
    c, s = inputs()
    # Exactly 365 UTC calendar days for this fictional policy.
    s["lots"][0]["acquired_at"] = "2019-01-01T23:59:00Z"
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")
    old = next(x for x in a["lot_details"] if x["lot_id"] == "OLD_A")
    assert old["utc_calendar_holding_days"] == 365
    assert old["stipulated_holding_bucket"] == "long"
    s["tax_profiles"][1]["holding_calendar_days_at_least"] = 366
    p = profile(run(c, s), "SELL3_BUY2", "STIPULATED")
    a = alternative(p, "OLDEST_FIRST")
    assert a["modeled_tax_debit_minor"] == 81


def test_target_tracking_overlay_recomputes_same_exact_amount_and_tax_penalty():
    c, s = inputs()
    c["objective"] = "target_tracking"
    c["tracking_cost_penalty_bps"] = 10000
    r = run(c, s)
    pre = plan(r, "SELL3_BUY2")["pre_tax_ledger"]
    zero = alternative(profile(r, "SELL3_BUY2", "ZERO"), "OLDEST_FIRST")["after_tax"]
    assert (
        zero["stipulated_tracking_cost_and_tax_objective_minor_x10000"]
        == pre["tracking_cost_objective_minor_x10000"]
    )
    a = alternative(profile(r, "SELL3_BUY2", "STIPULATED"), "OLDEST_FIRST")
    post = a["after_tax"]
    nav = post["post_tax_nav_minor"]
    deviation = (
        abs(400 * 10000 - 3000 * nav) + abs(500 * 10000 - 5000 * nav) + abs((466 + 500) * 10000 - 2000 * nav)
    )
    assert f(post["half_l1_post_tax_weight_deviation"]) == Fraction(deviation, 2 * nav * 10000)
    assert post["stipulated_tracking_cost_and_tax_objective_minor_x10000"] == deviation + (7 + 27) * 10000


def test_zero_stated_basis_and_zero_rate_tie_are_exact():
    c, s = inputs()
    s["lots"][0]["stated_adjusted_basis_minor"] = 0
    r = run(c, s)
    a = alternative(profile(r, "SELL3_BUY2", "STIPULATED"), "OLDEST_FIRST")
    assert f(a["disposed_stated_basis_minor"]) == 0
    assert f(a["realized_model_gain_minor"]) == 298
    assert a["modeled_tax_debit_minor"] == 30
    z = profile(r, "SELL3_BUY2", "ZERO")["exact_search"]
    assert z["allocation_count"] == 4
    assert z["minimum_modeled_tax_minor"] == 0
    assert z["min_tax_allocation"]["disposed_units_by_lot"] == {"NEW_A": 0, "OLD_A": 3}
