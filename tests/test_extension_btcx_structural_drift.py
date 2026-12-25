import json

import numpy as np
import polars as pl
import pytest

from quantai.btcx.structural_drift import (
    audit_local_dataset,
    audit_parquet_graph,
    feature_shift,
    label_support,
    outcome_drift,
    topology_audit,
)


def test_label_bounds_and_difference_are_sharp():
    x=label_support([1,0,-1,-1])
    assert x["population_prevalence_bounds"]==[.25,.75]
    assert x["known_positive_fraction"]==.5
    assert label_support([])["known_coverage"] is None
    r=outcome_drift([1,0,-1,-1,0,0,-1,-1],[35]*4+[43]*4)
    assert r["post_minus_pre_known_positive_fraction"]==-.5
    assert r["post_minus_pre_population_prevalence_bounds"]==[-.75,.25]


def test_topology_strict_prior_vs_snapshot_and_isolates():
    t=[1,1,2,2,3]
    e=np.array([[0,1],[1,2],[3,1]],dtype=int)
    r=topology_audit(t,e)
    assert r["same_step"]==1 and r["forward"]==1 and r["backward"]==1
    assert r["strict_prior_arcs"]==2 and r["snapshot_arcs"]==4
    assert r["strict_prior_nonzero_nodes"]==2 and r["snapshot_nonzero_nodes"]==4
    assert r["per_step"][2]["snapshot_zero_share"]==1
    assert r["earlier_to_later_only"]


def test_feature_missingness_and_train_fixed_distribution():
    x=np.array([0,0,0,0,0,1,np.nan,np.inf])
    t=[1,1,34,34,35,43,43,43]
    r=feature_shift(x,t,null_mask=[False]*6+[True,False])
    assert r["post"]["js_divergence"]==pytest.approx(1)
    assert r["pre"]["js_divergence"]==0
    assert r["post"]["outside_train_range_fraction"]==1
    assert r["post"]["median_shift_in_train_iqr"] is None
    assert r["support"]["post"]["null"]==1 and r["support"]["post"]["infinite"]==1
    assert r["support"]["post"]["nan"]==0
    assert r["support"]["train"]["constant_finite"]


def test_shift_empty_reference_or_missing_heldout():
    a=feature_shift([np.nan,1,2],[1,35,43])
    assert a["train_bins"]==0 and a["post"] is None
    b=feature_shift([0,1,np.nan],[1,34,43])
    assert b["post"] is None and b["pre"] is None


def files(tmp_path):
    n=tmp_path/"elliptic_nodes.parquet"
    e=tmp_path/"elliptic_edges.parquet"
    pl.DataFrame({"tx_id":[11,22,33,44],"step":[1,35,43,43],"label":[1,0,-1,1],
                  "f0":[1.,0.,None,1.],"f1":[2.,2.,float("inf"),1.]}).write_parquet(n)
    pl.DataFrame({"src_tx":[11,33],"dst_tx":[22,44]}).write_parquet(e)
    return n,e


def test_parquet_read_only_schema_and_group_support(tmp_path):
    n,e=files(tmp_path)
    x=audit_parquet_graph(n,e,dataset="synthetic")
    assert x["graph_summary"]["nodes"]==4
    assert x["graph_summary"]["feature_count"]==2
    assert x["topology"]["strict_prior_arcs"]==1
    assert x["feature_groups"]["supplied_anonymous"]["windows"]["post"]["null"]==1
    assert x["feature_groups"]["supplied_anonymous"]["windows"]["post"]["infinite"]==1
    assert not x["source_group_mapping_supported"] and not x["decision_valid"]
    assert json.dumps(x,allow_nan=False)
    assert x["inputs"]==audit_parquet_graph(n,e)["inputs"]
    assert '"tx_id"' not in json.dumps(x)


def test_orphan_and_duplicate_edge_rejected(tmp_path):
    n,e=files(tmp_path)
    pl.DataFrame({"src_tx":[999],"dst_tx":[22]}).write_parquet(e)
    with pytest.raises(ValueError,match="orphan"):
        audit_parquet_graph(n,e)
    pl.DataFrame({"src_tx":[11,11],"dst_tx":[22,22]}).write_parquet(e)
    with pytest.raises(ValueError,match="duplicate directed edges"):
        audit_parquet_graph(n,e)


def test_no_download_for_missing_data(tmp_path):
    assert audit_local_dataset(tmp_path,"synthetic")["status"]=="unavailable"
