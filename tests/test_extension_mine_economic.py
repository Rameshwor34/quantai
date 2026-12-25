"""Daily MineAI economic scenario invariants and bounded synthetic witness."""
from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from quantai.mine.economic import (
    EconomicScenario,
    Maintenance,
    TariffChange,
    daily_ledger,
    paired_scenarios,
    summarize_ledger,
    synthetic_reward_witness,
)

START = date(2028, 2, 28)
BASE = EconomicScenario(tariff=(TariffChange(START, 0.1),))


# M145: physically consistent energy, uptime, standby and timing.
def test_daily_energy_and_cash_conservation():
    scenario = replace(BASE, uptime=0.5, auxiliary_active_fraction=0.2,
                       standby_fraction=0.1, fixed_usd_day=2, opening_cash_usd=100)
    rewards = np.full((3, 2), 0.2)
    x = daily_ledger(START, rewards, scenario)
    expected_energy = 234 * 15 * 24 / 1000 * (0.5 * 1.2 + 0.5 * 0.1)
    assert x.energy_kwh == pytest.approx([expected_energy] * 3)
    assert x.revenue == pytest.approx(np.full((3, 2), 234 * 0.5 * 0.2))
    costs = expected_energy * 0.1 + 2
    assert x.operating_cost == pytest.approx([costs] * 3)
    assert x.closing_balance == pytest.approx(100 + np.cumsum(x.daily_net, axis=0))
    assert x.closing_balance == pytest.approx(x.opening_balance_after_costs + x.revenue)


def test_idle_load_costs_and_no_reward():
    scenario = replace(BASE, uptime=0, standby_fraction=0.25, auxiliary_active_fraction=1, fixed_usd_day=1)
    x = daily_ledger(START, np.ones((2, 3)), scenario)
    assert np.all(x.revenue == 0)
    assert x.energy_kwh == pytest.approx([84.24 * 0.25] * 2)
    assert x.operating_cost == pytest.approx([84.24 * 0.25 * 0.1 + 1] * 2)


# M146: precise tariff change boundary, leap day and explicit exclusions.
def test_tariff_schedule_leap_day_and_cost_basis():
    changed = replace(BASE, tariff=(
        TariffChange(START, 0.1), TariffChange(date(2028, 2, 29), 0.2), TariffChange(date(2028, 3, 2), 0.05),
    ))
    x = daily_ledger(START, np.zeros((4, 1)), changed)
    assert x.days == (START, date(2028, 2, 29), date(2028, 3, 1), date(2028, 3, 2))
    assert x.tariff_usd_kwh.tolist() == [0.1, 0.2, 0.2, 0.05]
    assert x.electricity_cost == pytest.approx(84.24 * x.tariff_usd_kwh)
    assert "taxes" in summarize_ledger(x)["assumptions"]["excluded"]


@pytest.mark.parametrize("schedule", [
    (), (TariffChange(START + timedelta(days=1), 0.1),),
    (TariffChange(START, 0.1), TariffChange(START, 0.2)),
    (TariffChange(START, 0.1), TariffChange(START + timedelta(days=3), 0.2)),
    (TariffChange(START, float("nan")),),
])
def test_tariff_schedule_rejected(schedule):
    with pytest.raises(ValueError):
        daily_ledger(START, np.zeros((3, 1)), replace(BASE, tariff=schedule))


# M147: calendar-aging and outages do not reset aging or avoid scheduled costs.
def test_degradation_and_maintenance():
    scenario = replace(BASE, daily_hashrate_retention=0.99, daily_efficiency_multiplier=1.01,
                       maintenance=(Maintenance(START + timedelta(days=1), 1, 7),),
                       standby_fraction=0.1)
    x = daily_ledger(START, np.ones((3, 1)), scenario)
    assert x.active_hashrate_ths == pytest.approx([234, 0, 234 * 0.99**2])
    assert x.effective_efficiency_j_th == pytest.approx([15, 15 * 1.01, 15 * 1.01**2])
    assert x.energy_kwh[1] == pytest.approx(234 * 0.99 * 15 * 1.01 * 0.024 * 0.1)
    assert x.operating_cost[1] == pytest.approx(x.electricity_cost[1] + 7)
    assert x.revenue[1, 0] == 0
    assert x.revenue[2, 0] == pytest.approx(234 * 0.99**2)


@pytest.mark.parametrize("maintenance", [
    (Maintenance(START, 1.1),),
    (Maintenance(START, 1, -1),),
    (Maintenance(START - timedelta(days=1)),),
    (Maintenance(START), Maintenance(START)),
])
def test_invalid_maintenance_rejected(maintenance):
    with pytest.raises(ValueError):
        daily_ledger(START, np.ones((3, 1)), replace(BASE, maintenance=maintenance))


# M148: discounted cash timing, up-front capex, payback/censoring and liquidity.
def test_discounted_cashflow_exact_oracle():
    scenario = replace(BASE, opening_cash_usd=100, capex_usd=30, annual_discount_rate=0.1)
    x = daily_ledger(START, np.full((2, 1), 0.1), scenario)
    expected = -30 + sum(23.4 / 1.1**((i + 1) / 365) - 8.424 / 1.1**(i / 365) for i in range(2))
    assert x.discounted_npv[0] == pytest.approx(expected)
    assert x.closing_balance[-1, 0] == pytest.approx(100 - 30 + 2 * (23.4 - 8.424))
    # Reserve affects liquidity only, not NPV.
    richer = daily_ledger(START, np.full((2, 1), 0.1), replace(scenario, opening_cash_usd=1000))
    assert richer.discounted_npv == pytest.approx(x.discounted_npv)


def test_intra_day_shortfall_and_right_censored_payback():
    scenario = replace(BASE, capex_usd=10, opening_cash_usd=10)
    x = daily_ledger(START, np.array([[0.2, 0], [0.2, 0]]), scenario)
    assert x.first_payback_day == (START, None)
    assert x.first_liquidity_shortfall == (START, START)
    assert x.closing_balance[0, 0] > 0  # end-of-day cash alone would miss breach
    s = summarize_ledger(x)
    assert s["payback"] == {"defined": True, "recovered_count": 1, "right_censored_count": 1, "recovered_fraction": .5}
    assert s["liquidity_shortfall"]["mean"] == 1


def test_zero_capex_is_undefined_and_single_path_uncertainty_is_null():
    x = daily_ledger(START, np.ones((2, 1)), BASE)
    assert x.first_payback_day == (None,)
    s = summarize_ledger(x)
    assert s["payback"]["defined"] is False
    assert s["payback"]["right_censored_count"] is None
    assert s["npv_usd"]["mc_standard_error"] is None


# M149: paired (correlated via shared reward path) deltas and uncertainty.
def test_same_scenario_and_constant_cost_delta():
    r = synthetic_reward_witness(days=31, paths=100, seed=44)
    identical = paired_scenarios(START, r, BASE, BASE)
    assert identical["paired_npv_delta_usd"] == {"mean": 0, "mc_standard_error": 0, "p10": 0, "p50": 0, "p90": 0}
    variant = replace(BASE, fixed_usd_day=2)
    result = paired_scenarios(START, r, BASE, variant)
    assert result["paired_npv_delta_usd"]["mean"] == pytest.approx(-62)
    assert result["paired_npv_delta_usd"]["mc_standard_error"] < 1e-12


def test_paired_uncertainty_matches_direct_path_deltas():
    r = synthetic_reward_witness(days=30, paths=128, seed=9)
    variant = replace(BASE, uptime=0.6)
    a = daily_ledger(START, r, BASE)
    b = daily_ledger(START, r, variant)
    expected = b.discounted_npv - a.discounted_npv
    result = paired_scenarios(START, r, BASE, variant)["paired_npv_delta_usd"]
    assert result["mean"] == pytest.approx(expected.mean())
    assert result["mc_standard_error"] == pytest.approx(expected.std(ddof=1) / np.sqrt(len(expected)))


# M150: actual bounded deterministic hypothetical witness, not real-world calibration.
def test_bounded_replayable_synthetic_witness():
    r = synthetic_reward_witness(days=90, paths=128, seed=42)
    assert np.array_equal(r, synthetic_reward_witness(days=90, paths=128, seed=42))
    assert not np.array_equal(r, synthetic_reward_witness(days=90, paths=128, seed=43))
    assert np.all(r[0] == 0.12)
    assert np.all(r > 0)
    base = replace(BASE, capex_usd=600, opening_cash_usd=700, fixed_usd_day=2)
    variant = replace(base, tariff=(TariffChange(START, 0.1),
                                   TariffChange(START + timedelta(days=30), 0.2)))
    result = paired_scenarios(START, r, base, variant)
    assert result["baseline"]["n_paths"] == 128
    assert result["baseline"]["days"] == 90
    assert result["paired_npv_delta_usd"]["mean"] == pytest.approx(-84.24 * 0.1 * 60)
    assert result["paired_npv_delta_usd"]["mc_standard_error"] < 1e-10


@pytest.mark.parametrize("kwargs", [
    {"days": True}, {"days": 3661}, {"days": 1000, "paths": 1001},
    {"seed": -1}, {"daily_log_sigma": float("inf")}, {"initial_rate": -1},
])
def test_synthetic_witness_bounds(kwargs):
    with pytest.raises(ValueError):
        synthetic_reward_witness(**kwargs)


@pytest.mark.parametrize("r", [
    np.ones((2, 2), dtype=bool), np.ones((2, 2), dtype=str), np.ones(2),
    np.array([[float("nan")]]), np.array([[-1]]), np.empty((1, 0)), np.zeros((1000, 1001)),
])
def test_reward_matrix_rejected(r):
    with pytest.raises(ValueError):
        daily_ledger(START, r, BASE)


@pytest.mark.parametrize("changes", [
    {"uptime": True}, {"uptime": 1.1}, {"standby_fraction": -1},
    {"daily_hashrate_retention": 0}, {"daily_efficiency_multiplier": .99},
    {"opening_cash_usd": -1}, {"annual_discount_rate": float("inf")}, {"capex_usd": 10**1000},
])
def test_scenario_rejected(changes):
    with pytest.raises(ValueError):
        daily_ledger(START, np.ones((2, 1)), replace(BASE, **changes))
