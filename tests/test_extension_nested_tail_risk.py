import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.forecast import historical_loss_tail
from quantai.portfolio.nested_tail_risk import (
    paired_terminal_losses,
    probability_sensitivity,
    run_nested_tail_study,
    scenario_tree_risk,
    time_consistency_counterexample,
    weighted_loss_tail,
)


def test_weighted_fractional_tail_and_zero_mass():
    d=weighted_loss_tail([0.,2.,10.,100.],[.5,.4,.1,0.],alpha=.8)
    assert d["signed_var"]==2.
    assert d["signed_es"]==pytest.approx((.1*10+.1*2)/.2)
    assert d["zero_probability_atoms"]==1
    for alpha in (.5,.75,.9):
        a=weighted_loss_tail([-.1,.1,.2,.3],[.25]*4,alpha=alpha)
        b=historical_loss_tail([.1,-.1,-.2,-.3],alpha)
        assert [a["signed_var"],a["signed_es"]]==pytest.approx(b)
    with pytest.raises(ValueError):
        weighted_loss_tail([1.,2.],[.2,.2],alpha=.9)


def test_exact_time_consistency_counterexample():
    r=time_consistency_counterexample()
    assert r["statewise_a_no_riskier"]
    assert r["a"]["static_terminal_es"]==10.
    assert r["b"]["static_terminal_es"]==6.
    assert r["a"]["nested_root_es"]==10.
    assert r["b"]["nested_root_es"]==11.
    assert r["nested_respects_statewise_order"]


def test_unequal_branch_reweight_same_measure_and_unsupported_empty():
    losses=np.array([0.,1.,2.,3.])
    states=np.array(["lower_first","lower_first","lower_first","upper_first"])
    e=scenario_tree_risk(losses,states,alpha=.5)
    assert e["static_terminal_es"]==pytest.approx(2.5)
    assert e["nested_root_es"]==pytest.approx((.25*3+.25*(2+.5*1)/1.5)/.5)
    r=probability_sensitivity(losses,states,alpha=.5)
    assert [x["mode"] for x in r]==["empirical","equal","tilt_lower_first_return"]
    matrices=[{b["state"]:b["conditional_signed_es"] for b in x["risk"]["branches"]} for x in r]
    assert matrices[0]==matrices[1]==matrices[2]
    q=probability_sensitivity([0.,1.],["lower_first","lower_first"],alpha=.5)
    assert q[1]["status"]=="unsupported_empty_branch" and q[2]["risk"] is None


def test_compounded_pairs_and_first_observation_state_causality():
    x=pd.DataFrame({"a":[-.1,.5,.2,-.2],"b":[-.1,.5,.2,-.2]})
    w=pd.Series({"a":.5,"b":.5})
    a,state=paired_terminal_losses(x,w,state_threshold=0.)
    assert a.tolist()==pytest.approx([-.35,.04])
    assert state.tolist()==["lower_first","upper_first"]
    y=x.copy()
    y.iloc[1]=-1.
    b,s=paired_terminal_losses(y,w,state_threshold=0.)
    np.testing.assert_array_equal(state,s)
    assert b[0]==1. and b[1]==pytest.approx(a[1])
    with pytest.raises(ValueError):
        paired_terminal_losses(x.iloc[:3],w,state_threshold=0.)


def test_actual_pinned_tree_grid_and_receipt():
    root=Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    d=run_nested_tail_study(root)
    assert len(d["panels"])==3
    count=0
    for panel in d["panels"]:
        assert panel["train_end"]<panel["heldout_start"]
        assert len(panel["rows"])==8
        for r in panel["rows"]:
            count+=1
            assert r["n_nonoverlapping_pairs"]==60
            assert len(r["root_probability_sensitivity"])==3
            for mode in r["root_probability_sensitivity"]:
                if mode["status"]=="computed":
                    v=mode["risk"]
                    assert v["n_terminal_atoms"]==60
                    assert abs(v["terminal_probability_sum"]-1)<1e-10
                    assert v["nested_root_es"]>=v["root_expected_conditional_es"]-1e-10
    assert count==24
    wire=json.dumps({k:v for k,v in d.items() if k!="receipt_sha256"},sort_keys=True,separators=(",",":"),allow_nan=False)
    assert hashlib.sha256(wire.encode()).hexdigest()==d["receipt_sha256"]
