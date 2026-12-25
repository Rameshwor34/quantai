"""BTC-X and MineAI extension milestones M19--M24; synthetic witnesses only."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from quantai.btcx.data import load_btcx_from_frames, node_feature_matrix, oriented_edges
from quantai.btcx.models import _causal_norm_adj
from quantai.btcx.protocol import _h3_test, binary_metrics, evaluate_test_predictions, run_btcx_benchmark
from quantai.mine.rigs import get_rig
from quantai.mine.simulator import miner_margin, revenue_per_ths_day, simulate_miner


def _nodes():
    return pd.DataFrame({"tx_id": [2, 0, 1, 3], "step": [1, 35, 43, 43],
                         "label": [0, 1, 0, -1], "f0": [1., 2., 3., 4.]})


def _graph(nodes=None, edges=None):
    if nodes is None:
        nodes = _nodes()
    if edges is None:
        edges = pd.DataFrame({"src_tx": [2, 0], "dst_tx": [0, 1]})
    return load_btcx_from_frames(nodes, edges, name="toy")


def test_m19_transaction_ids_are_not_row_positions():
    g = _graph()
    np.testing.assert_array_equal(g.edges, [[0, 1], [1, 2]])
    edge_float = pd.DataFrame({"src_tx": [0.0], "dst_tx": [2.0]})
    np.testing.assert_array_equal(_graph(edges=edge_float).edges, [[1, 0]])
    n = _nodes().assign(f1=100)
    g = _graph(nodes=n[["tx_id", "step", "label", "f1", "f0"]])
    np.testing.assert_array_equal(g.features[0], [1., 100.])


@pytest.mark.parametrize("channel,value", [("step", 50), ("step", 1.5), ("label", 2), ("f0", np.inf)])
def test_m19_rejects_invalid_graph_columns(channel, value):
    n = _nodes()
    n[channel] = n[channel].astype(float)
    n.loc[0, channel] = value
    with pytest.raises(ValueError):
        _graph(nodes=n)


def test_m19_rejects_unknown_endpoints_duplicate_ids_and_edges():
    n = _nodes()
    n.loc[0, "tx_id"] = n.loc[1, "tx_id"]
    with pytest.raises(ValueError, match="unique"):
        _graph(nodes=n)
    with pytest.raises(ValueError, match="known transaction ID"):
        _graph(edges=pd.DataFrame({"src_tx": [2], "dst_tx": [9]}))
    with pytest.raises(ValueError, match="duplicate"):
        _graph(edges=pd.DataFrame({"src_tx": [2, 2], "dst_tx": [0, 0]}))


def test_m20_future_topology_and_features_do_not_enter_earlier_messages():
    g = _graph()
    src, dst = oriented_edges(g)
    np.testing.assert_array_equal(node_feature_matrix(g)[:, -1], np.log1p([0, 1, 1, 0]).astype(np.float32))
    adj = _causal_norm_adj(src, dst, g.n_nodes, "gcn").to_dense().numpy()
    assert adj[0, 1] == 0 and adj[1, 2] == 0
    assert adj[1, 0] > 0 and adj[2, 1] > 0
    x = np.array([[1.], [2.], [3.], [4.]])
    x2 = x.copy()
    x2[2:] *= 1e6
    np.testing.assert_allclose((adj @ adj @ x)[:2], (adj @ adj @ x2)[:2])
    earlier_only = _graph(edges=pd.DataFrame({"src_tx": [2], "dst_tx": [0]}))
    np.testing.assert_array_equal(node_feature_matrix(g)[:2], node_feature_matrix(earlier_only)[:2])


def test_m20_same_step_reciprocals_are_not_double_counted():
    g = _graph(edges=pd.DataFrame({"src_tx": [1, 3], "dst_tx": [3, 1]}))
    src, dst = oriented_edges(g)
    assert set(zip(src.tolist(), dst.tolist(), strict=True)) == {(2, 3), (3, 2)}
    assert len(src) == 2


def test_m21_metrics_handle_ties_and_all_positive_ap():
    y = np.array([1, 0, 1, 0])
    p = np.array([0.6, 0.6, 0.6, 0.6])
    assert binary_metrics(y, p)["recall_at_top_k"] == pytest.approx(0.5)
    assert binary_metrics(y[::-1], p)["recall_at_top_k"] == pytest.approx(0.5)
    assert binary_metrics(np.ones(3), np.array([.1, .2, .3]))["pr_auc_illicit"] == pytest.approx(1)
    for labels, probs in [([1, -1], [.9, .1]), ([1, 0], [.9]), ([1, 0], [np.nan, .2]), ([1, 0], [1.1, .2])]:
        with pytest.raises(ValueError):
            binary_metrics(np.array(labels), np.array(probs))


def test_m21_rejects_unregistered_or_incomplete_prediction_sets_and_duplicate_seeds():
    g = _graph()
    for selection in ([1], [0, 1], [1, 3], [1, 1], [1, 4], [1.0, 2.0]):
        with pytest.raises(ValueError):
            evaluate_test_predictions(g, np.array(selection), np.full(len(selection), .5))
    assert evaluate_test_predictions(g, np.array([2, 1]), np.array([.1, .9]))["pooled"]["f1_illicit"] == 1
    with pytest.raises(ValueError, match="duplicate seeds"):
        run_btcx_benchmark(g, seeds=[1, 1])


def test_m21_h3_requires_full_families_and_five_paired_seeds():
    seeds = list(range(5))
    def values(v):
        return {s: {"post_drift": {"f1_illicit": v, "n": 20, "n_illicit": 2},
                    "pooled": {"f1_illicit": v, "n": 20, "n_illicit": 2}} for s in seeds}
    full = {m: values(.9) for m in ("gcn", "graphsage", "evolvegcn")}
    full.update({m: values(.1) for m in ("random_forest", "lightgbm")})
    assert _h3_test(full, seeds)["rejected"]
    assert not _h3_test(full, seeds[:2])["decision_valid"]
    full["gcn"][0]["post_drift"]["n_illicit"] = 0
    assert not _h3_test(full, seeds)["decision_valid"]
    del full["gcn"]
    assert not _h3_test(full, seeds)["rejected"]
    full["graphsage"][0]["post_drift"] = None
    assert not _h3_test(full, seeds)["decision_valid"]


@pytest.mark.parametrize("kwargs", [
    {"price": 0}, {"difficulty": np.nan}, {"tariff": -1}, {"pool_fee": 1.1},
    {"volatility": -1}, {"diff_shock_vol": np.inf}, {"horizon_months": 0}, {"n_paths": 1.5},
    {"n_paths": 2_000_001}, {"halving_diff_drop": -1}, {"seed": -1}, {"volatility": 1e308}, {"drift": 1e308},
])
def test_m22_bad_scenario_inputs_fail_before_simulation(kwargs):
    with pytest.raises(ValueError):
        simulate_miner(**kwargs)


def test_m22_zero_revenue_has_json_safe_undefined_ratio():
    m = miner_margin(100, 1000, .05, subsidy=0)
    assert m["breakeven_tariff"] == 0
    assert m["margin_at_breakeven_ratio"] is None
    json.dumps(m, allow_nan=False)
    with pytest.raises(ValueError):
        revenue_per_ths_day(100, 1000, fee_share=-.1)


def test_m23_custom_rig_quantities_are_consistent():
    for custom in ({"hashrate_ths": 100}, {"power_w": 3000}, {"efficiency_j_th": 10},
                   {"power_w": 3000, "efficiency_j_th": 20}):
        r = get_rig(custom)
        assert r["power_w"] == pytest.approx(r["hashrate_ths"] * r["efficiency_j_th"])
    with pytest.raises(ValueError, match="must equal"):
        get_rig({"hashrate_ths": 100, "power_w": 1500, "efficiency_j_th": 20})
    with pytest.raises(ValueError):
        get_rig({"efficiency_j_th": 0})


def test_m24_difficulty_is_lagged_and_halving_shock_is_fractional():
    # Two months, deterministic monthly log return 0.1. No difficulty trend or noise.
    a = simulate_miner(price=100, difficulty=1000, tariff=0, drift=.1, volatility=0,
                       n_paths=3, horizon_months=2, diff_price_beta=.5, diff_trend=0,
                       diff_shock_vol=0, halving_month=2, halving_diff_drop=-.2)
    expected_1 = miner_margin(100 * np.exp(.1), 1000, 0)["margin_usd_day"]
    expected_2 = miner_margin(100 * np.exp(.2), 1000 * np.exp(.05) * .8, 0,
                              subsidy=3.125 / 2)["margin_usd_day"]
    assert a["quantiles"]["p50"] == pytest.approx([expected_1, expected_2])
    assert a["assumptions"]["simulation_version"] == "lagged-difficulty-v2"
    assert a["prob_any_month_loss"] >= a["loss_probability"] >= a["prob_all_months_loss"]
    json.dumps(a, allow_nan=False)
