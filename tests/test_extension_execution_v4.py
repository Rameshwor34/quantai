"""Controlled execution evidence; all fixtures synthetic."""
import numpy as np
import pandas as pd
import pytest

from quantai.backtest.execution import (
    ExecutionPolicy,
    execution_sensitivity,
    reconcile_execution,
    simulate_execution,
)


def _panel():
    idx = pd.date_range("2020-01-01", periods=5)
    targets = pd.DataFrame(np.nan, index=idx, columns=["A", "B"])
    targets.iloc[0] = [1.0, 0.0]
    targets.iloc[2] = [0.0, 1.0]
    returns = pd.DataFrame(0., index=idx, columns=targets.columns)
    adv = pd.DataFrame(1000., index=idx, columns=targets.columns)
    sigma = pd.DataFrame(.02, index=idx, columns=targets.columns)
    eligible = pd.DataFrame(True, index=idx, columns=targets.columns)
    return targets, returns, adv, sigma, eligible


def _policy(**kwargs):
    return ExecutionPolicy(initial_cash=100, fee_bps=0, half_spread_bps=0, impact_kappa=0, **kwargs)


def test_m127_schedule_and_causal_input():
    t, r, a, s, e = _panel()
    a.iloc[1] = 1e9
    result = simulate_execution(t, r, a, s, e, _policy(participation_limit=.05))
    assert result.filled_dollars.iloc[0].sum() == 0
    assert result.filled_dollars.iloc[1]["A"] == 50
    assert result.filled_dollars.iloc[2].sum() == 0
    with pytest.raises(ValueError, match="ordered"):
        simulate_execution(t, r.iloc[::-1], a, s, e, _policy())
    t.iloc[0, 1] = np.nan
    with pytest.raises(ValueError, match="fully specified"):
        simulate_execution(t, r, a, s, e, _policy())


def test_m128_causal_eligibility_and_mark_semantics():
    t, r, a, s, e = _panel()
    e.iloc[0, 0] = False
    result = simulate_execution(t, r, a, s, e, _policy())
    assert result.filled_dollars.iloc[1]["A"] == 0
    e.iloc[0, 0] = True
    r.iloc[1, 0] = np.nan
    with pytest.raises(ValueError, match="missing held"):
        simulate_execution(t, r, a, s, e, _policy())
    result = simulate_execution(t, r, a, s, e, _policy(missing_mark="stale"))
    assert result.filled_dollars.iloc[1]["A"] == 100
    assert result.ledger.iloc[1].stale_mark_value == 100
    assert result.ledger.iloc[1].stale_positions == 1


def test_m129_participation_turnover_and_cash():
    t, r, a, s, e = _panel()
    result = simulate_execution(t, r, a, s, e, _policy(participation_limit=.03, turnover_limit=.2))
    assert result.filled_dollars.iloc[1]["A"] == 20
    assert result.filled_dollars.iloc[1].abs().sum() <= 30
    assert result.ledger.turnover.max() <= .2+1e-12
    assert result.ledger.cash.min() >= 0
    assert result.ending_positions.min().min() >= 0


def test_m130_nonlinear_impact_actual_dollars():
    t, r, a, s, e = _panel()
    t.iloc[2] = np.nan
    p = ExecutionPolicy(initial_cash=100, participation_limit=.025, fee_bps=0, half_spread_bps=0, impact_kappa=.1)
    q = ExecutionPolicy(initial_cash=100, participation_limit=.1, fee_bps=0, half_spread_bps=0, impact_kappa=.1)
    small = simulate_execution(t, r, a, s, e, p)
    large = simulate_execution(t, r, a, s, e, q)
    d1 = small.filled_dollars.iloc[1, 0]
    d2 = large.filled_dollars.iloc[1, 0]
    ratio = large.ledger.iloc[1].impact / small.ledger.iloc[1].impact
    assert ratio == pytest.approx((d2/d1)**1.5)
    assert large.ledger.iloc[1].cash >= -1e-9


def test_m131_ledger_reconciliation_and_tamper():
    t, r, a, s, e = _panel()
    r.iloc[1, 0] = .10
    result = simulate_execution(t, r, a, s, e, ExecutionPolicy(initial_cash=100))
    assert reconcile_execution(result)["passes"]
    row = result.ledger.iloc[1]
    assert row.end_nav == pytest.approx(row.start_nav + row.market_pnl - row.total_cost)
    assert row.market_pnl == pytest.approx(result.filled_dollars.iloc[1, 0]*.1)
    result.ledger.iloc[1, result.ledger.columns.get_loc("end_nav")] += 1
    assert not reconcile_execution(result)["passes"]


def test_m132_controlled_capacity_comparison():
    t, r, a, s, e = _panel()
    r.iloc[1, 0] = .10
    r.iloc[3, 1] = .20
    rows = execution_sensitivity(t, r, a, s, e, _policy(), participation_limits=[0, .025, .10])
    assert rows[0]["terminal_nav"] == 100
    assert rows[0]["filled_notional"] == 0
    assert rows[2]["terminal_nav"] > rows[1]["terminal_nav"]
    assert rows[2]["unfilled_notional"] < rows[1]["unfilled_notional"]
    assert all(row["reconciles"] for row in rows)
