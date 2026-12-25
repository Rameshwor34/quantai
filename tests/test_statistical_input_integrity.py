"""Regression witnesses for observation identity and invalid evidence."""

from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.attribution import break_even_cost_bps
from quantai.data.authenticity import check, compare_returns
from quantai.validate.bootstrap import block_bootstrap_ci, paired_block_bootstrap_gap
from quantai.validate.dm import diebold_mariano
from quantai.validate.pbo import probability_of_backtest_overfitting
from quantai.validate.spa import reality_check, spa_test


@pytest.fixture
def returns():
    rng = np.random.default_rng(7)
    return pd.Series(rng.normal(0.001, 0.01, 80), index=pd.date_range("2020-01-01", periods=80))


@pytest.mark.parametrize("comparison", [paired_block_bootstrap_gap, diebold_mariano, break_even_cost_bps])
def test_paired_methods_reject_shifted_observation_labels(returns, comparison):
    other = returns.copy()
    other.index += pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="identical ordered observation indices"):
        comparison(returns, other)


@pytest.mark.parametrize("comparison", [paired_block_bootstrap_gap, diebold_mariano, break_even_cost_bps])
def test_paired_methods_reject_unequal_lengths(returns, comparison):
    with pytest.raises(ValueError, match="equal lengths"):
        comparison(returns, returns.iloc[:-1])


@pytest.mark.parametrize("comparison", [paired_block_bootstrap_gap, diebold_mariano, break_even_cost_bps])
def test_paired_methods_reject_missing_observation(returns, comparison):
    other = returns.copy()
    other.iloc[4] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        comparison(returns, other)


@pytest.mark.parametrize("comparison", [spa_test, reality_check])
def test_benchmark_must_match_strategy_calendar(returns, comparison):
    matrix = pd.DataFrame({"first": returns, "second": returns * 0.5})
    other = returns.copy()
    other.index += pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="identical ordered observation indices"):
        comparison(matrix, other)
    with pytest.raises(ValueError, match="equal lengths"):
        comparison(matrix, np.array([0.0]))
    with pytest.raises(ValueError, match="unique and increasing"):
        comparison(matrix, returns.iloc[::-1])


@pytest.mark.parametrize("comparison", [spa_test, reality_check])
def test_strategy_matrix_requires_complete_unique_columns(returns, comparison):
    matrix = pd.DataFrame({"first": returns, "second": returns})
    matrix.iloc[5, 1] = np.inf
    with pytest.raises(ValueError, match="non-finite"):
        comparison(matrix, returns)
    matrix = pd.concat([returns.rename("same"), returns.rename("same")], axis=1)
    with pytest.raises(ValueError, match="unique"):
        comparison(matrix, returns)


@pytest.mark.parametrize("kwargs", [{"n_boot": 0}, {"block_len": 0}, {"block_len": 81}, {"block_len": 2.5}])
def test_bootstrap_configuration_is_rejected_before_resampling(returns, kwargs):
    for fn in (spa_test, reality_check, paired_block_bootstrap_gap):
        with pytest.raises(ValueError):
            fn(returns.to_frame(), returns, **kwargs) if fn in (spa_test, reality_check) else fn(returns, returns, **kwargs)
    with pytest.raises(ValueError):
        block_bootstrap_ci(returns, **kwargs)


def test_bootstrap_invalid_alpha_and_undefined_statistic(returns):
    with pytest.raises(ValueError, match="alpha"):
        paired_block_bootstrap_gap(returns, returns, alpha=1)
    with pytest.raises(ValueError, match="undefined for every draw"):
        block_bootstrap_ci(returns, lambda _: np.nan, n_boot=20)


def test_pbo_does_not_impute_missing_returns_or_accept_duplicate_dates(returns):
    frame = pd.DataFrame({"a": returns, "b": returns * 0.5})
    frame.iloc[8, 0] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        probability_of_backtest_overfitting(frame, 4)
    frame = pd.DataFrame({"a": returns, "b": returns * 0.5})
    index = frame.index.to_list()
    index[1] = index[0]
    frame.index = index
    with pytest.raises(ValueError, match="unique and increasing"):
        probability_of_backtest_overfitting(frame, 4)


def test_pbo_tie_break_is_original_order_not_out_of_sample_sort():
    # Configurations agree on the first two blocks (an exact IS tie);
    # their later returns order them oppositely under np.unique's full-sample sort.
    a = np.tile(np.array([-0.02, -0.01, 0.0, 0.01, 0.02]), 4)
    b = a.copy()
    a[10:] += 0.03
    b[10:] -= 0.03
    frame = pd.DataFrame({"first": a, "second": b})
    x = frame.to_numpy().reshape(4, 5, 2)
    oracle = []
    for pick in combinations(range(4), 2):
        complement = [i for i in range(4) if i not in pick]
        ins, oos = x[list(pick)].reshape(-1, 2), x[complement].reshape(-1, 2)
        a_sr = ins.mean(axis=0) / ins.std(axis=0, ddof=1)
        b_sr = oos.mean(axis=0) / oos.std(axis=0, ddof=1)
        winner = int(np.argmax(a_sr))
        oracle.append((b_sr < b_sr[winner]).sum() + 0.5 * ((b_sr == b_sr[winner]).sum() - 1) + 1 <= 1.5)
    res = probability_of_backtest_overfitting(frame, 4)
    assert res.n_splits == 6
    assert res.pbo == pytest.approx(np.mean(oracle))


def test_dm_invalid_parameters_and_tied_loss(returns):
    for kwargs in ({"h": 0}, {"h": 1.5}, {"power": 0}, {"power": np.inf}):
        with pytest.raises(ValueError):
            diebold_mariano(returns, returns, **kwargs)
    assert diebold_mariano(returns, returns).better == "tie"


def test_authenticity_does_not_serialize_or_pass_infinite_evidence():
    for value in (np.nan, np.inf, -np.inf):
        result = check("t", "dataset", "source", "score", value, 0.95, "test")
        assert result["status"] == "not run"
        assert result["value"] is None
    with pytest.raises(ValueError, match="threshold"):
        check("t", "dataset", "source", "score", 1.0, np.nan, "test")
    constant = pd.Series(1.0, index=pd.date_range("2020-01-01", periods=80))
    assert compare_returns(constant, constant) is None


def test_break_even_rejects_negative_turnover(returns):
    with pytest.raises(ValueError, match="nonnegative turnover"):
        break_even_cost_bps(returns, -returns.abs())
