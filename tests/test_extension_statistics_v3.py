"""Synthetic witnesses for exploratory statistics; not market findings."""
import numpy as np
import pandas as pd
import pytest

from quantai.backtest.attribution import FACTORS, factor_regression
from quantai.validate.robustness import (
    contiguous_block_influence,
    holm_adjust,
    monte_carlo_tail_interval,
    paired_block_sensitivity,
    practical_equivalence,
)


def _returns():
    rng = np.random.default_rng(42)
    dates = pd.date_range("2020-01-01", periods=100)
    a = pd.Series(rng.normal(0.001, 0.01, size=100), index=dates)
    return a, a + 0.002


def test_m87_paired_block_sensitivity():
    a, b = _returns()
    result = paired_block_sensitivity(a, b, [8, 2, 5], n_boot=100)
    assert [r["block_len"] for r in result["rows"]] == [2, 5, 8]
    assert result["pair_count"] == 100
    assert result["all_negative_intervals"]
    assert result == paired_block_sensitivity(a, b, [8, 2, 5], n_boot=100)
    with pytest.raises(ValueError, match="indices"):
        paired_block_sensitivity(a, b.shift(freq="D"), [2], n_boot=50)


def test_m88_practical_equivalence_needs_margin():
    a, b = _returns()
    eq = practical_equivalence(a, a, margin=0.1, block_lengths=[2, 4], n_boot=100)
    assert eq["status"] == "inside_margin_all_lengths"
    different = practical_equivalence(a, b, margin=0.1, block_lengths=[2, 4], n_boot=100)
    assert different["status"] == "below_margin_all_lengths"
    with pytest.raises(ValueError):
        practical_equivalence(a, b, margin=0, block_lengths=[2])


def test_m89_holm_hand_calculation():
    p = pd.Series([0.03, 0.01, 0.04, 0.002], index=["a", "b", "c", "d"])
    result = holm_adjust(p)
    np.testing.assert_allclose(result, [0.06, 0.03, 0.06, 0.008])
    assert result.index.equals(p.index)
    with pytest.raises(ValueError):
        holm_adjust(np.array([-.02]))


def test_m90_finite_monte_carlo_interval():
    zero = monte_carlo_tail_interval(0, 99)
    assert zero["plus_one"] == 0.01
    assert zero["ci_low"] == 0
    assert zero["ci_high"] == pytest.approx(1 - 0.025 ** (1 / 99))
    mid = monte_carlo_tail_interval(50, 100)
    assert mid["ci_low"] < 0.5 < mid["ci_high"]
    end = monte_carlo_tail_interval(99, 99)
    assert end["ci_high"] == 1


def test_m91_contiguous_removal_concentration():
    a, b = _returns()
    a = a.copy()
    a.iloc[:20] += 1
    res = contiguous_block_influence(a, b, block_len=20)
    assert len(res["rows"]) == 5
    assert res["rows"][0]["start_label"].startswith("2020-01-01")
    assert res["rows"][0]["gap"] < 0
    assert res["sign_flip"]
    same = contiguous_block_influence(a, a, block_len=21)
    assert same["range"] == [0, 0]
    assert same["largest_absolute_change"] == 0


def test_m92_factor_regression_qr_rank_calendar():
    rng = np.random.default_rng(1337)
    idx = pd.date_range("2020-01-01", periods=200)
    factors = pd.DataFrame(rng.normal(0, 0.01, (200, 6)), columns=FACTORS, index=idx)
    beta = np.arange(6) * 0.1
    y = pd.Series(0.002 + factors.to_numpy() @ beta + rng.normal(0, 0.0001, 200), index=idx)
    report = factor_regression(y, factors, self_financing=True, lags=5)
    np.testing.assert_allclose(list(report["betas"].values()), beta, atol=.005)
    assert report["alpha_annual"] == pytest.approx(.504, abs=.01)
    assert report["design_rank"] == 7
    assert report["n_obs"] == 200
    missing = factors.copy()
    missing.iloc[10, 0] = np.nan
    assert factor_regression(y, missing, self_financing=True)["missing_rows_dropped"] == 1
    duplicated = factors.copy()
    duplicated[FACTORS[1]] = duplicated[FACTORS[0]]
    with pytest.raises(ValueError, match="rank-deficient"):
        factor_regression(y, duplicated, self_financing=True)
    with pytest.raises(ValueError, match="increasing"):
        factor_regression(y.iloc[::-1], factors, self_financing=True)
