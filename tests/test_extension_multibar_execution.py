import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.execution import ExecutionPolicy
from quantai.portfolio.multibar_execution import (
    repeated_targets,
    run_multibar_study,
    static_horizon_bounds,
)


def test_prefix_cash_cannot_borrow_future_sale():
    p=ExecutionPolicy(initial_cash=50.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=0.,half_spread_bps=0.,impact_kappa=0.)
    # Buy capacity only on bar 1; sale only on bar 2. No initial cash.
    adv=np.array([[0.,50.],[50.,0.]])
    d=static_horizon_bounds([-50.,50.],[50.,0.],adv,np.full_like(adv,.1),adv>0,
                            cash=0.,nav=50.,turnover_caps=[100.,100.],policy=p)
    assert d["horizons"][0]["relaxed_upper_gross"]==0.
    assert d["horizons"][1]["relaxed_upper_gross"]==pytest.approx(50.)
    assert d["horizons"][1]["conservative_true_feasible_gross"]==pytest.approx(50.)
    assert d["earliest_completion_not_ruled_out"] is None
    # Reverse order makes sale finance later buy.
    reversed_adv=adv[::-1]
    e=static_horizon_bounds([-50.,50.],[50.,0.],reversed_adv,np.full_like(adv,.1),reversed_adv>0,
                            cash=0.,nav=50.,turnover_caps=[100.,100.],policy=p)
    assert e["earliest_completion_not_ruled_out"]==2
    assert e["earliest_feasible_complete_witness"]==2
    assert e["horizons"][1]["lower_prefix_cash"]==pytest.approx([50.,0.])


def test_static_horizon_respects_cumulative_request_and_turnover():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=1.,turnover_limit=2.,
                      fee_bps=0.,half_spread_bps=0.,impact_kappa=0.)
    adv=np.full((3,1),40.)
    d=static_horizon_bounds([75.],[0.],adv,np.zeros_like(adv),adv>0,cash=100.,nav=100.,
                            turnover_caps=[20.,40.,40.],policy=p)
    assert [r["relaxed_upper_gross"] for r in d["horizons"]]==pytest.approx([20.,60.,75.])
    assert d["earliest_feasible_complete_witness"]==3


def test_nonlinear_impact_lower_is_feasible_on_every_prefix():
    p=ExecutionPolicy(initial_cash=100.,participation_limit=.5,turnover_limit=2.,
                      fee_bps=1.,half_spread_bps=2.,impact_kappa=.5)
    adv=np.full((3,1),100.)
    d=static_horizon_bounds([100.],[0.],adv,np.full_like(adv,.2),adv>0,cash=100.,nav=100.,
                            turnover_caps=[100.]*3,policy=p)
    for r in d["horizons"]:
        assert r["conservative_true_feasible_gross"]<=r["relaxed_upper_gross"]+1e-8
        assert min(r["lower_prefix_cash"])>=-1e-6
        assert r["max_nonlinear_feasibility_residual"]<1e-6
    assert d["horizons"][-1]["relaxed_upper_gross"]>d["horizons"][-1]["conservative_true_feasible_gross"]


def test_refresh_repeats_only_previous_fixed_targets_without_overlap():
    t=pd.DataFrame({"a":[.2,np.nan,np.nan,.8,np.nan,np.nan],"b":[.8,np.nan,np.nan,.2,np.nan,np.nan]})
    r=repeated_targets(t,5)
    assert r["a"].tolist()[:5]==[.2,.2,.2,.8,.8]
    assert pd.isna(r.iloc[-1]["a"])
    with pytest.raises(ValueError):
        repeated_targets(t,0)


def test_pinned_multibar_static_and_causal_witness():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_multibar_study(root)
    assert len(d["panels"])==3
    for p in d["panels"]:
        assert len(p["refresh_cases"])==6
        assert len(p["static_order_witnesses"])==8
        for r in p["refresh_cases"]:
            assert r["oos_observations"]==120 and r["scheduled_targets"]==4
            assert r["actual_attempts"]==4*r["refresh_bars"]
            assert r["engine_summary"]["reconciliation"]["passes"]
            for ep in r["episodes"]:
                assert len(ep["attempts"])==r["refresh_bars"]
                assert all(a["decision"]<a["observation"] for a in ep["attempts"])
                assert ep["threshold_not_reached_censored"]==(ep["first_attempt_within_threshold"] is None)
        for w in p["static_order_witnesses"]:
            assert len(w["static_order"]["horizons"])==5
            assert w["one_bar_actual_gross"]<=w["static_order"]["horizons"][0]["relaxed_upper_gross"]+1e-6
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
