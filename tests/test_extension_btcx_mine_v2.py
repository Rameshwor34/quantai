import json

import numpy as np
import pandas as pd
import pytest

from quantai.btcx.data import load_btcx_from_frames
from quantai.btcx.diagnostics import feature_drift, probability_diagnostics, temporal_support
from quantai.btcx.protocol import evaluate_test_predictions
from quantai.mine.diagnostics import operating_cost_scenario, path_risk, sensitivity_sweep
from quantai.mine.simulator import simulate_miner


def graph():
    nodes = pd.DataFrame({"tx_id": [10, 20, 30, 40, 50, 60], "step": [1, 34, 35, 42, 43, 49],
                          "label": [1, -1, 0, 1, -1, 0], "f0": [0, 0, 0, 0, 1, 2],
                          "f1": [0, 2, 0, 2, 0, 2]})
    edges = pd.DataFrame({"a": [20, 10, 20, 50], "b": [10, 30, 20, 60]})
    return load_btcx_from_frames(nodes, edges, name="test")


def test_temporal_support_direction_and_missingness():
    x = temporal_support(graph())
    assert x["raw_backward"] == 1
    assert x["raw_forward"] == 2
    assert x["raw_self_loops"] == 1
    assert x["causal_backward"] == 0
    assert x["per_step"][33]["known_illicit_prevalence"] is None
    assert x["per_step"][1]["label_coverage"] is None
    assert sum(v["nodes"] for v in x["per_step"]) == 6


def test_feature_drift_constant_and_train_only_cuts():
    g = graph()
    x = feature_drift(g)
    a, b = x["rows"]
    assert a["feature"] == "f0"
    assert a["js_post_vs_train"] == pytest.approx(1.0)
    assert a["js_pre_vs_train"] == pytest.approx(0.0)
    assert b["js_post_vs_train"] == pytest.approx(0.0)
    assert a["post_outside_train_range"] == 1.0
    g.features = g.features.copy()
    g.features[-1, 1] = 20000
    y = feature_drift(g)
    assert next(r for r in y["rows"] if r["feature"] == "f1")["train_cuts"] == b["train_cuts"]
    json.dumps(y, allow_nan=False)


def test_probability_diagnostics_exact_and_sparse_bins():
    x = probability_diagnostics(np.array([0, 1]), np.array([0.2, 0.8]), bins=5)
    assert x["brier_score"] == pytest.approx(.04)
    assert x["ece"] == pytest.approx(.2)
    assert x["bins"][0]["observed_fraction"] is None
    assert x["observed_climatology_relative_skill"] == pytest.approx(.84)
    assert probability_diagnostics([1], [1.0])["observed_climatology_relative_skill"] is None


def test_evaluation_adds_diagnostics_without_changing_primary_metric():
    x = evaluate_test_predictions(graph(), np.array([2, 3, 5]), np.array([0.1, 0.8, 0.1]))
    assert x["pooled"]["f1_illicit"] == 1
    assert x["probability_diagnostics"]["pooled"]["n"] == 3
    assert x["probability_diagnostics"]["post_drift"]["n_positive"] == 0


def test_operating_cost_scenario_units_and_no_uptime():
    x = operating_cost_scenario(47400, 134.68e12, .06, uptime=.5, auxiliary_power_fraction=.2,
                                fixed_cost_usd_day=2)
    base = operating_cost_scenario(47400, 134.68e12, .06)
    assert x["kwh_day"] == pytest.approx(base["kwh_day"]*.6)
    assert x["revenue_usd_day"] == pytest.approx(base["revenue_usd_day"]*.5)
    assert x["margin_usd_day"] == pytest.approx(x["revenue_usd_day"]-x["power_cost_usd_day"]-2)
    z = operating_cost_scenario(47400, 134.68e12, .06, uptime=0, fixed_cost_usd_day=2)
    assert z["margin_usd_day"] == -2
    assert z["breakeven_tariff_usd_kwh"] is None


def test_path_risk_independent_paths_and_streak():
    x = path_risk(np.array([[-1, 1], [-1, 1], [1, 1]]))
    assert x["loss_fraction"]["mean"] == pytest.approx(1/3)
    assert x["loss_fraction"]["mc_standard_error"] == pytest.approx(1/3)
    assert x["first_loss_cdf"] == [.5, .5, .5]
    assert x["longest_loss_streak_months_quantiles"]["0.5"] == 1
    assert path_risk(np.ones((1, 1)))["any_loss"]["mc_standard_error"] is None
    y = simulate_miner(horizon_months=4, n_paths=8)
    assert y["path_risk"]["loss_fraction"]["mean"] == pytest.approx(y["loss_probability"])


def test_common_seed_sweep_replay_and_tariff_monotonicity():
    kwargs = dict(baseline={"n_paths": 30, "horizon_months": 5, "seed": 42},
                  variants={"higher_tariff": {"tariff": .12}, "identity": {"tariff": .06}})
    x = sensitivity_sweep(**kwargs)
    assert x == sensitivity_sweep(**kwargs)
    assert all(v == 0 for v in x["variants"]["identity"]["difference_vs_baseline"].values())
    assert x["variants"]["higher_tariff"]["difference_vs_baseline"]["loss_probability"] >= 0
    assert x["variants"]["higher_tariff"]["difference_vs_baseline"]["initial_margin_usd_day"] < 0


@pytest.mark.parametrize("fn", [
    lambda: probability_diagnostics([], []),
    lambda: probability_diagnostics([1], [1.1]),
    lambda: feature_drift(graph(), bins=True),
    lambda: path_risk(np.array([[np.nan]])),
    lambda: operating_cost_scenario(1, 1, .06, uptime=1.1),
    lambda: sensitivity_sweep(baseline={}, variants={"bad": {"seed": 4}}),
    lambda: sensitivity_sweep(baseline={"n_paths": 200000}, variants={"big": {"tariff": 2}}),
])
def test_diagnostics_invalid_input(fn):
    with pytest.raises(ValueError):
        fn()
