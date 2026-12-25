import numpy as np
import pandas as pd
import pytest

from quantai.portfolio.forecast import (
    bootstrap_forecast_diagnostics,
    coverage_diagnostics,
    drawdown_episodes,
    forecast_diagnostics,
    historical_loss_tail,
    rolling_loss_forecasts,
)


def test_fractional_expected_shortfall_and_signed_gain():
    assert historical_loss_tail([1, 2, 3, 4], .75) == (-2, -1)
    assert historical_loss_tail([0, -1, -2, -3], .625) == pytest.approx((2, 8 / 3))
    assert historical_loss_tail([-.02, -.02, -.02], .99) == pytest.approx((.02, .02))


def test_rolling_forecasts_ignore_current_and_future_values():
    returns = pd.Series([0., -.1, -.2, -.3, -.4], index=pd.date_range("2020-01-01", periods=5))
    forecasts = rolling_loss_forecasts(returns, window=3, alpha=.5)
    assert forecasts["var"].tolist() == pytest.approx([.1, .2])
    assert forecasts["es"].tolist() == pytest.approx([1 / 6, 4 / 15])
    assert forecasts.iloc[0]["train_end"] == returns.index[2]
    mutated = returns.copy()
    mutated.iloc[3:] = -100
    changed = rolling_loss_forecasts(mutated, window=3, alpha=.5)
    assert changed.iloc[0]["var"] == forecasts.iloc[0]["var"]
    assert changed.iloc[0]["es"] == forecasts.iloc[0]["es"]
    assert changed.iloc[0]["loss"] != forecasts.iloc[0]["loss"]


def test_coverage_ties_and_transition_counts():
    f = pd.DataFrame({"var": 1., "es": 2., "loss": [0., 2., 3., 1., 0., 2.]})
    d = coverage_diagnostics(f, alpha=.75)
    assert d["strict_hits"] == 3
    assert d["ties"] == 1
    assert d["weak_rate"] == pytest.approx(4 / 6)
    assert d["transitions"] == {"n00": 1, "n01": 2, "n10": 1, "n11": 1}
    assert d["rate_after_hit"] == .5
    assert coverage_diagnostics(f.assign(loss=0), alpha=.75)["rate_after_hit"] is None


def test_pinball_and_expected_shortfall_identification_oracle():
    f = pd.DataFrame({"var": 1., "es": 2., "loss": [0., 1., 1., 2.]})
    d = forecast_diagnostics(f, alpha=.75)
    assert d["mean_pinball"] == .25
    assert d["mean_es_residual"] == 0.
    assert forecast_diagnostics(f.assign(es=3), alpha=.75)["mean_es_residual"] == 1.


def test_bootstrap_is_reproducible_and_constant_path_exact():
    f = pd.DataFrame({"var": 1., "es": 2., "loss": [2.] * 12})
    a = bootstrap_forecast_diagnostics(f, alpha=.5, block_len=3, n_boot=30, seed=10)
    b = bootstrap_forecast_diagnostics(f, alpha=.5, block_len=3, n_boot=30, seed=10)
    assert a == b
    assert a["intervals"] == {"strict_rate": [1., 1.], "mean_pinball": [.5, .5],
                              "mean_es_residual": [-1., -1.]}


def test_drawdown_initial_loss_recovery_and_censored_episode():
    r = pd.Series([-.5, 1., -.25, 0.], index=pd.date_range("2021-01-01", periods=4))
    e = drawdown_episodes(r)
    assert e["depth"].tolist() == pytest.approx([-.5, -.25])
    assert e["duration_observations"].tolist() == [2, 2]
    assert e["recovered"].tolist() == [True, False]
    assert pd.isna(e.iloc[0]["peak"])
    assert e.iloc[0]["recovery"] == r.index[1]
    assert pd.isna(e.iloc[1]["recovery"])


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_bad_data_are_not_silently_deleted(bad):
    r = pd.Series([0., 0., bad])
    with pytest.raises(ValueError):
        rolling_loss_forecasts(r, window=2)
    with pytest.raises(ValueError):
        historical_loss_tail(r)
    with pytest.raises(ValueError):
        drawdown_episodes(r)


def test_invalid_forecasts_and_windows_fail_closed():
    with pytest.raises(ValueError):
        rolling_loss_forecasts(pd.Series([0., 0.]), window=2)
    with pytest.raises(ValueError):
        coverage_diagnostics(pd.DataFrame({"var": [2.], "es": [1.], "loss": [2.]}), alpha=.9)
    with pytest.raises(ValueError):
        bootstrap_forecast_diagnostics(pd.DataFrame({"var": [2.], "es": [2.], "loss": [2.]}), alpha=.9)
    with pytest.raises(ValueError):
        drawdown_episodes(pd.Series([-1.1]))

def test_declared_forecast_confidence_cannot_be_relabelled():
    f = rolling_loss_forecasts(pd.Series([0., -.1, -.2]), window=2, alpha=.95)
    with pytest.raises(ValueError, match="confidence"):
        coverage_diagnostics(f, alpha=.9)
