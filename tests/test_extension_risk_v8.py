import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.robust_allocation import (
    minimax_es_weights,
    paired_net_return_intervals,
    robust_plans,
    run_robust_allocation_study,
    scenario_es,
    support_diagnostics,
    training_scenarios,
)


def test_analytic_minimax_lp_and_exact_objective():
    a=pd.DataFrame({"a":[-.2]*4,"b":[0.]*4})
    b=pd.DataFrame({"a":[0.]*4,"b":[-.1]*4})
    w,d=minimax_es_weights({"a":a,"b":b},alpha=.95)
    assert w.tolist()==pytest.approx([1/3,2/3])
    assert d["independent_worst_es"]==pytest.approx(1/15)
    assert d["objective_signed_es"]==pytest.approx(1/15)
    assert max(d["max_residuals"].values())<1e-8
    classical,_=minimax_es_weights({"a":a},alpha=.95)
    assert classical.tolist()==pytest.approx([0,1])
    assert max(scenario_es(classical,{"a":a,"b":b},alpha=.95).values())==pytest.approx(.1)


def test_constraints_and_signed_gain_objective():
    x=pd.DataFrame({"a":[.1]*4,"b":[.2]*4})
    w,d=minimax_es_weights({"hist":x},alpha=.95,bounds=(.2,.8))
    assert w.tolist()==pytest.approx([.2,.8])
    assert d["objective_signed_es"]==pytest.approx(-.18)
    with pytest.raises(ValueError):
        minimax_es_weights({"hist":x},bounds=(0,.4))
    with pytest.raises(ValueError):
        minimax_es_weights({"hist":x,"other":x[["b","a"]]})


def test_joint_block_and_empirical_tail_reweight_are_training_rows_only():
    x=pd.DataFrame({"a":np.arange(10)/100,"b":np.arange(10)/50})
    a=training_scenarios(x,block_len=3,seed=3,stress_fraction=.2)
    b=training_scenarios(x,block_len=3,seed=3,stress_fraction=.2)
    for name,rows in a.items():
        pd.testing.assert_frame_equal(rows,b[name])
        assert np.allclose(rows.b,2*rows.a)
        assert set(map(tuple,rows.to_numpy())) <= set(map(tuple,x.to_numpy()))
    pd.testing.assert_frame_equal(a["empirical_stress_reweight"].tail(2).reset_index(drop=True),x.head(2))


def test_rolling_targets_precede_execution_and_support_breach():
    x=pd.DataFrame({"a":[.02,-.01,.01,-.8,.01,.03],"b":[-.01,.02,.01,-.8,.02,.03]},
                   index=pd.date_range("2020-01-01",periods=6))
    kwargs=dict(lookback=3,rebalance_every=2,bounds=(0.,1.),block_len=2)
    p,d=robust_plans(x,**kwargs)
    changed=x.copy()
    changed.iloc[3]=[-.9,-.95]
    q,_=robust_plans(changed,**kwargs)
    for m in p:
        pd.testing.assert_series_equal(p[m].targets.iloc[0],q[m].targets.iloc[0])
        assert p[m].audit.iloc[0].train_end==x.index[2]
        s=support_diagnostics(x,p[m])
        assert s["loss_above_training_max"]>=1
    assert all(row["worst_es_reduction"]>=-1e-6 for row in d)


def test_paired_uncertainty_identical_zero_and_mismatch():
    a=pd.Series(np.arange(25,dtype=float))
    q=paired_net_return_intervals(a,a,block_lengths=(5,10,20),draws=20)
    assert all(row["percentile_interval"]==[0.,0.] for row in q)
    with pytest.raises(ValueError,match="identical"):
        paired_net_return_intervals(a,a.iloc[1:])


def test_actual_three_pinned_panels_complete_frozen_matrix():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    report=run_robust_allocation_study(root)
    assert len(report["panels"])==3
    for panel in report["panels"]:
        assert len(panel["training_rebalances"])==4
        assert all(r["train_end"]<r["execution"] and r["worst_es_reduction"]>=-1e-6
                   for r in panel["training_rebalances"])
        assert len(panel["cost_scenarios"])==3
        for r in panel["cost_scenarios"]:
            assert all(v["n_observations"]==120 and v["evaluation_complete"] for v in r["policies"].values())
            assert [u["block_len"] for u in r["paired_uncertainty"]]==[5,10,20]
            assert all(u["n"]==120 for u in r["paired_uncertainty"])
        assert all(s["n"]==120 for s in panel["support"].values())
    wire=json.dumps({k:v for k,v in report.items() if k!="receipt_sha256"},
                    sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==report["receipt_sha256"]
