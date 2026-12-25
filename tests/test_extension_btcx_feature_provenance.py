import json
from dataclasses import replace

import numpy as np
import pandas as pd
import polars as pl
import pytest
from test_extension_btcx_campaign import graph

from quantai.btcx.feature_provenance import (
    VIEWS,
    feature_views,
    run_feature_provenance,
    verify_local_layout,
)


def test_local_layout_witness_matches_order_and_rejects_tampering(tmp_path):
    raw=tmp_path/"raw"
    raw.mkdir()
    pq=raw/"elliptic"/"parquet"
    pq.mkdir(parents=True)
    rows=np.arange(32*167,dtype=float).reshape(32,167)
    pd.DataFrame(rows).to_csv(raw/"elliptic_txs_features.csv",header=False,index=False)
    nodes=pd.DataFrame(rows,columns=["tx_id","step"]+[f"f{i}" for i in range(165)])
    pl.from_pandas(nodes).write_parquet(pq/"elliptic_nodes.parquet")
    x=verify_local_layout(tmp_path)
    assert x["mapping_supported"] and x["rows_checked"]==32
    assert x["expected_local_nonstep"]==93
    nodes["f0"],nodes["f1"]=nodes["f1"].copy(),nodes["f0"].copy()
    pl.from_pandas(nodes).write_parquet(pq/"elliptic_nodes.parquet")
    assert not verify_local_layout(tmp_path)["mapping_supported"]


def test_source_prefix_and_heuristic_distinction():
    g=graph()
    g=replace(g,features=np.zeros((g.n_nodes,165)),name="elliptic")
    a,meta=feature_views(g,local_mapping_supported=True)
    assert a["supplied_prefix"].shape[1]==93 and meta["tail_width"]==72
    b,m=feature_views(g,local_mapping_supported=False)
    assert b["supplied_prefix"].shape[1]==83 and not m["mapping_supported"]
    g.name="synthetic"
    _,m=feature_views(g,local_mapping_supported=True)
    assert not m["mapping_supported"]


def test_strict_degree_removes_same_step_while_snapshot_keeps_it():
    g=graph()
    g.edges=np.array([[0,1],[0,12],[1,13]],dtype=int)
    v,m=feature_views(g)
    assert v["strict_prior_degree"][0,0]==v["strict_prior_degree"][1,0]==0
    assert v["snapshot_causal_degree"][0,0]>0 and v["snapshot_causal_degree"][1,0]>0
    assert v["strict_prior_degree"][12,0]>0
    assert m["cross_step_arcs"]==2


def test_future_topology_changes_do_not_change_earlier_strict_degree():
    g=graph()
    v,_=feature_views(g)
    g.edges=np.vstack([g.edges,[[0,500],[1,501]]])
    w,_=feature_views(g)
    np.testing.assert_array_equal(v["strict_prior_degree"][g.step<=2],w["strict_prior_degree"][g.step<=2])


def test_campaign_same_samples_and_no_test_tuning():
    g=graph()
    a=run_feature_provenance(g,cap=12,seeds=[0,1])
    assert a["completed_pairs"]==8 and not a["decision_valid"]
    assert [r["view"] for r in a["records"][:4]]==list(VIEWS)
    assert len({r["sample_sha256"] for r in a["records"][:4]})==1
    assert all(r["view_metadata"]["mapping_supported"] is False for r in a["records"])
    text=json.dumps(a,allow_nan=False)
    assert '"tx_id"' not in text and '"predictions"' not in text
    g.labels=g.labels.copy()
    ix=g.step>=35
    g.labels[ix]=np.where(g.labels[ix]==-1,-1,1-g.labels[ix])
    b=run_feature_provenance(g,cap=12,seeds=[0,1])
    for x,y in zip(a["records"],b["records"]):
        assert x["threshold"]==y["threshold"]
        assert x["calibrator"]==y["calibrator"]


def test_invalid_budget_and_missing_layout(tmp_path):
    assert not verify_local_layout(tmp_path)["mapping_supported"]
    with pytest.raises(ValueError):
        run_feature_provenance(graph(),cap=101)
    with pytest.raises(ValueError):
        run_feature_provenance(graph(),seeds=[1])
