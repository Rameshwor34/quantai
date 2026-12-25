import json

import numpy as np
import pandas as pd
import pytest

from quantai.btcx.data import load_btcx_from_frames
from quantai.btcx.exploratory import (
    bounded_graph,
    graph_identity,
    imbalance_baselines,
    run_exploratory,
    select_development_threshold,
    temporal_sensitivity,
)
from quantai.btcx.models import train_and_score


def fixture_graph():
    n = 49 * 6
    tx = np.arange(n)
    step = np.repeat(np.arange(1, 50), 6)
    label = tx % 2
    nodes = pd.DataFrame({"tx_id": tx, "step": step, "label": label,
                          "f0": label + (tx % 7) * .01, "f1": step*.1})
    edges = pd.DataFrame({"src": tx[:-1], "dst": tx[1:]})
    return load_btcx_from_frames(nodes, edges, name="controlled")


def test_bound_replay_and_label_blind_edges():
    g = fixture_graph()
    a = bounded_graph(g, max_nodes_per_step=3)
    assert a.n_nodes == 147
    assert (np.bincount(a.step)[1:] == 3).all()
    g.labels = 1 - g.labels
    b = bounded_graph(g, max_nodes_per_step=3)
    np.testing.assert_array_equal(a.tx_id, b.tx_id)
    np.testing.assert_array_equal(a.edges, b.edges)
    assert graph_identity(a) != graph_identity(b)
    assert a.edges.max() < a.n_nodes


def test_threshold_selection_and_no_test_tuning():
    r = select_development_threshold([0, 0, 1, 1], [.1, .3, .4, .48])
    assert r["threshold"] == .4
    assert r["development_f1"] == 1
    with pytest.raises(ValueError):
        select_development_threshold([1, 1], [.3, .5])


def test_development_fit_ignores_future_labels():
    g = fixture_graph()
    idx, p = train_and_score("logistic", g, train_end=27, eval_start=28)
    assert g.step[idx].min() == 28
    g.labels = g.labels.copy()
    g.labels[g.step>=28] = 1-g.labels[g.step>=28]
    idx2, p2 = train_and_score("logistic", g, train_end=27, eval_start=28)
    np.testing.assert_array_equal(idx, idx2)
    np.testing.assert_allclose(p, p2)


def test_imbalance_baselines_and_whole_step_sensitivity():
    g = fixture_graph()
    x = imbalance_baselines(g, fit_end=27)
    assert x["fit_known_positive_fraction"] == .5
    assert x["train_prior"]["pr_auc_illicit"] == .5
    assert x["always_negative"]["f1_illicit"] == 0
    assert x["brier_train_prior"] == .25
    y = np.array([0, 1]*15)
    x = temporal_sensitivity(y, y.astype(float), np.repeat(np.arange(35,50), 2))
    assert x["descriptive_percentiles"] == [1.,1.,1.]
    assert x["regime_gap_descriptive_percentiles"] == [0.,0.,0.]
    assert x["post_minus_pre_f1"] == 0.
    assert all(v == 1. for v in x["leave_one_step_out"].values())


def test_resume_exact_manifest_partial_and_tamper(tmp_path):
    g = fixture_graph()
    path = tmp_path/"explore.json"
    kwargs = dict(models=["logistic", "gcn"], seeds=[0], max_nodes_per_step=6,
                  epochs=1, hidden=4, calibrate=True, checkpoint=path)
    a = run_exploratory(g, max_pairs=1, **kwargs)
    assert a["completed_pairs"] == 1 and not a["complete"]
    assert not a["h3"]["decision_valid"]
    b = run_exploratory(g, **kwargs)
    assert b["completed_pairs"] == 2 and b["new_pairs"] == 1 and b["complete"]
    assert b["records"]["logistic:0"] == a["records"]["logistic:0"]
    assert run_exploratory(g, **kwargs)["new_pairs"] == 0
    with pytest.raises(ValueError, match="manifest"):
        run_exploratory(g, **(kwargs | {"hidden": 5}))
    g.features = g.features.copy()
    g.features[0,0] += 1
    with pytest.raises(ValueError, match="manifest"):
        run_exploratory(g, **kwargs)
    g.features[0,0] -= 1
    obj = json.loads(path.read_text())
    obj["payload"]["records"]["logistic:0"]["threshold"] = .99
    path.write_text(json.dumps(obj))
    with pytest.raises(ValueError, match="integrity"):
        run_exploratory(g, **kwargs)


def test_invalid_exploratory_budget(tmp_path):
    with pytest.raises(ValueError):
        run_exploratory(fixture_graph(), models=["gcn"], seeds=[0], epochs=21,
                        checkpoint=tmp_path/"x")
