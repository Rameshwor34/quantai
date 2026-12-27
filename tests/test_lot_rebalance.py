"""Fictional integer-lot rebalances and independent exact cash witnesses."""

from __future__ import annotations

import copy
import itertools
from fractions import Fraction

import numpy as np
import pytest

from quantai.portfolio.lot_rebalance import optimize_lot_rebalance, replay_lot_rebalances


def asset(symbol="A", **overrides):
    return {
        "symbol": symbol,
        "opening_units": 0,
        "lot_units": 1,
        "mark_minor_per_unit": 1000,
        "min_trade_notional_minor": 0,
        "max_trade_notional_minor": 1_000_000,
        "fee_minor_per_lot": 0,
        "spread_minor_per_lot": 0,
        "eligible": True,
        "min_weight_bps": 0,
        "max_weight_bps": 10000,
        "mark_event_at": "2020-01-01T11:59:00Z",
        "mark_observed_at": "2020-01-01T11:59:30Z",
        "mark_receipt_sha256": "a" * 64,
    } | overrides


def case(assets=None, *, cash=10_000, pending=0, returns=None, **kwargs):
    if assets is None:
        assets = [asset()]
    names = [a["symbol"] for a in assets]
    if returns is None:
        returns = {name: 1000 for name in names}
    return {
        "schema": "quantai-lot-rebalance-scenario-v1",
        "data_scope": "stipulated_model_scenario",
        "currency": "USD",
        "minor_digits": 2,
        "decision_at": "2020-01-01T12:00:00Z",
        "holdings_at": "2020-01-01T12:00:00Z",
        "opening_state_receipt_sha256": "b" * 64,
        "forecast_observed_at": "2020-01-01T11:00:00Z",
        "forecast_receipt_sha256": "c" * 64,
        "opening_free_cash_minor": cash,
        "opening_unsettled_minor": pending,
        "reuse_sale_proceeds": True,
        "min_free_cash_weight_bps": 0,
        "turnover_cap_bps": 20000,
        "max_mark_age_seconds": 90,
        "objective": "robust_wealth",
        "target_cash_weight_bps": None,
        "target_asset_weight_bps": None,
        "tracking_cost_penalty_bps": 0,
        "assets": assets,
        "scenarios": [{"id": "BASE", "asset_return_bps": returns, "free_cash_return_bps": 0}],
    } | kwargs


def frac(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def test_integer_cost_aware_buy_and_independent_exact_nav():
    a = asset(
        min_trade_notional_minor=2500,
        max_trade_notional_minor=5000,
        fee_minor_per_lot=10,
        spread_minor_per_lot=20,
    )
    r = optimize_lot_rebalance(case([a]))
    ledger = r["ledger"]
    assert ledger["assets"][0]["buy_lots"] == 5
    assert ledger["assets"][0]["effective_min_lots"] == 3
    assert ledger["buy_principal_minor"] == 5000
    assert ledger["fee_minor"] == 50 and ledger["spread_minor"] == 100
    assert ledger["closing_free_cash_minor"] == 4850
    assert ledger["postcost_nav_minor"] == 9850
    assert ledger["worst_terminal_nav_minor_x10000"] == 10350 * 10000
    assert r["no_trade_comparator_improvement_minor_x10000"] == 350 * 10000
    assert frac(ledger["gross_turnover_over_opening_nav"]) == Fraction(1, 2)
    assert r["solver"]["normalized_objective"] == pytest.approx(-1.035)


def test_costs_overwhelm_modeled_benefit_and_no_trade_is_optimal():
    a = asset(fee_minor_per_lot=10, spread_minor_per_lot=20, min_trade_notional_minor=2500)
    r = optimize_lot_rebalance(case([a], returns={"A": 10}))
    assert r["ledger"]["gross_trade_notional_minor"] == 0
    assert r["ledger"]["total_cost_minor"] == 0
    assert r["no_trade_comparator_improvement_minor_x10000"] == 0


def test_capacity_below_minimum_notional_disables_trade_without_relaxation():
    a = asset(min_trade_notional_minor=2500, max_trade_notional_minor=2000)
    r = optimize_lot_rebalance(case([a]))
    assert r["ledger"]["assets"][0]["effective_max_buy_lots"] == 0
    assert r["ledger"]["gross_trade_notional_minor"] == 0


def test_odd_opening_units_preserved_and_sale_costs_exact():
    a = asset(
        opening_units=7, lot_units=3, mark_minor_per_unit=100, fee_minor_per_lot=1, spread_minor_per_lot=1
    )
    r = optimize_lot_rebalance(case([a], cash=1000, returns={"A": -5000}))
    ledger = r["ledger"]
    row = ledger["assets"][0]
    assert row["sell_lots"] == 2 and row["sell_units"] == 6 and row["closing_units"] == 1
    assert row["opening_odd_lot_units"] == row["closing_odd_lot_units"] == 1
    assert ledger["closing_free_cash_minor"] == 1596 and ledger["postcost_nav_minor"] == 1696


def test_sale_cash_reuse_explicit_pending_receivable_and_cannot_fund_buys():
    a = asset(opening_units=10)
    b = asset("B")
    open_case = case([a, b], cash=0, returns={"A": -2000, "B": 500})
    yes = optimize_lot_rebalance(open_case)["ledger"]
    no = optimize_lot_rebalance(open_case | {"reuse_sale_proceeds": False})["ledger"]
    assert yes["assets"][0]["sell_lots"] == 10 and yes["assets"][1]["buy_lots"] == 10
    assert yes["closing_free_cash_minor"] == 0 and yes["closing_unsettled_minor"] == 0
    assert no["assets"][0]["sell_lots"] == 10 and no["assets"][1]["buy_lots"] == 0
    assert no["closing_free_cash_minor"] == 0 and no["closing_unsettled_minor"] == 10000
    assert no["postcost_nav_minor"] == 10000
    assert no["scenarios"]["BASE"]["modeled_unsettled_pnl_minor_x10000"] == 0


def test_opening_unsettled_claim_never_spent_and_free_cash_return_only():
    a = asset()
    r = optimize_lot_rebalance(
        case(
            [a],
            cash=0,
            pending=10000,
            scenarios=[{"id": "BASE", "asset_return_bps": {"A": 1000}, "free_cash_return_bps": 100}],
        )
    )
    assert r["ledger"]["gross_trade_notional_minor"] == 0
    assert r["ledger"]["worst_terminal_nav_minor_x10000"] == 10000 * 10000
    assert r["ledger"]["closing_unsettled_minor"] == 10000


def test_gross_actual_trade_turnover_cap_not_target_difference():
    a = asset(opening_units=10)
    b = asset("B")
    r = optimize_lot_rebalance(case([a, b], cash=0, returns={"A": -2000, "B": 1000}, turnover_cap_bps=6000))
    ledger = r["ledger"]
    assert ledger["gross_trade_notional_minor"] <= 6000
    assert frac(ledger["gross_turnover_over_opening_nav"]) <= Fraction(3, 5)
    assert ledger["assets"][0]["sell_lots"] + ledger["assets"][1]["buy_lots"] <= 6


def test_postcost_cash_and_name_bounds_not_pretrade_nav_bounds():
    a = asset(max_weight_bps=5000, fee_minor_per_lot=100, spread_minor_per_lot=0)
    r = optimize_lot_rebalance(case([a], min_free_cash_weight_bps=5000, returns={"A": 5000}))
    ledger = r["ledger"]
    assert ledger["assets"][0]["buy_lots"] == 4  # five lots would breach 50% postcost box
    assert ledger["postcost_nav_minor"] == 9600
    assert frac(ledger["assets"][0]["postcost_asset_weight"]) == Fraction(4000, 9600)
    assert frac(ledger["closing_free_cash_weight"]) >= Fraction(1, 2)


def test_integer_target_tracking_leftover_cash_and_exact_deviation():
    a = asset(lot_units=2, mark_minor_per_unit=250, fee_minor_per_lot=3, spread_minor_per_lot=2)
    p = case(
        [a],
        cash=1000,
        objective="target_tracking",
        target_asset_weight_bps={"A": 7000},
        target_cash_weight_bps=3000,
        tracking_cost_penalty_bps=10000,
    )
    r = optimize_lot_rebalance(p)
    ledger = r["ledger"]
    assert ledger["assets"][0]["buy_lots"] == 1 and ledger["assets"][0]["closing_units"] == 2
    assert ledger["closing_free_cash_minor"] == 495 and ledger["postcost_nav_minor"] == 995
    gap = Fraction(7, 10) - Fraction(500, 995)
    assert frac(ledger["target_deviation"]["half_l1_postcost_weight_deviation"]) == gap
    assert ledger["tracking_cost_objective_minor_x10000"] == 398 * 10000
    assert r["no_trade_comparator_improvement_minor_x10000"] == 1002 * 10000


def test_forced_restoration_does_not_claim_benefit_vs_infeasible_hold():
    a = asset(opening_units=10, max_weight_bps=5000)
    r = optimize_lot_rebalance(case([a], cash=0))
    assert r["ledger"]["feasible"]
    assert not r["no_trade"]["feasible"]
    assert r["no_trade_comparator_improvement_minor_x10000"] is None
    assert r["comparison_status"] == "no_trade_infeasible_no_benefit_claim"


def test_ineligible_unrestorable_hold_fails_closed():
    a = asset(opening_units=10, eligible=False, max_weight_bps=5000)
    with pytest.raises(ValueError, match="no optimal bounded"):
        optimize_lot_rebalance(case([a], cash=0))


def independent_enumeration(p):
    """Independent direct integer enumeration for the small test fixture."""
    a = p["assets"]
    initial = (
        sum(i["opening_units"] * i["mark_minor_per_unit"] for i in a)
        + p["opening_free_cash_minor"]
        + p["opening_unsettled_minor"]
    )
    limits = []
    for i in a:
        v = i["lot_units"] * i["mark_minor_per_unit"]
        maximum = i["max_trade_notional_minor"] // v
        limits.append(range(-min(maximum, i["opening_units"] // i["lot_units"]), maximum + 1))
    best = None
    for q in itertools.product(*limits):
        marks = [i["mark_minor_per_unit"] * i["lot_units"] for i in a]
        notional = [abs(j) * m for j, m in zip(q, marks, strict=True)]
        if any(
            j and (not i["eligible"] or abs(j) * m < i["min_trade_notional_minor"])
            for i, j, m in zip(a, q, marks, strict=True)
        ):
            continue
        cost = sum(
            abs(j) * (i["fee_minor_per_lot"] + i["spread_minor_per_lot"]) for i, j in zip(a, q, strict=True)
        )
        buy = sum(max(j, 0) * m for j, m in zip(q, marks, strict=True))
        sell = sum(max(-j, 0) * m for j, m in zip(q, marks, strict=True))
        free = p["opening_free_cash_minor"] - buy - cost + (sell if p["reuse_sale_proceeds"] else 0)
        pend = p["opening_unsettled_minor"] + (0 if p["reuse_sale_proceeds"] else sell)
        values = [
            (i["opening_units"] + j * i["lot_units"]) * i["mark_minor_per_unit"]
            for i, j in zip(a, q, strict=True)
        ]
        nav = sum(values) + free + pend
        if free < 0 or nav <= 0 or sum(notional) * 10000 > p["turnover_cap_bps"] * initial:
            continue
        if free * 10000 < p["min_free_cash_weight_bps"] * nav:
            continue
        if any(
            not i["min_weight_bps"] * nav <= v * 10000 <= i["max_weight_bps"] * nav
            for i, v in zip(a, values, strict=True)
        ):
            continue
        if p["objective"] == "robust_wealth":
            score = -min(
                nav * 10000
                + sum(v * s["asset_return_bps"][i["symbol"]] for i, v in zip(a, values, strict=True))
                + free * s["free_cash_return_bps"]
                for s in p["scenarios"]
            )
        else:
            score = sum(
                abs(v * 10000 - p["target_asset_weight_bps"][i["symbol"]] * nav)
                for i, v in zip(a, values, strict=True)
            )
            score += (
                abs((free + pend) * 10000 - p["target_cash_weight_bps"] * nav)
                + p["tracking_cost_penalty_bps"] * cost
            )
        best = score if best is None else min(best, score)
    return best


@pytest.mark.parametrize("tracking", [False, True])
@pytest.mark.parametrize("reuse", [False, True])
def test_independent_exhaustive_lot_objective(tracking, reuse):
    rng = np.random.default_rng(219)
    for _ in range(5):
        a = asset(
            opening_units=3,
            lot_units=2,
            mark_minor_per_unit=100,
            max_trade_notional_minor=600,
            min_trade_notional_minor=250,
            fee_minor_per_lot=2,
            spread_minor_per_lot=3,
        )
        b = asset(
            "B",
            opening_units=2,
            lot_units=1,
            mark_minor_per_unit=150,
            max_trade_notional_minor=600,
            fee_minor_per_lot=1,
            spread_minor_per_lot=2,
        )
        r1, r2 = rng.integers(-1500, 3500, size=(2, 2))
        p = case(
            [a, b],
            cash=700,
            reuse_sale_proceeds=reuse,
            turnover_cap_bps=9000,
            scenarios=[
                {
                    "id": "FIRST",
                    "asset_return_bps": {"A": int(r1[0]), "B": int(r1[1])},
                    "free_cash_return_bps": 10,
                },
                {
                    "id": "SECOND",
                    "asset_return_bps": {"A": int(r2[0]), "B": int(r2[1])},
                    "free_cash_return_bps": 0,
                },
            ],
        )
        if tracking:
            p.update(
                objective="target_tracking",
                target_asset_weight_bps={"A": 3000, "B": 5000},
                target_cash_weight_bps=2000,
                tracking_cost_penalty_bps=10000,
            )
        ledger = optimize_lot_rebalance(p)["ledger"]
        obtained = (
            ledger["tracking_cost_objective_minor_x10000"]
            if tracking
            else -ledger["worst_terminal_nav_minor_x10000"]
        )
        assert obtained == independent_enumeration(p)


def next_case(first, next_decision="2020-01-02T12:00:00Z", settled=0):
    report = optimize_lot_rebalance(first)
    next_p = copy.deepcopy(first)
    for a in next_p["assets"]:
        a.update(
            opening_units=report["closing_state"]["units"][a["symbol"]],
            mark_minor_per_unit=a["mark_minor_per_unit"] + 25,
            mark_event_at="2020-01-02T11:59:00Z",
            mark_observed_at="2020-01-02T11:59:30Z",
        )
    next_p.update(
        decision_at=next_decision,
        holdings_at=next_decision,
        forecast_observed_at="2020-01-02T11:00:00Z",
        opening_state_receipt_sha256=report["closing_state_sha256"],
        opening_free_cash_minor=report["closing_state"]["free_cash_minor"] + settled,
        opening_unsettled_minor=report["closing_state"]["unsettled_minor"] - settled,
    )
    return next_p, report


def test_replay_derives_pretrade_units_cash_settlement_and_mark_drift():
    first = case(
        [asset(opening_units=7, lot_units=3, mark_minor_per_unit=100), asset("B")],
        cash=500,
        returns={"A": -5000, "B": 1000},
        reuse_sale_proceeds=False,
    )
    second, previous = next_case(first, settled=300)
    entries = [{"case": first, "settled_previous_minor": 0}, {"case": second, "settled_previous_minor": 300}]
    r = replay_lot_rebalances(entries)
    prev = previous["ledger"]
    now = r["records"][1]
    drift = sum(a["opening_units"] * 25 for a in second["assets"])
    assert now["intervening_model_mark_pnl_minor"] == drift
    assert now["report"]["ledger"]["opening_nav_minor"] == prev["postcost_nav_minor"] + drift
    assert now["report"]["ledger"]["opening_free_cash_minor"] == prev["closing_free_cash_minor"] + 300
    assert now["report"]["ledger"]["opening_unsettled_minor"] == prev["closing_unsettled_minor"] - 300
    broken = copy.deepcopy(entries)
    broken[1]["case"]["assets"][0]["opening_units"] += 1
    with pytest.raises(ValueError, match="prior simulated ledger"):
        replay_lot_rebalances(broken)
    broken = copy.deepcopy(entries)
    broken[1]["case"]["opening_free_cash_minor"] += 1
    with pytest.raises(ValueError, match="prior simulated ledger"):
        replay_lot_rebalances(broken)


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p.update(holdings_at="2020-01-01T11:00:00Z"),
        lambda p: p.update(forecast_observed_at=p["decision_at"]),
        lambda p: p["assets"][0].update(mark_observed_at="2020-01-01T12:00:01Z"),
        lambda p: p.update(max_mark_age_seconds=10),
        lambda p: p["assets"][0].update(lot_units=1.5),
        lambda p: p["assets"][0].update(eligible=1),
        lambda p: p["assets"][0].update(mark_receipt_sha256="unknown"),
        lambda p: p["scenarios"][0]["asset_return_bps"].update(A=-10001),
        lambda p: p.update(target_asset_weight_bps={"A": 5000}, target_cash_weight_bps=4000),
    ],
)
def test_clocks_financial_encoding_or_source_claims_fail_closed(change):
    p = case()
    change(p)
    with pytest.raises(ValueError):
        optimize_lot_rebalance(p)


def test_fixed_quantity_cost_bridge_separate_from_reoptimization():
    from quantai.portfolio.lot_rebalance import compare_lot_friction

    a = asset(fee_minor_per_lot=10, spread_minor_per_lot=20, min_trade_notional_minor=3000)
    # Small modeled gain makes the actual costed policy hold. Dropping
    # costs separately makes buying beneficial; that gap is not the cost
    # on an unchanged position.
    report = compare_lot_friction(case([a], returns={"A": 50}))
    assert report["costed"]["ledger"]["gross_trade_notional_minor"] == 0
    assert report["exact_postfill_nav_cost_removed_minor"] == 0
    assert report["same_quantity_zero_cost_ledger"]["gross_trade_notional_minor"] == 0
    assert report["zero_cost_reoptimization"]["report"]["ledger"]["gross_trade_notional_minor"] == 10000
    assert report["zero_cost_reoptimization"]["worst_modeled_terminal_nav_gap_minor_x10000"] == 50 * 10000


def test_fixed_quantity_cost_bridge_liquidity_and_cash_carry():
    from quantai.portfolio.lot_rebalance import compare_lot_friction

    a = asset(fee_minor_per_lot=10, spread_minor_per_lot=20, max_trade_notional_minor=5000)
    p = case([a], scenarios=[{"id": "BASE", "asset_return_bps": {"A": 1000}, "free_cash_return_bps": 100}])
    r = compare_lot_friction(p)
    assert r["exact_postfill_nav_cost_removed_minor"] == 150
    ledger = r["costed"]["ledger"]
    z = r["same_quantity_zero_cost_ledger"]
    assert z["closing_free_cash_minor"] - ledger["closing_free_cash_minor"] == 150
    assert (
        z["scenarios"]["BASE"]["terminal_nav_minor_x10000"]
        - ledger["scenarios"]["BASE"]["terminal_nav_minor_x10000"]
        == 150 * 10100
    )


def test_zero_cost_reoptimization_may_be_infeasible_due_to_postcost_weight_box():
    from quantai.portfolio.lot_rebalance import compare_lot_friction

    a = asset(
        mark_minor_per_unit=100, fee_minor_per_lot=10, max_trade_notional_minor=500, min_weight_bps=5200
    )
    p = case(
        [a],
        cash=1000,
        objective="target_tracking",
        target_asset_weight_bps={"A": 5300},
        target_cash_weight_bps=4700,
        tracking_cost_penalty_bps=10000,
    )
    report = compare_lot_friction(p)
    assert report["costed"]["ledger"]["assets"][0]["buy_lots"] == 5
    assert not report["same_quantity_zero_cost_ledger"]["feasible"]
    assert report["zero_cost_reoptimization"]["status"] == "withheld_zero_cost_reoptimization"
    assert report["zero_cost_reoptimization"]["report"] is None


def test_replay_rejects_wrong_receipt_and_excess_settlement():
    first = case([asset(opening_units=10)], cash=0, returns={"A": -1000}, reuse_sale_proceeds=False)
    second, _ = next_case(first, settled=1000)
    entries = [{"case": first, "settled_previous_minor": 0}, {"case": second, "settled_previous_minor": 1000}]
    bad = copy.deepcopy(entries)
    bad[1]["case"]["opening_state_receipt_sha256"] = "f" * 64
    with pytest.raises(ValueError, match="previous simulated closing state"):
        replay_lot_rebalances(bad)
    bad = copy.deepcopy(entries)
    bad[1]["settled_previous_minor"] = 10001
    with pytest.raises(ValueError, match="more than prior outstanding claim"):
        replay_lot_rebalances(bad)


def test_published_fixture_cli_roundtrip_and_cash_ledger(tmp_path):
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    from quantai.multicurrency.model import sha

    root = Path(__file__).resolve().parents[1]
    env = os.environ | {"PYTHONPATH": str(root / "src")}
    command = [sys.executable, str(root / "scripts/audit_lot_rebalance.py"), "--input"]
    fixture = str(root / "scripts/fixtures/lot_rebalance_synthetic.json")
    receipt = json.loads(subprocess.check_output(command + [fixture, "--compare-friction"], env=env))
    assert receipt["receipt_sha256"] == sha({k: v for k, v in receipt.items() if k != "receipt_sha256"})
    assert receipt["exact_postfill_nav_cost_removed_minor"] == 9
    md = subprocess.check_output(
        command + [fixture, "--compare-friction", "--format", "markdown"], env=env, text=True
    )
    assert "Odd units retained" in md and "fixed_quantity" not in md
    assert "Fixed-quantity postfill NAV cost removed" in md and "Free cash / unsettled claim" in md
    chain = str(root / "scripts/fixtures/lot_rebalance_replay_synthetic.json")
    r = json.loads(subprocess.check_output(command + [chain], env=env))
    assert r["records"][1]["intervening_model_mark_pnl_minor"] == 75
    assert r["records"][1]["report"]["ledger"]["opening_nav_minor"] == 1966
    assert r["records"][1]["settled_previous_minor"] == 300
    assert r["receipt_sha256"] == sha({k: v for k, v in r.items() if k != "receipt_sha256"})
    bad = tmp_path / "duplicate.json"
    bad.write_text('{"schema":"x","schema":"y"}')
    rejected = subprocess.run(command + [str(bad)], env=env, capture_output=True, text=True)
    assert rejected.returncode != 0 and "duplicate JSON field" in rejected.stderr
