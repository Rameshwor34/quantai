import json

import numpy as np
import pandas as pd
import pytest

from quantai.btcx.data import load_btcx_from_frames
from quantai.btcx.exploratory import bounded_graph
from quantai.btcx.policy_campaign import (
    heldout_policy_comparison,
    run_policy_campaign,
    sample_support,
    select_budget_threshold,
    threshold_weights,
)


def graph():
    n=49*12
    tx=np.arange(n)
    step=np.repeat(np.arange(1,50),12)
    label=np.tile([0,1,-1]*4,49)
    nodes=pd.DataFrame({"tx_id":tx,"step":step,"label":label,
                        "f0":np.where(label==1,.8,.2)+tx%7*.01,"f1":step*.01})
    edges=pd.DataFrame({"src":tx[:-1],"dst":tx[1:]})
    return load_btcx_from_frames(nodes,edges,name="controlled")


def test_sample_inclusion_replay_and_support():
    g=graph()
    a=bounded_graph(g,max_nodes_per_step=6,seed=2)
    b=bounded_graph(g,max_nodes_per_step=6,seed=2)
    np.testing.assert_array_equal(a.tx_id,b.tx_id)
    r=sample_support(g,a)
    assert all(x["inclusion_probability"]==.5 for x in r["rows"])
    assert all(sum(x["sample_support"].values())==6 for x in r["rows"])
    assert r["induced_edges"]==a.n_edges
    assert r["edge_retention_fraction"]<1


def test_threshold_cap_and_no_fill_below():
    np.testing.assert_allclose(threshold_weights([.8,.6,.6,.2],threshold=.6,budget=2),[1,.5,.5,0])
    np.testing.assert_allclose(threshold_weights([.8,.6,.6,.2],threshold=.7,budget=3),[1,0,0,0])
    with pytest.raises(ValueError):
        threshold_weights([.5],threshold=2,budget=1)


def test_threshold_selection_is_dev_only_and_unknowns_compete():
    y=np.array([1,0,-1]*10)
    p=np.tile([.8,.4,.9],10)
    t=np.repeat(np.arange(28,33),6)
    x=select_budget_threshold(y,p,t,budget=3)
    assert x["known_positive"]==10 and x["unknown"]==10
    assert x["development_expected_reviews"]<=15
    with pytest.raises(ValueError,match="steps"):
        select_budget_threshold(y,p,np.full(len(t),35),budget=3)
    with pytest.raises(ValueError,match="support"):
        select_budget_threshold(np.zeros(len(t)),p,t,budget=3)


def test_step_matched_calibration_delta_and_missing_steps():
    y=[0,1,-1,0,1,-1]
    a=[.2,.8,.9,.3,.7,.9]
    b=[.1,.9,.95,.1,.9,.95]
    t=[35,35,35,43,43,43]
    r=heldout_policy_comparison(y,a,b,t,threshold=.94,budget=2)
    assert r["regimes"]["pre"]["macro_brier_delta"]<0
    assert r["regimes"]["post"]["macro_brier_delta"]<0
    assert r["regimes"]["pre"]["supported_steps"]==1
    assert r["rows"][1]["brier_delta"] is None
    assert r["regimes"]["pre"]["calibrated_threshold_queue"]["expected_reviewed"]==1
    assert r["regimes"]["pre"]["calibrated_threshold_queue"]["expected_unknown"]==1


def test_campaign_all_seeds_aggregate_and_test_label_invariance():
    g=graph()
    a=run_policy_campaign(g,max_nodes_per_step=12,budget=2,seeds=[0,1])
    assert a["completed_seeds"]==2 and not a["decision_valid"]
    assert [r["seed"] for r in a["records"]]==[0,1]
    assert a["sensitivity"]["post_macro_brier_delta"]["n"]==2
    encoded=json.dumps(a,allow_nan=False)
    for forbidden in ('"tx_id"','"features"','"scores"','"edges"'):
        assert forbidden not in encoded
    g.labels=g.labels.copy()
    mask=g.step>=35
    g.labels[mask]=np.where(g.labels[mask]==-1,-1,1-g.labels[mask])
    b=run_policy_campaign(g,max_nodes_per_step=12,budget=2,seeds=[0,1])
    assert a["graph_sha256"]!=b["graph_sha256"]
    assert a["fingerprints"]==b["fingerprints"]
    for x,y in zip(a["records"],b["records"]):
        assert x["threshold"]==y["threshold"]
        assert x["calibrator"]==y["calibrator"]


def test_campaign_rejects_large_sample_or_seed_cherry_pick():
    g=graph()
    with pytest.raises(ValueError):
        run_policy_campaign(g,max_nodes_per_step=101)
    with pytest.raises(ValueError):
        run_policy_campaign(g,seeds=[3])
    with pytest.raises(ValueError):
        run_policy_campaign(g,seeds=[0,0])
