import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

from quantai.backtest.execution import ExecutionPolicy
from quantai.portfolio.fillability_bounds import conditional_fill_bounds, run_fillability_study


def test_buy_cash_oracle_zero_impact_lp_exact():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=100.,half_spread_bps=0.,impact_kappa=0.)
    q=100/1.01
    d=conditional_fill_bounds([100.],[0.],[1000.],[.1],[True],cash=100.,nav=100.,policy=p,actual_fill=[q])
    assert d["upper_relaxed_max_gross"]==pytest.approx(q)
    assert d["lower_conservative_max_gross"]==pytest.approx(q)
    assert d["bound_width"]==pytest.approx(0.)
    assert d["zero_impact_exact_lp"]


def test_sell_funded_buy_and_no_short_or_turnover_breach():
    p=ExecutionPolicy(initial_cash=70.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=0.,half_spread_bps=0.,impact_kappa=0.)
    d=conditional_fill_bounds([-50.,80.],[50.,0.],[1000.,1000.],[.1,.1],[True,True],
                             cash=20.,nav=70.,policy=p,actual_fill=[-50.,70.])
    assert d["upper_relaxed_max_gross"]==pytest.approx(120.)
    assert d["actual_true_feasibility"]["post_cash"]==pytest.approx(0.)
    with pytest.raises(ArithmeticError,match="infeasible"):
        conditional_fill_bounds([-50.,80.],[50.,0.],[1000.,1000.],[.1,.1],[True,True],
                                cash=20.,nav=70.,policy=p,actual_fill=[-50.,80.])


def test_nonlinear_impact_bound_against_independent_scalar_root():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=10.,half_spread_bps=0.,impact_kappa=.5)
    # For one buy exact monotone cash root is an independent nonlinear oracle.
    exact=brentq(lambda q:q+.001*q+.5*.2*q*np.sqrt(q/200)-100,0,100)
    d=conditional_fill_bounds([100.],[0.],[200.],[.2],[True],cash=100.,nav=100.,policy=p,
                             actual_fill=[exact])
    assert d["lower_conservative_max_gross"]<=exact<=d["upper_relaxed_max_gross"]
    assert d["best_witnessed_feasible_gross"]==pytest.approx(exact)
    assert d["conservative_true_feasibility"]["post_cash"]>=-1e-6


def test_ineligible_zero_adv_sign_and_volume_sensitivity():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=.1,turnover_limit=1.,
                      fee_bps=0.,half_spread_bps=0.,impact_kappa=.1)
    a=conditional_fill_bounds([100.,100.],[0.,0.],[100.,0.],[.1,np.nan],[True,False],
                             cash=100.,nav=100.,policy=p)
    b=conditional_fill_bounds([100.,100.],[0.,0.],[200.,0.],[.1,np.nan],[True,False],
                             cash=100.,nav=100.,policy=p)
    assert a["upper_relaxed_max_gross"]==pytest.approx(10.)
    assert b["upper_relaxed_max_gross"]==pytest.approx(20.)
    with pytest.raises(ValueError,match="direction"):
        conditional_fill_bounds([100.,100.],[0.,0.],[200.,0.],[.1,np.nan],[True,False],
                                cash=100.,nav=100.,policy=p,actual_fill=[-2.,0.])


def test_pinned_fixed_volume_grid_and_conditional_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_fillability_study(root)
    assert len(report["panels"])==3
    for p in report["panels"]:
        assert len(p["cases"])==6
        for r in p["cases"]:
            assert r["n_oos"]==120 and r["scheduled_orders"]==4
            assert r["engine"]["reconciliation"]["passes"]
            for z in r["conditional_order_bounds"]:
                assert z["decision_and_liquidity_date"]<z["execution"]
                assert z["actual_true_feasibility"]["gross_fill"]<=z["upper_relaxed_max_gross"]+1e-6
                assert z["best_witnessed_feasible_gross"]>=z["lower_conservative_max_gross"]-1e-6
                assert z["bound_width"]>=0.
    wire=json.dumps({k:v for k,v in report.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
