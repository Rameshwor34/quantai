"""MineAI simulator: guide numbers, determinism and halving scenario."""

from __future__ import annotations

import pytest

from quantai.mine.rigs import get_rig, list_rigs
from quantai.mine.simulator import (
    breakeven_tariff,
    halving_scenario,
    kwh_per_ths_day,
    miner_margin,
    revenue_per_ths_day,
    simulate_miner,
)

PRICE = 47_400.0
DIFFICULTY = 134.68e12


def test_revenue_per_ths_day_matches_guide():
    rev = revenue_per_ths_day(PRICE, DIFFICULTY)
    assert rev == pytest.approx(0.02214, abs=2e-4)
    # formula by hand: 86400 * 1e12 * (3.125 + 1.1% * 3.125) * P * (1 - 0.01) / (D * 2^32)
    hand = 86400 * 1e12 * (3.125 * 1.011) * PRICE * 0.99 / (DIFFICULTY * 2**32)
    assert rev == pytest.approx(hand, rel=1e-12)


def test_kwh_per_ths_day():
    assert kwh_per_ths_day(15.0) == pytest.approx(15.0 * 0.024)
    assert kwh_per_ths_day(29.5) == pytest.approx(0.708)


def test_breakeven_tariffs_match_guide():
    assert breakeven_tariff(PRICE, DIFFICULTY, "s19j_pro") == pytest.approx(0.0313, abs=5e-4)
    assert breakeven_tariff(PRICE, DIFFICULTY, "s21_pro") == pytest.approx(0.0615, abs=5e-4)
    assert breakeven_tariff(PRICE, DIFFICULTY, "s21_xp") == pytest.approx(0.0683, abs=5e-4)
    # at the break-even tariff the margin is zero
    be = breakeven_tariff(PRICE, DIFFICULTY, "s21_pro")
    m = miner_margin(PRICE, DIFFICULTY, be, "s21_pro")
    assert m["margin_usd_day"] == pytest.approx(0.0, abs=1e-9)


def test_miner_margin_hand_computed():
    rig = get_rig("s21_pro")
    m = miner_margin(PRICE, DIFFICULTY, 0.06, "s21_pro")
    rev_ths = revenue_per_ths_day(PRICE, DIFFICULTY)
    kwh = rig["hashrate_ths"] * kwh_per_ths_day(rig["efficiency_j_th"])
    assert m["revenue_usd_day"] == pytest.approx(rig["hashrate_ths"] * rev_ths)
    assert m["kwh_day"] == pytest.approx(kwh)
    assert m["power_cost_usd_day"] == pytest.approx(kwh * 0.06)
    assert m["margin_usd_day"] == pytest.approx(rig["hashrate_ths"] * rev_ths - kwh * 0.06)
    assert m["margin_per_ths_day"] == pytest.approx(m["margin_usd_day"] / rig["hashrate_ths"])
    assert m["profitable"] is True
    # higher tariff -> lower margin
    high = miner_margin(PRICE, DIFFICULTY, 0.10, "s21_pro")
    assert high["margin_usd_day"] < m["margin_usd_day"]


def test_rigs_are_the_three_guide_miners():
    ids = {r["id"] for r in list_rigs()}
    assert {"s19j_pro", "s21_pro", "s21_xp"} <= ids
    assert get_rig("s21_pro")["hashrate_ths"] == 234.0
    assert get_rig("s19j_pro")["efficiency_j_th"] == 29.5


def test_halving_scenario_reduces_margin_and_breakeven():
    h = halving_scenario(PRICE, DIFFICULTY, 0.06, "s21_pro")
    assert h["after"]["margin_usd_day"] < h["before"]["margin_usd_day"]
    assert h["margin_change"] == pytest.approx(h["after"]["margin_usd_day"] - h["before"]["margin_usd_day"])
    assert h["breakeven_after"] < h["breakeven_before"]
    # after: subsidy halves and difficulty drops 10%
    after = miner_margin(PRICE, DIFFICULTY * 0.9, 0.06, "s21_pro", subsidy=3.125 / 2)
    assert h["after"]["margin_usd_day"] == pytest.approx(after["margin_usd_day"])


def test_simulate_miner_is_deterministic_and_well_formed():
    a = simulate_miner(price=PRICE, difficulty=DIFFICULTY, tariff=0.06, rig="s21_pro", n_paths=300, horizon_months=24, seed=42)
    b = simulate_miner(price=PRICE, difficulty=DIFFICULTY, tariff=0.06, rig="s21_pro", n_paths=300, horizon_months=24, seed=42)
    c = simulate_miner(price=PRICE, difficulty=DIFFICULTY, tariff=0.06, rig="s21_pro", n_paths=300, horizon_months=24, seed=43)
    assert a["quantiles"] == b["quantiles"]
    assert a["loss_probability"] == b["loss_probability"]
    assert a["quantiles"] != c["quantiles"] or a["loss_probability"] != c["loss_probability"]
    q = a["quantiles"]
    assert len(q["p10"]) == len(q["p50"]) == len(q["p90"]) == 24
    for lo, mid, hi in zip(q["p10"], q["p50"], q["p90"], strict=True):
        assert lo <= mid + 1e-9 and mid <= hi + 1e-9
    assert 0.0 <= a["loss_probability"] <= 1.0
    assert "before" in a["halving"] and "after" in a["halving"]
    # loss probability rises with tariff
    hi_tariff = simulate_miner(price=PRICE, difficulty=DIFFICULTY, tariff=0.12, rig="s21_pro", n_paths=300, horizon_months=24, seed=42)
    assert hi_tariff["loss_probability"] >= a["loss_probability"]


def test_simulate_miner_rejects_bad_inputs():
    with pytest.raises(ValueError):
        simulate_miner(price=PRICE, difficulty=0.0, tariff=0.06, rig="s21_pro", n_paths=100)
    with pytest.raises(ValueError):
        revenue_per_ths_day(PRICE, 0.0)
