import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import linprog

from quantai.portfolio.turnover_budget import (
    constrained_minimax_es,
    minimum_restoration_turnover,
    replay_budgeted_policy,
    run_turnover_budget_study,
)


def test_minimum_restoration_matches_independent_lp():
    previous=np.array([.8,.15,.05])
    lo,hi=.2,.5
    d=minimum_restoration_turnover(pd.Series(previous),bounds=(lo,hi))
    assert d["minimum_one_way_turnover"]==pytest.approx(.3)
    n=len(previous)
    A=np.block([[np.eye(n),-np.eye(n)],[-np.eye(n),-np.eye(n)]])
    eq=np.r_[np.ones(n),np.zeros(n)].reshape(1,-1)
    res=linprog(np.r_[np.zeros(n),np.ones(n)/2],A_ub=A,b_ub=np.r_[previous,-previous],
                A_eq=eq,b_eq=[1.],bounds=[(lo,hi)]*n+[(0.,None)]*n,method="highs")
    assert res.success
    assert d["minimum_one_way_turnover"]==pytest.approx(res.fun)
    assert d["attainment_error"]==pytest.approx(0.)


def test_constrained_analytic_minimax_zero_large_and_binding_budget():
    a=pd.DataFrame({"a":[-.2]*4,"b":[0.]*4})
    b=pd.DataFrame({"a":[0.]*4,"b":[-.1]*4})
    prev=pd.Series({"a":.8,"b":.2})
    for budget,expected in [(0.,[.8,.2]),(.1,[.7,.3]),(1.,[1/3,2/3])]:
        w,d=constrained_minimax_es({"a":a,"b":b},prev,alpha=.95,budget=budget)
        assert w.tolist()==pytest.approx(expected)
        assert d["target_one_way_turnover"]<=budget+1e-8
        assert max(d["max_residuals"].values())<1e-8
    w,d=constrained_minimax_es({"a":a,"b":b},prev,alpha=.95,bounds=(.4,.6),budget=.1)
    assert w is None and d["status"]=="infeasible_restoration"
    assert d["minimum_required_turnover"]==pytest.approx(.2)


def test_causal_drift_and_infeasible_skip():
    x=pd.DataFrame({"a":[.01,-.01,.01,4.,0.,0.],
                    "b":[.01,-.01,.01,0.,0.,0.]},index=pd.date_range("2020-01-01",periods=6))
    kwargs=dict(budget=0.,lookback=3,rebalance_every=1,bounds=(.4,.6),block_len=2,
                bootstrap_replicates=1,cost_bps=10.)
    r=replay_budgeted_policy(x,**kwargs)
    assert r["rebalances"][0]["decision"]["status"]=="initial_cash_entry_unbudgeted"
    assert r["rebalances"][0]["training_end"]<r["rebalances"][0]["execution"]
    assert r["infeasible_skips"]>=1
    for row in r["rebalances"][1:]:
        assert row["decision"]["status"]=="infeasible_restoration"
        assert row["gross_traded_notional"]==0.
    assert r["closing_bound_violation_bars"]>0
    assert r["max_daily_wealth_identity_error"]<1e-10
    y=x.copy()
    y.iloc[3:]=[1.,2.]
    q=replay_budgeted_policy(y,**kwargs)
    assert r["rebalances"][0]["target_weights"]==q["rebalances"][0]["target_weights"]


def test_cost_aware_trade_distinction():
    x=pd.DataFrame({"a":[-.02,.03,-.01,.5,.01,-.01],
                    "b":[.01,-.02,.04,-.1,.02,.01]},index=pd.date_range("2021-01-01",periods=6))
    r=replay_budgeted_policy(x,budget=.9,lookback=3,rebalance_every=1,bounds=(0.,1.),
                             block_len=2,bootstrap_replicates=1,cost_bps=100.)
    for row in r["rebalances"]:
        if row["target_weights"] is not None:
            assert row["post_cost_nav"]+row["transaction_cost"]==pytest.approx(row["pretrade_nav"])
            assert row["posttrade_target_weight_max_error"]<1e-10
    assert any(abs(row["actual_half_gross_minus_target_turnover"])>1e-8
               for row in r["rebalances"][1:] if row["actual_half_gross_minus_target_turnover"] is not None)


def test_pinned_three_panel_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_turnover_budget_study(root)
    assert len(d["panels"])==3
    for p in d["panels"]:
        assert len(p["outcomes"])==3
        assert [r["budget"] for r in p["outcomes"]]==[.1,.25,1.]
        for r in p["outcomes"]:
            assert r["n_heldout"]==120
            assert r["scheduled_rebalances"]==4
            assert r["max_daily_wealth_identity_error"]<1e-10
            for row in r["rebalances"]:
                assert row["training_end"]<row["execution"]
                if row["decision"]["status"]=="optimal":
                    assert row["decision"]["target_one_way_turnover"]<=r["budget"]+1e-8
                elif row["decision"]["status"]=="infeasible_restoration":
                    assert row["gross_traded_notional"]==0
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
