import json
from dataclasses import replace

import numpy as np
import pytest

from quantai.btcx.controlled_drift import (
    MASKS,
    controlled_trial,
    generate_toy,
    latent_bound_witness,
    run_controlled_campaign,
    topology_leakage_witness,
)


def test_latent_pairs_share_draws_and_all_masks_agree():
    g1,y1=generate_toy(seed=1,signal="stable",mechanism="mcar")
    for mask in MASKS:
        g,y=generate_toy(seed=1,signal="stable",mechanism=mask)
        np.testing.assert_array_equal(y,y1)
        np.testing.assert_array_equal(g.features,g1.features)
        np.testing.assert_array_equal(g.labels[g.labels!=-1],y[g.labels!=-1])
    g2,y2=generate_toy(seed=1,signal="inverted",mechanism="mcar")
    np.testing.assert_array_equal(y1,y2)
    np.testing.assert_array_equal(g2.features[g2.step<43],g1.features[g1.step<43])
    assert not np.array_equal(g2.features[g2.step>=43],g1.features[g1.step>=43])


def test_label_dependent_mask_is_selective():
    g,y=generate_toy(seed=0,mechanism="label_dependent",nodes_per_step=100)
    assert np.mean(g.labels[y==1]!=-1)<np.mean(g.labels[y==0]!=-1)-.3
    m,y=generate_toy(seed=0,mechanism="mcar",nodes_per_step=100)
    assert abs(np.mean(m.labels[y==1]!=-1)-np.mean(m.labels[y==0]!=-1))<.1


def test_oracle_bounds_contain_weighted_latent_outcome():
    r=latent_bound_witness([1,-1,0,-1],[1,1,0,0],[.3,.8,.2,.7])
    assert r["actual_latent_expected_precision"]==pytest.approx(.55)
    assert r["actual_latent_expected_recall"]==pytest.approx(.55)
    assert r["precision_contained"] and r["recall_contained"]
    assert latent_bound_witness([0],[0],[0])["precision_contained"] is None
    with pytest.raises(ValueError):
        latent_bound_witness([1],[0],[1])


def test_oracle_is_not_used_for_fitting_or_tuning():
    g,y=generate_toy(seed=0,signal="weak",mechanism="score_dependent")
    a=controlled_trial(g,y)
    z=y.copy()
    m=g.step>=35
    z[m]=1-z[m]
    labels=g.labels.copy()
    labels[m & (labels!=-1)]=z[m & (labels!=-1)]
    b=controlled_trial(replace(g,labels=labels),z)
    assert a["calibrator"]==b["calibrator"]
    assert a["selected_threshold"]==b["selected_threshold"]
    assert a["bound_violations"]==b["bound_violations"]==0


def test_topology_witness_distinguishes_naive_leakage():
    w=topology_leakage_witness()
    assert w["earlier_causal_features_unchanged"]
    assert w["earlier_naive_degree_changed"]
    assert w["naive_degree_total_increase"]==2


def test_full_factorial_campaign_and_failure_accounting():
    a=run_controlled_campaign(seeds=[0,1],nodes_per_step=60,budget=10)
    assert a["completed_trials"]==18 and a["planned_trials"]==18
    assert a["bound_violations"]==0 and a["defined_bound_checks"]>1000
    assert set(a["sensitivity"])=={f"{s}:{m}" for s in ["stable","weak","inverted"] for m in MASKS}
    for record in a["records"]:
        for r in record["result"]["regimes"].values():
            assert r["latent_positive"]==pytest.approx(
                r["latent_rank_budget_miss"]+r["latent_extra_gate_miss"]+
                r["calibrated_gate"]["actual_latent_expected_true_positive"])
    text=json.dumps(a,allow_nan=False)
    assert '"tx_id"' not in text and '"features"' not in text and '"predictions"' not in text
    stable=a["sensitivity"]["stable:mcar"]["latent_rank_recall"]["mean"]
    inverted=a["sensitivity"]["inverted:mcar"]["latent_rank_recall"]["mean"]
    assert stable>inverted


@pytest.mark.parametrize("kwargs",[{"seeds":[1]},{"nodes_per_step":101},{"seeds":[0,0]},{"budget":0}])
def test_invalid_bounded_campaign(kwargs):
    with pytest.raises(ValueError):
        run_controlled_campaign(**kwargs)
