"""Generated and existing published synthetic prior-only sensitivity witnesses."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.covariance_sensitivity import (
    DEFAULT_WINDOWS,
    correlation_stress_matrix,
    covariance_window_review,
    rolling_covariance_reviews,
    target_distance,
)
from quantai.portfolio.cvar import shrunk_covariance


def covariance(values):
    return pd.DataFrame(values, index=["A","B"], columns=["A","B"], dtype=float)


def test_correlation_stress_analytic_and_preserved_marginal_variances():
    c = covariance([[4.,-1.],[-1.,9.]])
    stressed = correlation_stress_matrix(c, blend=.5)
    np.testing.assert_allclose(stressed, [[4.,2.5],[2.5,9.]])
    np.testing.assert_allclose(np.diag(stressed), np.diag(c))
    np.testing.assert_allclose(correlation_stress_matrix(c, blend=0), c)
    np.testing.assert_allclose(correlation_stress_matrix(c, blend=1), [[4.,6.],[6.,9.]])
    np.testing.assert_allclose(correlation_stress_matrix(c, blend=.5, volatility_multiplier=1.5),
                               stressed * 2.25)
    assert np.linalg.eigvalsh(stressed).min() >= 0


@pytest.mark.parametrize("kwargs", [{"blend":-1.}, {"blend":1.1}, {"blend":True},
                                    {"blend":.5,"volatility_multiplier":.9},
                                    {"blend":.5,"volatility_multiplier":np.inf}])
def test_invalid_correlation_stress_assumptions_rejected(kwargs):
    with pytest.raises(ValueError):
        correlation_stress_matrix(covariance([[4.,1.],[1.,9.]]), **kwargs)


def test_non_psd_stress_input_rejected_instead_of_clipped():
    with pytest.raises(ValueError, match="non-PSD"):
        correlation_stress_matrix(covariance([[1.,2.],[2.,1.]]), blend=.5)


def test_target_half_l1_label_alignment_and_overlap_are_not_turnover():
    a = pd.Series({"A":.7,"B":.3})
    b = pd.Series({"B":.6,"A":.4})
    r = target_distance(a,b)
    assert r["half_l1_target_distance"] == pytest.approx(.3)
    assert r["max_name_weight_change"] == pytest.approx(.3)
    assert r["weight_overlap"] == pytest.approx(.7)
    with pytest.raises(ValueError):
        target_distance(a,pd.Series({"A":1.}))


def example(n=22):
    rng = np.random.default_rng(971)
    idx = pd.date_range("2020-01-01", periods=n, tz="UTC")
    x = rng.normal(size=(n,3))
    x[:6] *= [.003,.04,.012]
    x[6:] *= [.04,.003,.01]
    returns = pd.DataFrame(x,index=idx,columns=["A","B","C"])
    observed = pd.Series(idx+pd.Timedelta(hours=10),index=idx)
    return returns, observed


def review(*, x=None, o=None, labels=None, windows=(6,9,12), reference=None, **changes):
    original, receipts = example()
    train = original.iloc[:12] if x is None else x
    observations = receipts.iloc[:12] if o is None else o
    return covariance_window_review(
        train, decision_at=original.index[12],
        expected_return_labels=original.index[:12] if labels is None else labels,
        return_observed_at=observations, bounds=(0.,.7), periods_per_year=252, base_currency="USD",
        windows=windows, reference_weights=reference, **changes,
    )


def test_same_common_decision_calendar_nested_fixed_windows_and_matrix_for_weight_effect():
    r = review()
    assert r["windows"] == (6,9,12)
    assert len(r["window_pairwise"]) == 3
    c = r["window_records"][12]["annual_covariance"]
    longest = r["window_records"][12]["target_weights"]
    for length, row in r["window_records"].items():
        assert row["training_observations"] == length
        assert row["training_end"] == r["training_end"]
        assert row["latest_return_observed_at"] < r["decision_at"]
        w = row["target_weights"]
        assert w.sum() == pytest.approx(1) and w.max() <= .7+1e-8
        assert row["target_risk_in_longest_reference_matrix"]["annual_variance"] == pytest.approx(w @ c @ w)
        own = row["annual_covariance"]
        assert row["target_risk_in_own_matrix"]["annual_variance"] == pytest.approx(w @ own @ w)
        assert row["target_change_vs_longest"]["half_l1_target_distance"] == pytest.approx(abs(w-longest).sum()/2)
    assert r["window_records"][6]["training_start"] > r["window_records"][9]["training_start"]
    assert r["window_records"][9]["training_start"] > r["window_records"][12]["training_start"]
    assert r["window_records"][6]["target_change_vs_longest"]["half_l1_target_distance"] > .05
    assert r["window_records"][12]["target_change_vs_longest"]["half_l1_target_distance"] == 0.


def test_reference_target_risk_is_recomputed_on_each_regime_and_stress_matrix():
    r = review()
    base = r["reference_risk"]["annual_volatility"]
    w = r["reference_weights"]
    states = r["regime_and_stress_records"]
    assert set(states) == {"sample_ddof1","ledoit_wolf","diagonal","eigenfloor","early_half_ledoit_wolf",
                           "late_half_ledoit_wolf","prior_tail_reweighted_ledoit_wolf",
                           "stipulated_correlation_blend","stipulated_joint_vol_correlation"}
    for row in states.values():
        c = row["annual_covariance"]
        assert row["fixed_reference_risk"]["annual_variance"] == pytest.approx(w @ c @ w)
        assert row["reference_volatility_multiple"] == pytest.approx(np.sqrt(w @ c @ w)/base)
        q = row["diagnostic_target_weights"]
        assert q is not None and q.max() <= .7+1e-8 and q.min() >= 0
        assert row["diagnostic_target_risk_in_own_matrix"]["annual_variance"] == pytest.approx(q @ c @ q)
    base_c = states["ledoit_wolf"]["annual_covariance"]
    correlate = states["stipulated_correlation_blend"]
    joint = states["stipulated_joint_vol_correlation"]
    np.testing.assert_allclose(np.diag(correlate["annual_covariance"]), np.diag(base_c))
    assert correlate["reference_volatility_multiple"] >= 1.
    assert joint["reference_volatility_multiple"] == pytest.approx(correlate["reference_volatility_multiple"] * 1.25)
    assert r["early_late_matrix_change"]["relative_frobenius_distance"] > .1


def test_disjoint_equal_halves_and_prior_tail_row_reweight_not_new_observations():
    x, _ = example()
    r = review()
    a = r["scenario_assumptions"]
    assert a["half_sample_observations_each"] == 6
    assert a["early_end"] < a["late_start"]
    assert a["omitted_middle_observations"] == 0
    assert a["duplicated_prior_rows_not_new_observations"] == math.ceil(.2*12)
    assert a["tail_reweighted_rows"] == 12+math.ceil(.2*12)
    original = x.iloc[:12]
    worst = original.mean(axis=1).sort_values(kind="stable").index[:3]
    duplicated = pd.concat([original,original.loc[worst]],ignore_index=True)
    expected = shrunk_covariance(duplicated)*252
    pd.testing.assert_frame_equal(r["regime_and_stress_records"]["prior_tail_reweighted_ledoit_wolf"]["annual_covariance"],
                                  expected)


def test_supplied_outside_box_reference_not_replaced_with_target():
    reference = pd.Series({"A":.8,"B":.1,"C":.1})
    r = review(reference=reference)
    assert r["reference_kind"] == "supplied_reference"
    assert not r["reference_box_feasible"]
    assert r["reference_box_violation"] == pytest.approx(.1)
    for row in r["regime_and_stress_records"].values():
        assert row["fixed_reference_risk"]["annual_variance"] == pytest.approx(reference @ row["annual_covariance"] @ reference)


def test_zero_covariance_not_invented_risk_or_relative_multiple():
    x, _ = example()
    r = review(x=x.iloc[:12]*0.)
    assert r["reference_risk"]["annual_variance"] == 0.
    for name, row in r["regime_and_stress_records"].items():
        assert row["fixed_reference_risk"]["annual_volatility"] == 0.,name
        assert row["reference_volatility_multiple"] is None
        assert row["matrix_change_vs_reference"]["relative_frobenius_distance"] is None
        assert row["conditioning"]["numerical_rank"] == 0
        assert row["diagnostic_target_change_vs_lw"]["half_l1_target_distance"] == 0.


@pytest.mark.parametrize("windows", [(6,6,12),(9,6,12),(3,4), (6,12,13),(6,True,12)])
def test_invalid_or_incomplete_frozen_window_grid_rejected(windows):
    with pytest.raises(ValueError):
        review(windows=windows)


def test_missing_training_label_and_late_observation_fail_closed():
    x, o = example()
    with pytest.raises(ValueError, match="at least"):
        review(x=x.iloc[:11],o=o.iloc[:11])
    with pytest.raises(ValueError, match="complete observation calendar"):
        review(labels=x.index[:12].shift(1,"D"))
    with pytest.raises(ValueError, match="strictly before"):
        review(o=o.iloc[:12]+pd.Timedelta(days=3))


def test_rolling_common_grid_future_perturbation_and_truncation_invariant():
    x, o = example()
    kwargs = dict(return_observed_at=o, expected_return_labels=x.index, bounds=(0.,.7),
                  periods_per_year=252, base_currency="USD", evaluation_start=x.index[12],
                  rebalance_every=5, windows=(6,9,12))
    first = rolling_covariance_reviews(x,**kwargs)
    later = x.copy()
    later.iloc[12:] *= 2
    second = rolling_covariance_reviews(later, **kwargs)
    assert len(first) == len(second) == 2
    truncated = rolling_covariance_reviews(x.iloc[:13],
        **(kwargs | {"return_observed_at":o.iloc[:13],"expected_return_labels":x.index[:13]}))
    for length in (6,9,12):
        a = first[0]["window_records"][length]
        b = second[0]["window_records"][length]
        c = truncated[0]["window_records"][length]
        pd.testing.assert_series_equal(a["target_weights"],b["target_weights"])
        pd.testing.assert_frame_equal(a["annual_covariance"],c["annual_covariance"])
    for name in first[0]["regime_and_stress_records"]:
        pd.testing.assert_frame_equal(first[0]["regime_and_stress_records"][name]["annual_covariance"],
                                      second[0]["regime_and_stress_records"][name]["annual_covariance"])
    assert not np.allclose(first[1]["window_records"][6]["annual_covariance"],
                           second[1]["window_records"][6]["annual_covariance"])


def test_pinned_synthetic_grid_and_receipt():
    from pathlib import Path

    from quantai.backtest.source_admission import content_sha256
    from scripts.audit_covariance_sensitivity import PROTOCOL, render_markdown, synthetic_demo

    root = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"
    r = synthetic_demo(root)
    assert tuple(r["protocol"]["windows"]) == DEFAULT_WINDOWS
    assert len(r["panels"]) == 3
    assert r["receipt_sha256"] == content_sha256({k:v for k,v in r.items() if k!="receipt_sha256"})
    for case in r["panels"]:
        assert len(case["decisions"]) == PROTOCOL["decision_count"]
        assert len(case["source"]["sha256"]) == 64
        for d in case["decisions"]:
            assert d["training_observations"] == 252
            assert pd.Timestamp(d["latest_return_observed_at"]) < pd.Timestamp(d["decision_at"])
            for pair in d["window_pairwise"]:
                assert 0 <= pair["half_l1_target_distance"] <= 1
            assert d["regime_and_stress_records"]["stipulated_joint_vol_correlation"]["reference_volatility_multiple"] >= 1.25
        assert case["descriptive_summary"]["window_half_l1"]["60/252"]["n"] == 4
    md = render_markdown(r)
    assert "no investment performance" in md and "60/252" in md and "stipulated_joint_vol_correlation" in md
