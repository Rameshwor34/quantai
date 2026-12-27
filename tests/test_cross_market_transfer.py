"""Q133 independent temporal, economic calendar and frozen-model witnesses."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.multicurrency.model import sha
from quantai.research.cross_market_transfer import (
    DESIGN,
    FEATURES,
    PINS,
    _admit_panel,
    _array_witness,
    _batch_digest,
    _calendar,
    _common_returns,
    _direction,
    _eval_block,
    _examples,
    _features,
    _fit,
    _fit_block,
    _measure,
    _paired,
    _portable_summary,
    _predict,
    _scaled,
    _t,
    _validate,
    audit,
)

ROOT = Path(__file__).resolve().parents[1]
PANELS = ROOT / "apps/web/public/data/returns"


@pytest.fixture(scope="module")
def panels():
    return {k: (PANELS / f"{k}.json").read_bytes() for k in PINS}


@pytest.fixture(scope="module")
def domains(panels):
    return {k: _admit_panel(raw, k) for k, raw in panels.items()}


@pytest.fixture(scope="module")
def batches(domains):
    return {k: _examples(k, x, _calendar())[0] for k, x in domains.items()}


@pytest.fixture(scope="module")
def result(panels):
    return audit(panels["equity_sectors"], panels["crypto_majors"])


def test_compound_crypto_weekend_on_same_economic_endpoint():
    common = pd.bdate_range("2024-04-05", "2024-04-08", tz="UTC")
    crypto = pd.DataFrame({"A": [0.5, 0.1, 0.2, -0.1]}, index=pd.date_range(common[0], common[-1], tz="UTC"))
    equity = pd.DataFrame({"B": [0.4, 0.05]}, index=common)
    x, counts = _common_returns(crypto, common, frequency="D")
    y, eq = _common_returns(equity, common, frequency="B")
    assert counts == (3,) and eq == (1,)
    assert x[0, 0] == pytest.approx(1.1 * 1.2 * 0.9 - 1)
    assert y[0, 0] == pytest.approx(0.05)
    assert x[0, 0] != crypto.A.iloc[-1]


def test_missing_native_weekend_and_missing_endpoint_fail_closed():
    common = pd.bdate_range("2024-04-05", "2024-04-09", tz="UTC")
    idx = pd.date_range(common[0], common[-1], tz="UTC")
    x = pd.DataFrame({"A": np.repeat(0.01, len(idx))}, index=idx)
    with pytest.raises(ValueError, match="incomplete native interval"):
        _common_returns(x.drop(idx[1]), common, frequency="D")
    with pytest.raises(ValueError, match="missing native common endpoint"):
        _common_returns(x.drop(common[1]), common, frequency="D")
    with pytest.raises(ValueError, match="common weekday"):
        _common_returns(x, common.delete(1), frequency="D")


def test_common_interval_and_explicit_causal_clocks(batches):
    e, c = batches["equity_sectors"], batches["crypto_majors"]
    assert e.issue.equals(c.issue)
    assert e.label_end.equals(c.label_end)
    assert (e.feature_observed < e.issue).all()
    assert (c.label_observed > c.label_end).all()
    pos = _calendar().get_indexer(c.issue)
    assert c.feature_end.equals(_calendar()[pos - 1])
    assert c.label_end.equals(_calendar()[pos + 1])


def test_current_and_future_native_returns_cannot_change_current_features(domains):
    native = domains["crypto_majors"]
    b, _ = _examples("crypto_majors", native, _calendar())
    t = pd.Timestamp("2025-01-08T00:00:00Z")
    i = b.issue.get_loc(t)
    changed = native.copy()
    changed.loc[changed.index >= t, :] = 0.23
    q, _ = _examples("crypto_majors", changed, _calendar())
    assert np.array_equal(b.x[: i + 1], q.x[: i + 1])
    assert not np.array_equal(b.y[i], q.y[i])
    assert not np.array_equal(b.x[i + 2], q.x[i + 2])


def test_feature_formula_independent_single_issue(domains):
    native = domains["equity_sectors"]
    b, _ = _examples("equity_sectors", native, _calendar())
    i = 40
    last = b.feature_end[i]
    # Equity has 1 return per weekday, so exact last 21 native labels.
    h = native.loc[:last].iloc[-21:, 0].to_numpy()
    expect = [h[-1], sum(h[-5:]) / 5, np.prod(1 + h) - 1, np.std(h, ddof=0), sum(h < 0) / 21]
    np.testing.assert_allclose(b.x[i, 0], expect, rtol=1e-12, atol=1e-12)


def test_purge_unresolved_source_and_target_calibration_at_freeze(batches):
    e, c = batches.values()
    src, sp = _fit_block(e, _t("source_fit_start"), _t("source_freeze"))
    cal, cp = _fit_block(c, _t("target_calibration_start"), _t("target_freeze"))
    assert sp == ["2025-06-30T00:00:00Z"]
    assert cp == ["2025-12-31T00:00:00Z"]
    assert src.label_observed.max() < _t("source_freeze")
    assert cal.label_observed.max() < _t("target_freeze")
    assert src.issue.max() < cal.issue.min()
    assert cal.issue.max() < _eval_block(c).issue.min()


def test_frozen_source_ridge_independent_augmented_least_squares(batches):
    src, _ = _fit_block(batches["equity_sectors"], _t("source_fit_start"), _t("source_freeze"))
    f = _fit(src, _t("source_freeze"))
    x = src.x.reshape(-1, len(FEATURES))
    y = src.y.ravel()
    z = (x - x.mean(axis=0)) / x.std(axis=0)
    # Independent augmented least squares solution minimizes mean MSE + lambda ||beta||².
    X = np.vstack([z, np.sqrt(len(y) * DESIGN["ridge_penalty_mean_squared_loss"]) * np.eye(len(FEATURES))])
    Y = np.concatenate([y - y.mean(), np.zeros(len(FEATURES))])
    expected = np.linalg.lstsq(X, Y, rcond=None)[0]
    np.testing.assert_allclose(f.slopes, expected, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(f.center, x.mean(axis=0), rtol=0, atol=0)
    np.testing.assert_allclose(f.scale, x.std(axis=0), rtol=0, atol=0)
    assert f.response_mean == pytest.approx(y.mean())
    assert f.training_sha256 == _batch_digest(src)
    assert f.normal_equation_residual < 1e-10


def test_target_outcome_mutation_cannot_change_any_evaluation_forecast(batches):
    e, c = batches.values()
    base = _direction(e, c)
    changed = c.y.copy()
    mask = (c.issue >= _t("target_freeze")) & (c.issue < _t("evaluation_end_exclusive"))
    changed[mask] = 0.17
    hostile = replace(c, y=changed)
    other = _direction(e, hostile)
    assert base["source_only_model"] == other["source_only_model"]
    assert base["target_only_model"] == other["target_only_model"]
    assert base["target_adaptation"] == other["target_adaptation"]
    assert base["evaluation_feature_support_sha256"] == other["evaluation_feature_support_sha256"]
    assert base["target_evaluation"]["batch_sha256"] != other["target_evaluation"]["batch_sha256"]
    assert all(
        base["metrics"][k]["prediction_sha256"] == other["metrics"][k]["prediction_sha256"]
        for k in base["metrics"]
    )
    assert (
        base["metrics"]["source_only_ridge_zero_shot"]["same_support"]
        != other["metrics"]["source_only_ridge_zero_shot"]["same_support"]
    )


def test_target_prior_calibration_labels_change_adaptation_not_zero_shot(batches):
    e, c = batches.values()
    base = _direction(e, c)
    y = c.y.copy()
    mask = (c.issue >= _t("target_calibration_start")) & (c.label_observed < _t("target_freeze"))
    y[mask] += 0.012
    other = _direction(e, replace(c, y=y))
    assert base["source_only_model"] == other["source_only_model"]
    assert (
        base["metrics"]["source_only_ridge_zero_shot"]["prediction_sha256"]
        == other["metrics"]["source_only_ridge_zero_shot"]["prediction_sha256"]
    )
    assert other["target_adaptation"]["offset_fraction"] == pytest.approx(
        base["target_adaptation"]["offset_fraction"] + 0.012
    )
    assert base["target_only_model"]["model_sha256"] != other["target_only_model"]["model_sha256"]


def test_source_future_labels_do_not_change_frozen_source_fit(batches):
    e, c = batches.values()
    base = _direction(e, c)
    y = e.y.copy()
    y[e.label_observed >= _t("source_freeze")] = 0.123
    other = _direction(replace(e, y=y), c)
    assert base["source_only_model"] == other["source_only_model"]
    assert base["metrics"]["source_only_ridge_zero_shot"] == other["metrics"]["source_only_ridge_zero_shot"]


def test_target_calibration_features_do_not_fit_source_scaler(batches):
    e, c = batches.values()
    base = _direction(e, c)
    x = c.x.copy()
    mask = (c.issue >= _t("target_calibration_start")) & (c.label_observed < _t("target_freeze"))
    x[mask] += 0.1
    other = _direction(e, replace(c, x=x))
    assert base["source_only_model"] == other["source_only_model"]
    assert base["metrics"]["source_only_ridge_zero_shot"] == other["metrics"]["source_only_ridge_zero_shot"]
    assert base["target_only_model"]["model_sha256"] != other["target_only_model"]["model_sha256"]


def test_noncausal_feature_label_and_model_freeze_refused(batches):
    e, c = batches.values()
    with pytest.raises(ValueError, match="chronology"):
        _validate(replace(e, feature_observed=e.issue))
    with pytest.raises(ValueError, match="chronology"):
        _validate(replace(e, label_observed=e.issue))
    with pytest.raises(ValueError, match="strictly available"):
        _fit(e, _t("source_freeze"))
    src, _ = _fit_block(e, _t("source_fit_start"), _t("source_freeze"))
    f = _fit(src, _t("source_freeze"))
    with pytest.raises(ValueError, match="without labels"):
        _predict(f, e)
    with pytest.raises(ValueError, match="before model freeze"):
        _predict(f, _features(e))
    with pytest.raises(ValueError, match="distinct"):
        _direction(e, e)


def test_degenerate_nonfinite_and_missing_eval_support_refused(batches):
    e, c = batches.values()
    fit, _ = _fit_block(e, _t("source_fit_start"), _t("source_freeze"))
    x = fit.x.copy()
    x[:, :, 0] = 0
    with pytest.raises(ValueError, match="degenerate"):
        _fit(replace(fit, x=x), _t("source_freeze"))
    y = e.y.copy()
    y[0, 0] = np.nan
    with pytest.raises(ValueError, match="invalid complete"):
        _validate(replace(e, y=y))
    from quantai.research.cross_market_transfer import _subset

    mask = np.ones(len(c.issue), dtype=bool)
    mask[c.issue.get_loc(pd.Timestamp("2026-01-06T00:00:00Z"))] = False
    with pytest.raises(ValueError, match="missing or unsettled"):
        _eval_block(_subset(c, mask))


def test_equal_issue_aggregate_and_paired_signed_loss():
    y = np.array([[0.01, 0.02], [0.03, -0.01]])
    a = np.zeros_like(y)
    b = np.array([[0.01, 0.01], [0.01, 0]])
    s = _measure(y, a)
    assert s["mean_squared_error_bp2"] == pytest.approx((10000 + 40000 + 90000 + 10000) / 4)
    assert s["mae_bp"] == pytest.approx(175)
    q = _paired(y, a, b)
    assert q["issues_a_higher_loss"] == 2
    assert q["mean_issue_paired_squared_loss_difference_bp2"] > 0


def test_fixed_both_directions_same_common_issue_support_and_receipts(result):
    e, c = result["directions"]
    assert e["source_domain"] == "equity_sectors" and c["source_domain"] == "crypto_majors"
    assert e["target_evaluation"]["issues"] == c["target_evaluation"]["issues"]
    assert e["target_evaluation"]["assets"] == 10 and c["target_evaluation"]["assets"] == 8
    assert e["target_evaluation"]["first_issue"] == c["target_evaluation"]["first_issue"]
    assert e["target_evaluation"]["last_issue"] == c["target_evaluation"]["last_issue"]
    assert (
        result["calendar_support"]["crypto_native_returns_compounded"]
        > result["calendar_support"]["equity_native_returns_compounded"]
    )
    assert result["actual_market_transfer_validated"] is False
    for d in result["directions"]:
        assert list(d["metrics"]) == DESIGN["models"]
        n = d["target_evaluation"]["issues"]
        for v in d["metrics"].values():
            assert v["same_support"]["issues"] == n
            assert sum(x["issues"] for x in v["by_interval_calendar_days"].values()) == n
        for s in d["paired_comparisons"].values():
            assert s["issues_a_lower_loss"] + s["issues_equal_loss"] + s["issues_a_higher_loss"] == n
            for partition in ("by_interval_calendar_days", "by_issue_month"):
                g = s[partition].values()
                assert sum(x["issues"] for x in g) == n
                assert sum(
                    x["mean_issue_paired_squared_loss_difference_bp2"] * x["issues"] for x in g
                ) / n == pytest.approx(s["mean_issue_paired_squared_loss_difference_bp2"])


def test_exact_published_byte_pin_refuses_changed_data(panels):
    with pytest.raises(ValueError, match="byte pin"):
        audit(panels["equity_sectors"] + b"\n", panels["crypto_majors"])
    with pytest.raises(ValueError, match="byte pin"):
        _admit_panel(panels["equity_sectors"], "crypto_majors")


def test_cli_json_and_markdown_byte_repeat(result):
    path = ROOT / "scripts/audit_cross_market_transfer.py"
    cmd = [sys.executable, str(path)]
    a = subprocess.run(cmd, check=True, capture_output=True).stdout
    b = subprocess.run(cmd, check=True, capture_output=True).stdout
    assert a == b
    assert json.loads(a) == result
    # Preserve exact self-verification in every runtime. The original
    # v1 digest remains an exact runtime fingerprint, not a portable pin.
    decoded = json.loads(a)
    runtime_receipt = decoded.pop("receipt_sha256")
    repro = decoded.pop("reproducibility")
    assert sha(decoded) == runtime_receipt
    witness = repro["portable_numeric_witness"]
    assert sha(witness) == repro["portable_numeric_witness_sha256"]
    assert witness["quantized_summary_sha256"] == sha(_portable_summary(decoded))
    assert repro["portable_numeric_witness_sha256"] == "1300d1c605d40c0f5dec53ffe0380ec52e843382ac4d5946cc6dcdf0dcd75e39"
    md = subprocess.run(cmd + ["--format", "markdown"], check=True, capture_output=True, text=True).stdout
    assert "synthetic" in md and "crypto_majors" in md and "source_only_ridge_zero_shot" in md


def test_prediction_only_block_has_no_outcome_array(batches):
    e, c = batches.values()
    fit, _ = _fit_block(e, _t("source_fit_start"), _t("source_freeze"))
    f = _fit(fit, _t("source_freeze"))
    target = _features(_eval_block(c))
    assert not hasattr(target, "y")
    a = _predict(f, target)
    assert a.shape == target.x.shape[:2]


def test_missing_prespecified_source_or_calibration_row_fails_closed(batches):
    from quantai.research.cross_market_transfer import _subset

    e, c = batches.values()
    for b, start, stop, day in [
        (e, _t("source_fit_start"), _t("source_freeze"), "2024-09-02"),
        (c, _t("target_calibration_start"), _t("target_freeze"), "2025-10-01"),
    ]:
        mask = np.ones(len(b.issue), dtype=bool)
        mask[b.issue.get_loc(pd.Timestamp(day, tz="UTC"))] = False
        with pytest.raises(ValueError, match="missing prescribed"):
            _fit_block(_subset(b, mask), start, stop)


def test_same_clock_label_is_not_prior_for_fitting(batches):
    src, _ = _fit_block(batches["equity_sectors"], _t("source_fit_start"), _t("source_freeze"))
    with pytest.raises(ValueError, match="strictly available"):
        _fit(src, src.label_observed[-1])


def test_negative_zero_shot_outcomes_are_retained_both_directions(result):
    expected = {"crypto_majors": (675.7081, 685.5318), "equity_sectors": (84.5093, 205.9458)}
    for d in result["directions"]:
        zero_rmse, transferred_rmse = expected[d["target_domain"]]
        assert d["metrics"]["zero_return"]["same_support"]["rmse_bp"] == pytest.approx(zero_rmse, abs=1e-3)
        assert d["metrics"]["source_only_ridge_zero_shot"]["same_support"]["rmse_bp"] == pytest.approx(
            transferred_rmse, abs=1e-3
        )
        baseline = d["metrics"]["zero_return"]["same_support"]["mean_squared_error_bp2"]
        transferred = d["metrics"]["source_only_ridge_zero_shot"]["same_support"]["mean_squared_error_bp2"]
        assert transferred > baseline
        assert (
            d["paired_comparisons"]["source_only_ridge_zero_shot__minus__zero_return"][
                "mean_issue_paired_squared_loss_difference_bp2"
            ]
            > 0
        )



def test_numeric_witness_ties_and_real_perturbation():
    assert _scaled(2.5e-8, 8) == _scaled(np.nextafter(2.5e-8, np.inf), 8) == 2
    assert _scaled(-2.5e-8, 8) == _scaled(np.nextafter(-2.5e-8, -np.inf), 8) == -2
    x = np.array([[0.01, -0.02], [0.03, 0.04]])
    assert _array_witness(x) == _array_witness(np.nextafter(x, np.inf))
    y = x.copy()
    y[0, 0] += 0.0000001
    assert _array_witness(x) != _array_witness(y)
    assert _array_witness(x) != _array_witness(x.reshape(4))


def test_quantized_witness_survives_sub_ulp_noise_without_hiding_meaningful_change(batches):
    source, target = batches.values()
    p, pp = {}, {}
    original = _direction(source, target, portable=p)
    # Many different stack-specific floating operations can perturb
    # binary results. All original exact hashes still bind raw values.
    noisy = replace(target, x=np.nextafter(target.x, np.inf), y=np.nextafter(target.y, np.inf))
    variant = _direction(source, noisy, portable=pp)
    assert original["target_calibration"]["batch_sha256"] != variant["target_calibration"]["batch_sha256"]
    assert p == pp
    assert sha(_portable_summary(original)) == sha(_portable_summary(variant))
    perturbed = noisy.x.copy()
    perturbed[-1, 0, 0] += 1e-5
    changed = {}
    _direction(source, replace(noisy, x=perturbed), portable=changed)
    assert changed["evaluation_features_scaled_sha256"] != p["evaluation_features_scaled_sha256"]
