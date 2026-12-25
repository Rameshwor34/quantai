"""Regression witnesses for the second model-validation extension."""
import numpy as np
import pandas as pd
import pytest

from quantai.backtest.models import (
    compute_labels,
    cross_sectional_z,
    mask_to_rebalance,
    oof_to_scores_wide,
    run_ml_oof,
    scores_to_weights,
)
from quantai.validate.dsr import deflated_sharpe_ratio, expected_max_sharpe
from quantai.validate.purge import Fold, freeze_holdout, inner_purged_splits
from quantai.validate.regime import regime_report, volatility_regimes
from quantai.validate.trials import TrialLog


def test_m47_model_panel_admission():
    panel = pd.DataFrame({"a": [1., 2., 3.], "b": [2., 4., 6.]}, index=pd.date_range("2020-01-01", periods=3))
    with pytest.raises(ValueError, match="horizon"):
        compute_labels(panel, -1)
    with pytest.raises(ValueError, match="chronological"):
        compute_labels(panel.iloc[::-1])
    with pytest.raises(ValueError, match="positive"):
        compute_labels(panel * 0)
    with pytest.raises(ValueError, match="membership"):
        cross_sectional_z(panel, pd.DataFrame(True, index=panel.index[:-1], columns=panel.columns))
    assert compute_labels(panel).iloc[0]["a"] == 1


def test_m48_oof_integrity_and_rebalance():
    idx = pd.date_range("2020-01-01", periods=3)
    long = pd.DataFrame({"date": idx, "ticker": "a", "time_idx": [0, 1, 2]})
    fold = Fold(0, np.array([0, 1]), np.array([1, 2]), np.array([], dtype=int), np.array([], dtype=int))
    with pytest.raises(ValueError, match="overlapping"):
        run_ml_oof("ridge", long, [fold])
    scores = pd.DataFrame(1., index=idx, columns=["a"])
    with pytest.raises(ValueError, match="quantile"):
        scores_to_weights(scores, quantile=-1)
    assert mask_to_rebalance(scores, start_row=3).isna().all().all()
    oof = pd.DataFrame({"date": [idx[0], idx[0]], "ticker": ["a", "a"], "score": [1., 2.]})
    with pytest.raises(ValueError, match="duplicate"):
        oof_to_scores_wide(oof, scores)


def test_m49_outer_holdout_labels_never_touch_holdout():
    for h in (1, 5, 20):
        folds, holdout, _ = freeze_holdout(1000, label_horizon=h)
        assert max(f.test.max() for f in folds) + h < holdout[0]
        assert max(f.train.max() for f in folds) + h < holdout[0]
    with pytest.raises(ValueError, match="unique"):
        inner_purged_splits(np.array([0, 0, 1]))


def test_m50_pinned_trial_log_detects_truncation_and_refuses_tampering(tmp_path):
    log = TrialLog(tmp_path / "trials.jsonl")
    log.append({"a": 1}, {"sharpe_per_period": 0.1})
    tail = log.append({"a": 2}, {"sharpe_per_period": 0.2})
    lines = log.path.read_text().splitlines()
    log.path.write_text(lines[0] + "\n")
    assert log.verify()[0]
    assert not log.verify(expected_head=tail["hash"], expected_count=2)[0]
    log.path.write_text(lines[0].replace("0.1", "0.9") + "\n")
    assert not log.verify()[0]
    with pytest.raises(ValueError, match="invalid trial log"):
        log.append({"a": 3})
    with pytest.raises(ValueError, match="invalid trial log"):
        log.trial_srs()


def test_m51_regime_uses_full_market_history():
    dates = pd.date_range("2020-01-01", periods=80)
    market = pd.Series(np.sin(np.arange(80)), index=dates)
    strat = market.iloc[40:].copy()
    result = regime_report(strat, market, window=5, min_history=5)
    assert result["volatility"]["warmup_obs"] == 0
    with pytest.raises(ValueError, match="unique"):
        volatility_regimes(pd.concat([market, market.iloc[:1]]))


def test_m52_dsr_rejects_invalid_or_degenerate_evidence():
    r = np.arange(20, dtype=float) / 1000
    with pytest.raises(ValueError, match="positive integer"):
        expected_max_sharpe(.1, 0)
    assert np.isfinite(expected_max_sharpe(.1, 10**18))
    with pytest.raises(ValueError, match="finite vector"):
        deflated_sharpe_ratio(r, n_trials=2, trial_srs=[0.1, np.nan])
    with pytest.raises(ValueError, match="infinite"):
        deflated_sharpe_ratio(np.r_[r, np.inf])
    assert np.isnan(deflated_sharpe_ratio(np.ones(20)).dsr)
