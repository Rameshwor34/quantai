import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from quantai.backtest.execution import ExecutionPolicy
from quantai.portfolio.target_distance_bounds import (
    conditional_target_distance_bounds,
    run_target_distance_study,
    target_distance,
)


def test_cash_inclusive_postcost_target_distance_oracle():
    d=target_distance([40.,10.],40.,[.5,.25],pre_nav=100.)
    # Post NAV 90; desired dollars 45,22.5,22.5; absolute gap 35.
    assert d["post_nav"]==90
    assert d["distance_dollars"]==pytest.approx(17.5)
    assert d["distance_over_pre_nav"]==pytest.approx(.175)
    assert d["cash_gap_dollars"]==pytest.approx(17.5)


def test_exact_linear_target_distance_and_gross_floor_tradeoff():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=100.,half_spread_bps=0.,impact_kappa=0.)
    kwargs=dict(request=[50.],positions=[0.],adv=[1000.],sigma=[.1],eligible=[True],
                cash=100.,nav=100.,target=[.5],policy=p,actual_fill=[50.])
    loose=conditional_target_distance_bounds(**kwargs,gross_floor_fraction=0.)
    tight=conditional_target_distance_bounds(**kwargs,gross_floor_fraction=1.)
    assert loose["lower_distance_dollars"]==pytest.approx(0.)
    assert loose["best_feasible_upper_distance_dollars"]==pytest.approx(0.)
    assert tight["lower_distance_dollars"]==pytest.approx(.25)
    assert tight["best_feasible_upper_distance_dollars"]==pytest.approx(.25)
    assert loose["actual_distance"]["distance_dollars"]==pytest.approx(.25)
    assert tight["zero_impact_exact_lp"]


def test_nonlinear_scalar_target_oracle_and_infeasible_conservative_floor():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=10.,half_spread_bps=0.,impact_kappa=.5)
    # Target half invested; true distance zero at q = .5*(100-cost(q)).
    exact=brentq(lambda q:q-.5*(100-.001*q-.5*.2*q*np.sqrt(q/200)),0,50)
    kwargs=dict(request=[50.],positions=[0.],adv=[200.],sigma=[.2],eligible=[True],
                cash=100.,nav=100.,target=[.5],policy=p,actual_fill=[exact])
    d=conditional_target_distance_bounds(**kwargs,gross_floor_fraction=0.)
    assert d["lower_distance_dollars"]<=1e-8
    assert d["best_feasible_upper_distance_dollars"]<=1e-8
    # Cash-limited all-invested order: actual nonlinear root is feasible at
    # full gross floor, but upper-envelope cost requires a smaller fill.
    funded=brentq(lambda q:q+.001*q+.5*.2*q*np.sqrt(q/200)-100,0,100)
    x=conditional_target_distance_bounds([100.],[0.],[200.],[.2],[True],cash=100.,nav=100.,
                                         target=[1.],policy=p,actual_fill=[funded],gross_floor_fraction=1.)
    assert x["conservative_candidate"]["status"]=="conservative_infeasible"
    assert x["best_feasible_upper_distance_dollars"]==pytest.approx(0.,abs=1e-8)


def test_mismatched_request_and_actual_direction_rejected():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=0.,half_spread_bps=0.,impact_kappa=0.)
    with pytest.raises(ValueError,match="request"):
        conditional_target_distance_bounds([20.],[0.],[100.],[.1],[True],cash=100.,nav=100.,
                                           target=[.5],policy=p,actual_fill=[20.],gross_floor_fraction=0.)
    with pytest.raises(ValueError,match="direction"):
        conditional_target_distance_bounds([50.],[0.],[100.],[.1],[True],cash=100.,nav=100.,
                                           target=[.5],policy=p,actual_fill=[-10.],gross_floor_fraction=0.)


def test_actual_fixed_panel_brackets_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_target_distance_study(root)
    assert len(d["panels"])==3
    count=0
    for p in d["panels"]:
        assert len(p["cases"])==6
        for case in p["cases"]:
            assert case["oos_observations"]==120 and case["scheduled_orders"]==4
            for order in case["orders"]:
                assert order["prior_decision"]<order["execution"]
                assert order["monotone_relaxed_lower"]
                assert len(order["floor_brackets"])==3
                count+=len(order["floor_brackets"])
                for r in order["floor_brackets"]:
                    assert r["lower_distance_dollars"]<=r["best_feasible_upper_distance_dollars"]+1e-6
                    assert r["best_feasible_upper_distance_dollars"]<=r["actual_distance"]["distance_dollars"]+1e-6
    assert count==216
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
