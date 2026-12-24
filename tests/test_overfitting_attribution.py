"""PBO (CSCV) and factor attribution against cases with a known answer."""

from __future__ import annotations

import zipfile

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.attribution import FACTORS, break_even_cost_bps, factor_regression, read_french_daily
from quantai.validate.pbo import probability_of_backtest_overfitting

DAYS = pd.bdate_range("2018-01-01", periods=1600)


def _noise(seed: int, k: int = 40) -> pd.DataFrame:
    return pd.DataFrame(np.random.default_rng(seed).normal(0, 0.01, (len(DAYS), k)), index=DAYS)


def test_pbo_is_about_half_for_pure_noise():
    vals = [probability_of_backtest_overfitting(_noise(s), n_blocks=10).pbo for s in range(12)]
    assert 0.35 < np.mean(vals) < 0.65


def test_pbo_is_near_zero_for_one_genuinely_better_strategy():
    x = _noise(1)
    x[0] += 0.002
    res = probability_of_backtest_overfitting(x, n_blocks=10)
    assert res.pbo < 0.02 and res.mean_oos_sharpe > 0.1


def test_pbo_ignores_duplicate_configurations_and_rejects_bad_input():
    x = _noise(2, 10)
    dup = pd.concat([x, x.add_prefix("d")], axis=1)
    assert probability_of_backtest_overfitting(dup, 10) == probability_of_backtest_overfitting(x, 10)
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(x, 7)
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(x[[0]], 10)


def _factors() -> pd.DataFrame:
    f = pd.DataFrame(np.random.default_rng(3).normal(0, 0.008, (len(DAYS), 6)), index=DAYS, columns=FACTORS)
    return f.assign(RF=0.0001)


def test_regression_recovers_known_alpha_and_betas():
    f = _factors()
    y = 0.0004 + 0.0001 + 0.9 * f["Mkt-RF"] - 0.3 * f["Mom"] + np.random.default_rng(4).normal(0, 0.001, len(f))
    r = factor_regression(y, f, self_financing=False)
    assert r["alpha_annual"] == pytest.approx(0.0004 * 252, abs=0.02) and r["alpha_t"] > 5
    assert r["betas"]["Mkt-RF"] == pytest.approx(0.9, abs=0.02)
    assert r["betas"]["Mom"] == pytest.approx(-0.3, abs=0.02)


def test_pure_factor_exposure_has_no_alpha():
    f = _factors()
    y = f["Mkt-RF"] + np.random.default_rng(5).normal(0, 0.002, len(f))
    assert abs(factor_regression(y, f, self_financing=True)["alpha_t"]) < 3


def test_hac_errors_widen_under_autocorrelation():
    f = _factors()
    e = np.convolve(np.random.default_rng(6).normal(0, 0.002, len(f) + 9), np.ones(10) / 3, "valid")
    y = pd.Series(0.0003 + e, index=f.index)
    assert abs(factor_regression(y, f, self_financing=True, lags=10)["alpha_t"]) < abs(
        factor_regression(y, f, self_financing=True, lags=0)["alpha_t"])


def test_french_parser_handles_header_footer_and_missing_codes(tmp_path):
    p = tmp_path / "f.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("f.csv", "Some text\nMissing data are -99.99\n\n,Mkt-RF,Mom   \n20200102,  1.00, -0.50\n"
                            "20200103,-99.99,  0.25\n\nCopyright 2026\n")
    d = read_french_daily(p)
    assert list(d.columns) == ["Mkt-RF", "Mom"] and len(d) == 2
    assert d.iloc[0, 0] == pytest.approx(0.01) and np.isnan(d.iloc[1, 0])


def test_break_even_cost():
    g, t = pd.Series([0.001, 0.001]), pd.Series([0.5, 0.5])
    assert break_even_cost_bps(g, t) == pytest.approx(20.0)
    assert break_even_cost_bps(-g, t) is None
