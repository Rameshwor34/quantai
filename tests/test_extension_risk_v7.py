import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.execution import ExecutionPolicy, simulate_execution
from quantai.portfolio.allocation import allocation_plan, replay_allocation
from quantai.portfolio.allocator_execution import (
    bridge_execution_inputs,
    realized_exposure,
    realized_stress,
    reference_bridge,
    run_allocator_execution_study,
)


def panel():
    return pd.DataFrame({"a":[.01,-.01,.02,1.,0.,0.],"b":[.03,-.03,.06,0.,0.,0.]},
                        index=pd.date_range("2020-01-01",periods=6))


def _inputs(x,p):
    return bridge_execution_inputs(x,p,adv_notional=1000.,sigma_lookback=3,sigma_floor=.001)


def test_bridge_prior_training_and_single_execution_lag():
    x=panel()
    p=allocation_plan(x,lookback=3,rebalance_every=2,method="inverse_volatility")
    targets,r,adv,sigma,eligible=_inputs(x,p)
    assert targets.index[0]==x.index[2]
    assert targets.iloc[0].tolist()==pytest.approx([.75,.25])
    assert targets.index[targets.notna().any(axis=1)].tolist()==[x.index[2],x.index[4]]
    result=simulate_execution(targets,r,adv,sigma,eligible,ExecutionPolicy(initial_cash=1000.,participation_limit=1.,
                             fee_bps=0,half_spread_bps=0,impact_kappa=0))
    assert result.ledger.iloc[0].filled_notional==0
    assert result.ledger.iloc[1].filled_notional==pytest.approx(1000.)
    assert result.ledger.iloc[1].end_nav==pytest.approx(1750.)
    changed=x.copy()
    changed.iloc[3]=[2.,-1.]
    q=allocation_plan(changed,lookback=3,rebalance_every=2,method="inverse_volatility")
    other=_inputs(changed,q)
    pd.testing.assert_series_equal(targets.iloc[0],other[0].iloc[0])
    pd.testing.assert_series_equal(sigma.iloc[0],other[3].iloc[0])


def test_frictionless_unconstrained_engine_matches_ideal_reference():
    x=panel()
    p=allocation_plan(x,lookback=3,rebalance_every=2)
    t,r,a,s,e=_inputs(x,p)
    policy=ExecutionPolicy(initial_cash=1000.,participation_limit=1.,turnover_limit=2.,
                           fee_bps=0,half_spread_bps=0,impact_kappa=0)
    result=simulate_execution(t,r,a,s,e,policy)
    b=reference_bridge(result,replay_allocation(x,p),initial_cash=1000.)
    assert b["actual_terminal_nav"]==pytest.approx(1500.)
    assert b["actual_minus_ideal_nav"]==pytest.approx(0.)
    assert b["n_observations"]==3
    assert realized_exposure(result,p)["max_post_fill_target_distance"]==pytest.approx(0.)


def test_capped_execution_cash_and_stress_notional_reconcile():
    x=panel()
    p=allocation_plan(x,lookback=3,rebalance_every=2)
    t,r,a,s,e=_inputs(x,p)
    policy=ExecutionPolicy(initial_cash=1000.,participation_limit=.1,
                           fee_bps=1,half_spread_bps=2,impact_kappa=.1)
    result=simulate_execution(t,r,a,s,e,policy)
    assert result.filled_dollars.iloc[1].abs().max()==100.
    assert result.ledger.iloc[1].cash>0
    b=reference_bridge(result,replay_allocation(x,p),initial_cash=1000.)
    assert abs(b["bridge_error"])<1e-8
    assert b["actual_cost"]>0
    report=realized_exposure(result,p)
    assert report["max_post_fill_target_distance"]>0
    assert report["final_cash_weight"]>0
    stress=realized_stress(result)
    assert stress["totals"]["uniform_risky_drop"]["pnl"]==pytest.approx(
        -.1*result.ending_positions.iloc[-1].sum())
    assert stress["pnl_components"]["uniform_risky_drop"]["__cash__"]==0


@pytest.fixture(scope="module")
def study():
    return run_allocator_execution_study(Path(__file__).resolve().parents[1]/"apps/web/public/data/returns")


def test_bounded_complete_grid_and_exact_provenance(study):
    runs=study["runs"]
    assert len(runs)==36 and len({(r["panel_id"],r["method"],r["scenario"]["id"]) for r in runs})==36
    for r in runs:
        assert r["reference"]["n_observations"]==120
        assert r["execution"]["observations"]==121
        assert r["scheduled_orders"]==4
        assert r["first_decision"]<r["first_execution"]
        assert r["execution"]["reconciliation"]["passes"]
        assert abs(r["reference"]["bridge_error"])<1e-6
        assert np.isfinite(r["reference"]["actual_minus_ideal_nav"])
        stress=r["stress"]
        for name,row in stress["totals"].items():
            assert sum(stress["pnl_components"][name].values())==pytest.approx(row["pnl"])
    # Fixed targets and frictionless reference are invariant to execution scenario.
    for panel_id in {r["panel_id"] for r in runs}:
        for method in {r["method"] for r in runs}:
            rows=[r for r in runs if r["panel_id"]==panel_id and r["method"]==method]
            assert len({r["reference"]["ideal_terminal_nav"] for r in rows})==1
    payload={k:v for k,v in study.items() if k!="receipt_sha256"}
    wire=json.dumps(payload,sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==study["receipt_sha256"]
