import itertools
import json

import numpy as np
import pytest
from test_extension_btcx_campaign import graph

from quantai.btcx.baseline_comparison import (
    MODELS,
    drift_failure_diagnostics,
    ranking_budget_curve,
    run_baseline_comparison,
)
from quantai.btcx.policy_campaign import threshold_weights


def test_pooled_bounds_do_not_use_one_global_ranking():
    y=np.array([1,0,-1,1,0,-1])
    p=np.array([.95,.99,.01,.2,.1,.3])
    t=np.array([35,35,35,43,43,43])
    r=ranking_budget_curve(y,p,t,budgets=[1,2])
    pooled=r["rows"]["1"]["pooled"]
    assert pooled["expected_reviewed"]==2
    assert pooled["expected_known_positive"]==0
    assert pooled["expected_known_negative"]==1
    assert pooled["expected_unknown"]==1
    # Exact pooled label-assignment bounds, including positives not selected.
    w=np.array([0,1,0,0,0,1])
    values=[]
    for a,b in itertools.product([0,1],repeat=2):
        yy=np.array([1,0,a,1,0,b])
        tp=w[yy==1].sum()
        values.append((tp/2,tp/yy.sum()))
    assert pooled["assignment_bounds"]["expected_precision_upper"]==max(v[0] for v in values)
    assert pooled["assignment_bounds"]["expected_recall_upper"]==max(v[1] for v in values)
    assert r["rows"]["2"]["pooled"]["expected_known_positive"]==2


def test_budget_curve_ties_and_gate_capacity():
    y=[1,0,-1,1]
    p=[.5,.5,.5,.1]
    t=[35]*4
    raw=ranking_budget_curve(y,p,t,budgets=[1,2])
    gate=ranking_budget_curve(y,p,t,budgets=[1,2],threshold=.6)
    assert raw["rows"]["1"]["pooled"]["expected_known_positive"]==pytest.approx(1/3)
    assert raw["rows"]["2"]["pooled"]["expected_known_positive"]==pytest.approx(2/3)
    assert gate["rows"]["2"]["pooled"]["expected_reviewed"]==0
    assert gate["rows"]["2"]["pooled"]["assignment_bounds"]["expected_precision_lower"] is None


def test_drift_decomposition_identifies_rank_vs_gate():
    y=[1,0,-1,1,1,0]
    raw=[.9,.8,.1,.4,.3,.5]
    q=[.8,.7,.1,.4,.3,.5]
    t=[35,35,35,43,43,43]
    x=drift_failure_diagnostics(y,raw,q,t,threshold=.9,budget=1)
    pre,post=x["regimes"]["pre"],x["regimes"]["post"]
    assert pre["expected_known_positive_rank_budget_miss"]==0
    assert pre["expected_known_positive_extra_gate_miss"]==1
    assert post["expected_known_positive_rank_budget_miss"]==2
    assert post["expected_known_positive_extra_gate_miss"]==0
    for r in (pre,post):
        assert r["expected_known_positive_gated"]+r["expected_known_positive_rank_budget_miss"]+r["expected_known_positive_extra_gate_miss"]==pytest.approx(r["known_positive"])


def test_campaign_prespecified_models_no_test_tuning_and_aggregate():
    g=graph()
    a=run_baseline_comparison(g,cap=12,seeds=[0,1])
    assert a["completed_pairs"]==6 and not a["decision_valid"]
    assert [r["model"] for r in a["records"][:3]]==list(MODELS)
    assert len({r["sample_sha256"] for r in a["records"][:3]})==1
    assert a["sensitivity"]["logistic_unweighted"]["post:10:raw_curve"]["n"]==2
    assert {p["model"] for p in a["paired_model_deltas"]}==set(MODELS[1:])
    encoded=json.dumps(a,allow_nan=False)
    for k in ('"tx_id"','"features"','"predictions"'):
        assert k not in encoded
    g.labels=g.labels.copy()
    ix=g.step>=35
    g.labels[ix]=np.where(g.labels[ix]==-1,-1,1-g.labels[ix])
    b=run_baseline_comparison(g,cap=12,seeds=[0,1])
    for x,y in zip(a["records"],b["records"]):
        assert x["threshold"]==y["threshold"]
        assert x["calibrator"]==y["calibrator"]


def test_budget_monotonicity_under_ties():
    y=[1,0,-1,1,0,1]
    p=[.5,.5,.5,.3,.3,.1]
    t=[35]*6
    r=ranking_budget_curve(y,p,t,budgets=[1,2,5])
    expected=[r["rows"][str(k)]["pooled"]["expected_known_positive"] for k in [1,2,5]]
    assert expected==sorted(expected)
    assert sum(threshold_weights(p,threshold=.3,budget=6))==5


@pytest.mark.parametrize("fn",[
    lambda: ranking_budget_curve([1],[.5],[34]),
    lambda: ranking_budget_curve([1],[.5],[35],budgets=[2,1]),
    lambda: run_baseline_comparison(graph(),cap=101),
    lambda: run_baseline_comparison(graph(),seeds=[0]),
])
def test_invalid_configuration(fn):
    with pytest.raises(ValueError):
        fn()
