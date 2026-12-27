"""Generated chart evidence; no model campaign, holdout opening or market data."""
from __future__ import annotations

import copy
import json

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.engine import run_backtest
from quantai.backtest.metrics import drawdown_series, equity_curve, max_drawdown, validated_nav_path
from quantai.chart_contract import CHART_SCHEMA, validate_gap_aware_chart
from quantai_api import store
from scripts import run_campaign as campaign


def test_missing_expected_label_stops_nav_and_drawdown_even_after_return_recovers():
    idx = pd.date_range("2020-01-01", periods=5)
    r = pd.Series([-.2, .5, -.1, .2], index=idx[[0, 1, 3, 4]])
    p = validated_nav_path(r, expected_index=idx)
    np.testing.assert_allclose(p["nav"].iloc[:2], [.8, 1.2])
    np.testing.assert_allclose(p["drawdown"].iloc[:2], [-.2, 0.])
    assert p["nav"].iloc[2:].isna().all() and p["drawdown"].iloc[2:].isna().all()
    assert p["status"].tolist() == ["validated", "validated", "missing_return", "prior_gap", "prior_gap"]
    pd.testing.assert_series_equal(equity_curve(r, expected_index=idx), p["nav"].rename(None))
    pd.testing.assert_series_equal(drawdown_series(r, expected_index=idx), p["drawdown"].rename(None))


@pytest.mark.parametrize("r,reason", [
    ([.1, np.nan, .2], "missing_return"),
    ([.1, np.inf, .2], "rejected_return"),
    ([.1, -1.01, .2], "rejected_return"),
    ([1e308, 1e308, .2], "numerical_range"),
])
def test_invalid_or_unrepresentable_return_stops_without_zero_fill(r, reason):
    p = validated_nav_path(r)
    assert p["status"].tolist() == ["validated", reason, "prior_gap"]
    assert p["nav"].iloc[1:].isna().all()


def test_valid_zero_nav_is_not_gap_but_subsequent_returns_are_withheld():
    p = validated_nav_path([.1, -1., .1])
    assert p["nav"].iloc[1] == 0.
    assert p["drawdown"].iloc[1] == -1.
    assert p["status"].tolist() == ["validated", "validated", "after_ruin"]
    assert np.isnan(p["nav"].iloc[2])


def test_complete_returns_drawdown_matches_legacy_metric_and_initial_peak():
    r = pd.Series([-.1, .15, -.2, .0, -.05])
    path = validated_nav_path(r)
    np.testing.assert_array_equal(path["nav"], (1 + r).cumprod())
    assert path["drawdown"].iloc[0] == pytest.approx(-.1)
    assert -path["drawdown"].min() == pytest.approx(max_drawdown(r))


def test_exact_false_support_preserves_distinction_from_observed_zero_return():
    r = pd.Series([0., 0., .2])
    p = validated_nav_path(r, support=pd.Series([True, False, True]))
    assert p["nav"].iloc[0] == 1
    assert p["status"].tolist() == ["validated", "unsupported_return", "prior_gap"]


@pytest.mark.parametrize("support", [pd.Series([1, 0]), pd.Series([True, None]),
                                     pd.Series([True, True], index=[1, 2])])
def test_invalid_support_does_not_get_coerced(support):
    with pytest.raises(ValueError, match="support requires"):
        validated_nav_path([0., .1], support=support)


def test_bad_calendar_labels_rejected():
    with pytest.raises(ValueError):
        validated_nav_path(pd.Series([.1, .2], index=[0, 2]), expected_index=pd.Index([0, 1]))
    with pytest.raises(ValueError):
        validated_nav_path(pd.Series([.1, .2], index=[0, 0]))


def generated_record(*, missing=True, prior_record=False):
    dates = pd.date_range("2020-01-01", periods=6)
    values = pd.DataFrame({"A": [0., -.10, .05, .01, .2, -.03],
                           "B": [0., .01, .01, .01, .02, .01]}, index=dates)
    if missing:
        values.loc[dates[3], "A"] = np.nan
        values.loc[dates[2], "B"] = np.nan  # unheld, but part of benchmark
    member = pd.DataFrame(True, index=dates, columns=values.columns)
    u = {"cols": list(values.columns), "rets": values, "member": member,
         "bench": values.where(member).mean(axis=1),
         "sigma": pd.DataFrame(.02, index=dates, columns=values.columns),
         "adv": pd.DataFrame(1e8, index=dates, columns=values.columns)}
    weights = pd.DataFrame({"A": [1., np.nan, np.nan, np.nan, np.nan, np.nan],
                            "B": [0., np.nan, np.nan, np.nan, np.nan, np.nan]}, index=dates)
    raw = run_backtest(weights, values, benchmark_returns=u["bench"], eval_start=dates[0])
    record = campaign._backtest(u, weights, dates, campaign.cost_models()[0], 252)
    # The campaign still stores the legacy results, but the chart will not
    # represent a held missing outcome or a renormalized benchmark as truth.
    assert record["metrics"] == raw.metrics
    pd.testing.assert_series_equal(record["net"], raw.net_returns)
    prep = {"market": "equities", "cfg": {"title": "Synthetic fixture"}, "ppy": 252,
            "eval_idx": dates, "universes": {"pit": u},
            "hold_dates": pd.date_range("2021-01-01", periods=2)}
    if prior_record:
        del record["strategy_chart_support"]
        del record["benchmark_chart_support"]
    results = {("buy_and_hold", "pit", "pwf", 0, 42): record}
    lad = {"buy_and_hold": {"42": {"cells": [], "decomposition": {}, "path": []}}}
    return campaign.build_run_record(prep, results, lad, "buy_and_hold", "pwf", 0, 42, "fixture"), raw


def test_export_does_not_hide_engine_imputed_held_return_or_partial_benchmark():
    obj, raw = generated_record()
    assert raw.missing_held_by_date.tolist() == [0, 0, 0, 1, 0, 0]
    assert raw.metrics["missing_held_asset_observations"] == 1
    assert obj["chart_path"]["schema"] == CHART_SCHEMA
    assert obj["equity"]["dates"] == obj["drawdown"]["dates"]
    assert len(obj["equity"]["dates"]) == obj["meta"]["n_days"] == 6
    assert obj["equity"]["net"][:3] == pytest.approx([1., .9, .945])
    assert obj["drawdown"]["net"][:3] == pytest.approx([0., -.1, -.055])
    assert obj["equity"]["net"][3:] == [None]*3
    assert obj["drawdown"]["net"][3:] == [None]*3
    assert obj["equity"]["benchmark"][2:] == [None]*4
    assert obj["chart_path"]["status"]["net"] == ["validated"]*3 + ["unsupported_return"] + ["prior_gap"]*2
    assert obj["chart_path"]["status"]["benchmark"] == ["validated"]*2 + ["unsupported_return"] + ["prior_gap"]*3
    assert obj["chart_path"]["validated_net_max_drawdown"] is None
    validate_gap_aware_chart(json.loads(json.dumps(obj, allow_nan=False)))
    store._validate_run_evidence({}, obj)


def test_full_export_validated_drawdown_is_reconciled_with_metric():
    obj, _ = generated_record(missing=False)
    assert obj["chart_path"]["validated_net_max_drawdown"] == pytest.approx(obj["metrics"]["max_drawdown"])
    assert len(obj["equity"]["dates"]) == 6
    assert obj["chart_path"]["status"]["net"] == ["validated"]*6
    store._validate_run_evidence({}, obj)


@pytest.mark.parametrize("tamper", [
    lambda x: x["drawdown"]["net"].__setitem__(3, 0.),
    lambda x: x["drawdown"]["net"].__setitem__(1, 0.),
    lambda x: x["equity"]["net"].__setitem__(4, 1.),
    lambda x: x["chart_path"]["status"]["net"].__setitem__(4, "validated"),
    lambda x: x["chart_path"].__setitem__("validated_net_max_drawdown", .1),
    lambda x: x["meta"].__setitem__("n_days", 7),
    lambda x: x["drawdown"]["dates"].__setitem__(1, "2021-03-02"),
    lambda x: x["equity"]["net"].__setitem__(0, True),
    lambda x: x["chart_path"]["status"]["net"].__setitem__(0, "prior_gap"),
])
def test_api_and_chart_contract_reject_forged_path(tamper):
    obj, _ = generated_record()
    x = copy.deepcopy(obj)
    tamper(x)
    with pytest.raises(ValueError):
        validate_gap_aware_chart(x)
    with pytest.raises(store.StoreDataError):
        store._validate_run_evidence({}, x)


def test_browser_runtime_accepts_only_matching_python_paths(tmp_path):
    import shutil
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    web = root / "apps" / "web"
    if not shutil.which("node") or not (web / "node_modules" / "typescript").is_dir():
        pytest.skip("Node and locked TypeScript dependencies required for runtime parity")
    cases = [generated_record(missing=m)[0] for m in (True, False)]
    for row in cases:
        row["dsr"] = {}
        row["ladder"].update(cells=[{"sharpe": 0.}], path=[{"sharpe": 0.}],
                             decomposition={"shapley": {"split": 0., "universe": 0., "costs": 0.}})
    filename = tmp_path / "fictional_paths.json"
    filename.write_text(json.dumps(cases, allow_nan=False))
    result = subprocess.run(["node", str(web / "tests" / "gap-aware-chart.cjs"), str(filename)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr

def test_complete_chart_cannot_disagree_with_reported_metric():
    obj, _ = generated_record(missing=False)
    obj["metrics"]["max_drawdown"] = .9
    with pytest.raises(ValueError, match="run metric"):
        validate_gap_aware_chart(obj)


def test_underflow_is_not_mislabeled_as_known_total_loss():
    p = validated_nav_path([-0.9999999999999999] * 30)
    assert "numerical_range" in p["status"].tolist()
    assert (p["nav"].dropna() > 0).all()
    assert "after_ruin" not in p["status"].tolist()

def test_public_catalogue_validator_applies_new_chart_contract_without_rewriting_snapshot():
    from scripts import verify_public_artifacts as verifier

    payloads, _ = verifier.inventory(verifier.ROOT)
    original = payloads["index.json"]["runs"][0]
    obj, _ = generated_record(missing=False)
    obj.update(run_id=original["run_id"], config=original["config"])
    for name in verifier.METRIC_FIELDS:
        original[name] = obj["metrics"][name]
    payloads[f"runs/{original['run_id']}.json"] = obj
    assert verifier.check_catalogue(payloads)["runs"] == 288
    obj["drawdown"]["net"][1] = 0.
    with pytest.raises(ValueError, match="drawdown"):
        verifier.check_catalogue(payloads)

def test_historical_in_memory_record_without_support_cannot_invent_validated_nav():
    obj, _ = generated_record(missing=False, prior_record=True)
    for key in ("net", "gross", "benchmark"):
        assert all(v is None for v in obj["equity"][key])
        assert obj["chart_path"]["status"][key] == ["unsupported_return"] + ["prior_gap"]*5
    assert obj["chart_path"]["validated_net_max_drawdown"] is None
