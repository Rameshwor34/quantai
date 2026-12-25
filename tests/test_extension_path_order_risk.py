import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
import pytest

from quantai.portfolio.path_order_risk import (
    evaluate_order_uncertainty,
    exact_order_bounds,
    order_risk_metrics,
    order_scenarios,
    run_path_order_study,
)


@pytest.mark.parametrize("r",[
    [-.2,.5,-.1,.1],
    [-.3,.2,-.2,.6,-.1],
    [.1,.2,0.],
    [-.1,-.2,-.3],
    [-1.,.9,-.1],
])
def test_exact_bound_matches_bruteforce_permutations(r):
    depths=[order_risk_metrics(np.array(p))["max_drawdown_depth"] for p in itertools.permutations(r)]
    bound=exact_order_bounds(np.array(r))
    assert bound["exact_maximum_possible_drawdown"]==pytest.approx(max(depths))
    assert bound["universal_lower_floor"]<=min(depths)+1e-12


def test_constructive_worst_and_all_permutations_preserve_marginals():
    r=np.array([-.2,.4,-.1,.05,-.3,.6,.1])
    a=order_scenarios(r,block_len=3,replicates=4,seed=42)
    b=order_scenarios(r,block_len=3,replicates=4,seed=42)
    assert len(a)==9
    for name,path in a.items():
        np.testing.assert_array_equal(np.sort(path),np.sort(r))
        np.testing.assert_array_equal(path,b[name])
    d=evaluate_order_uncertainty(r,block_len=3)
    assert d["constructive_equality_error"]==pytest.approx(0.)
    assert d["max_terminal_wealth_invariance_error"]<1e-10
    assert d["bounds"]["exact_maximum_possible_drawdown"]==pytest.approx(1-.8*.9*.7)


def test_threshold_censoring_runs_and_ruin():
    d=order_risk_metrics([-.5,1.,-.25,0.],thresholds=(.1,.4,.6))
    assert d["episodes"]==2 and d["recovered_episodes"]==1
    assert d["right_censored_underwater_episodes"]==1
    assert d["underwater_observations"]==3
    assert d["longest_underwater_run"]==2
    assert d["threshold_breaches"][0]["first_breach_observation"]==1
    assert d["threshold_breaches"][2]["right_censored_no_breach"]
    z=order_risk_metrics([.5,-1.,.9],thresholds=(.4,1.))
    assert z["ruined"] and z["terminal_nav"]==0.
    assert z["max_drawdown_depth"]==1.
    assert z["threshold_breaches"][1]["first_breach_observation"]==2
    assert z["right_censored_underwater_episodes"]==1


def test_invalid_path_and_protocol_rejected():
    for r in ([],[-1.01],[np.nan]):
        with pytest.raises(ValueError):
            order_risk_metrics(r)
    with pytest.raises(ValueError):
        order_scenarios([.1,.2],block_len=2)
    with pytest.raises(ValueError):
        order_risk_metrics([.1,.2],thresholds=(.4,.1))


def test_actual_pinned_allocation_paths_and_strict_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_path_order_study(root)
    assert len(d["panels"])==3
    for p in d["panels"]:
        assert len(p["policies"])==3
        assert len(p["paired_policy_descriptives"])==2
        for row in p["policies"]:
            assert row["n_heldout"]==120
            assert row["first_training_end"]<row["heldout_start"]
            assert row["scheduled_rebalances"]==4
            q=row["order_diagnostics"]
            assert len(q["scenarios"])==9
            assert abs(q["constructive_equality_error"])<1e-10
            assert q["max_terminal_wealth_invariance_error"]<1e-10
            assert q["observed_to_worst_depth_gap"]>=-1e-10
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
