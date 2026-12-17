"""Validation toolkit: purge/embargo splitters, DSR, SPA, DM, bootstrap, trial log."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.validate.bootstrap import mean_ci, paired_block_bootstrap_gap
from quantai.validate.dm import diebold_mariano
from quantai.validate.dsr import deflated_sharpe_ratio, expected_max_sharpe, probabilistic_sharpe_ratio
from quantai.validate.purge import PurgedWalkForward, RandomKFoldSplitter, freeze_holdout, inner_purged_splits
from quantai.validate.spa import spa_test
from quantai.validate.trials import TrialLog

# ---------------------------------------------------------------------------
# Purge + embargo
# ---------------------------------------------------------------------------

def test_purged_walk_forward_purges_overlapping_labels():
    n, h, n_folds = 1000, 5, 4
    splitter = PurgedWalkForward(n_folds=n_folds, embargo_frac=0.01, label_horizon=h, min_train_frac=0.3)
    folds = splitter.split(n)
    assert len(folds) == n_folds
    prev_end = 0
    for k, f in enumerate(folds):
        assert len(f.train) > 0 and len(f.test) > 0
        assert len(np.intersect1d(f.train, f.test)) == 0
        assert f.test[0] > prev_end  # expanding, strictly forward test blocks
        # no training label window may reach the test window
        assert int(f.train.max()) + h < int(f.test.min())
        # every purged sample is exactly the boundary set: t + h >= test start
        assert np.array_equal(np.sort(f.purged), np.arange(f.test[0] - h, f.test[0]))
        # embargo: the e samples after earlier test blocks are excluded from train
        assert len(np.intersect1d(f.train, f.embargoed)) == 0
        if k >= 2:
            assert len(f.embargoed) > 0
        prev_end = int(f.test.max())
    assert int(folds[-1].test.max()) == n - 1


def test_embargo_uses_one_percent_of_t_after_previous_test_block():
    n = 2000
    splitter = PurgedWalkForward(n_folds=4, embargo_frac=0.01, label_horizon=5, min_train_frac=0.5)
    folds = splitter.split(n)
    e = splitter.embargo_size(n)
    assert e == 20  # 1% of 2000
    for k in range(1, len(folds)):
        parts = []
        for j in range(k):
            end = int(folds[j].test.max()) + 1
            parts.append(np.arange(end, min(end + e, int(folds[k].test.min()))))
        expected = np.unique(np.concatenate(parts)) if parts else np.array([], dtype=int)
        assert np.array_equal(folds[k].embargoed, expected)
        assert len(np.intersect1d(folds[k].train, expected)) == 0
        # the e samples right after the previous test block are never in train
        prev_end = int(folds[k - 1].test.max()) + 1
        block = np.arange(prev_end, min(prev_end + e, int(folds[k].test.min())))
        assert len(np.intersect1d(folds[k].train, block)) == 0


def test_purged_walk_forward_never_leaks_across_folds():
    n, h = 600, 5
    folds = PurgedWalkForward(n_folds=3, embargo_frac=0.01, label_horizon=h, min_train_frac=0.3).split(n)
    seen_test = []
    for f in folds:
        # every training label window ends before the test window starts
        assert int(f.train.max()) + h < int(f.test.min())
        # and the test blocks are disjoint
        for prev in seen_test:
            assert len(np.intersect1d(f.test, prev)) == 0
        seen_test.append(f.test)
    all_test = np.concatenate(seen_test)
    assert len(all_test) == len(np.unique(all_test))
    # later folds may train on earlier test blocks only when their labels no longer overlap


def test_random_kfold_covers_every_sample_once():
    folds = RandomKFoldSplitter(n_folds=5, seed=42).split(200)
    tests = np.concatenate([f.test for f in folds])
    assert len(tests) == 200
    assert set(tests.tolist()) == set(range(200))
    for f in folds:
        assert len(np.intersect1d(f.train, f.test)) == 0
        assert len(f.train) + len(f.test) == 200
    # deterministic for a seed, different for another seed
    again = RandomKFoldSplitter(n_folds=5, seed=42).split(200)
    assert np.array_equal(again[0].test, folds[0].test)
    other = RandomKFoldSplitter(n_folds=5, seed=7).split(200)
    assert not np.array_equal(other[0].test, folds[0].test)


def test_freeze_holdout_seals_the_last_18_months():
    T = 2300
    dev_folds, holdout, splitter = freeze_holdout(T, n_folds=4, embargo_frac=0.01, label_horizon=5, holdout_months=18, periods_per_year=252, min_train_frac=0.5)
    assert len(holdout) == 378
    assert holdout[0] == T - 378
    assert holdout[-1] == T - 1
    for f in dev_folds:
        assert int(f.test.max()) < holdout[0]
        assert len(np.intersect1d(f.train, holdout)) == 0
        assert len(np.intersect1d(f.test, holdout)) == 0
    # holdout is capped at T//3 for short samples
    _, small_hold, _ = freeze_holdout(300, holdout_months=18, periods_per_year=252)
    assert len(small_hold) == 100


def test_inner_purged_splits_stay_inside_training_window():
    idx = np.arange(0, 500)
    splits = inner_purged_splits(idx, n_folds=2, embargo_frac=0.01, label_horizon=5)
    assert len(splits) >= 1
    for tr, te in splits:
        assert set(tr.tolist()) <= set(idx.tolist())
        assert set(te.tolist()) <= set(idx.tolist())
        assert int(tr.max()) + 5 < int(te.min())


# ---------------------------------------------------------------------------
# Deflated Sharpe
# ---------------------------------------------------------------------------

def test_expected_max_sharpe_increases_with_trials():
    assert expected_max_sharpe(0.1, 1) == 0.0
    s10 = expected_max_sharpe(0.1, 10)
    s100 = expected_max_sharpe(0.1, 100)
    s1000 = expected_max_sharpe(0.1, 1000)
    assert 0 < s10 < s100 < s1000
    assert expected_max_sharpe(0.2, 100) == pytest.approx(2 * s100)


def test_dsr_ranges_and_deflates_with_more_trials():
    rng = np.random.default_rng(1)
    r = rng.normal(0.002, 0.01, 1000)
    strong = deflated_sharpe_ratio(r, n_trials=1)
    assert 0.99 < strong.dsr <= 1.0
    assert strong.sharpe == pytest.approx(r.mean() / r.std(ddof=1))

    many = deflated_sharpe_ratio(r, n_trials=10_000, trial_srs=rng.normal(0, 0.1, 500))
    assert many.sr_star == pytest.approx(expected_max_sharpe(0.1, 10_000), rel=0.15)
    assert 0.0 <= many.dsr < 0.5
    assert many.dsr < strong.dsr

    no_skill = deflated_sharpe_ratio(rng.normal(0, 0.01, 1000), n_trials=1000, sr_std=0.1)
    assert no_skill.dsr < 0.5


def test_psr_is_high_for_a_strong_series_and_low_for_noise():
    rng = np.random.default_rng(2)
    assert probabilistic_sharpe_ratio(rng.normal(0.002, 0.01, 1000)) > 0.95
    noise = [probabilistic_sharpe_ratio(rng.normal(0.0, 0.01, 1000)) for _ in range(40)]
    # under the null PSR is roughly uniform: the average is near 0.5 and rarely above 0.95
    assert 0.3 < float(np.mean(noise)) < 0.7
    assert float(np.mean(np.array(noise) > 0.95)) < 0.2


# ---------------------------------------------------------------------------
# SPA / reality check
# ---------------------------------------------------------------------------

def test_spa_does_not_reject_pure_noise():
    rng = np.random.default_rng(3)
    bench = rng.normal(0.0002, 0.01, 500)
    mat = pd.DataFrame(rng.normal(0.0002, 0.01, (500, 4)), columns=["a", "b", "c", "d"])
    res = spa_test(mat, bench, n_boot=300, seed=42)
    assert res.p_consistent > 0.05
    assert res.p_lower <= res.p_consistent + 1e-12
    assert res.p_consistent <= res.p_upper + 1e-12
    assert res.best in {"a", "b", "c", "d"}
    assert res.statistic >= 0.0


def test_spa_detects_a_genuine_excess_return():
    rng = np.random.default_rng(4)
    bench = rng.normal(0.0, 0.01, 500)
    good = bench + 0.004 + rng.normal(0.0, 0.003, 500)
    bad = rng.normal(0.0, 0.01, 500)
    mat = pd.DataFrame({"good": good, "bad": bad})
    res = spa_test(mat, bench, n_boot=300, seed=42)
    assert res.p_consistent < 0.05
    assert res.best == "good"
    assert res.means["good"] > 0


# ---------------------------------------------------------------------------
# Diebold-Mariano
# ---------------------------------------------------------------------------

def test_dm_detects_better_candidate():
    rng = np.random.default_rng(5)
    base = rng.normal(0.0, 0.01, 300)
    err_cand = base
    err_bench = base + 0.02
    res = diebold_mariano(err_cand, err_bench, h=1, two_sided=False)
    assert res.statistic > 0
    assert res.p_value < 0.01
    assert res.better == "candidate"
    assert res.mean_loss_diff > 0
    rev = diebold_mariano(err_bench, err_cand, h=1, two_sided=False)
    assert rev.statistic < 0
    assert rev.p_value > 0.5
    assert rev.better == "benchmark"


def test_dm_equal_forecasts_gives_zero_statistic():
    e = np.linspace(-0.01, 0.01, 100)
    res = diebold_mariano(e, e)
    assert res.statistic == pytest.approx(0.0)
    assert res.p_value == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

def test_paired_block_bootstrap_gap_detects_shift():
    rng = np.random.default_rng(6)
    b = rng.normal(0.0, 0.01, 500)
    a = b + 0.0015
    res = paired_block_bootstrap_gap(pd.Series(a), pd.Series(b), n_boot=300, seed=42)
    assert res["gap"] > 0
    assert res["ci_low"] > 0
    assert res["ci_high"] > res["gap"]
    same = paired_block_bootstrap_gap(pd.Series(b), pd.Series(b), n_boot=100, seed=42)
    assert same["gap"] == pytest.approx(0.0)
    assert same["ci_low"] == pytest.approx(0.0, abs=1e-12)
    assert same["ci_high"] == pytest.approx(0.0, abs=1e-12)


def test_mean_ci_hand_computed():
    ci = mean_ci([1.0, 2.0, 3.0, 4.0, 5.0])
    assert ci["mean"] == pytest.approx(3.0)
    assert ci["n"] == 5
    assert ci["ci_low"] < 3.0 < ci["ci_high"]
    single = mean_ci([2.0])
    assert single["mean"] == 2.0 and np.isnan(single["ci_low"])


# ---------------------------------------------------------------------------
# Trial log
# ---------------------------------------------------------------------------

def test_trial_log_is_hash_chained_and_append_only(tmp_path):
    path = tmp_path / "trials.jsonl"
    log = TrialLog(path)
    assert log.count() == 0
    assert log.verify() == (True, "ok (0 records)")
    for i in range(3):
        log.append({"model": "ridge", "seed": i}, {"sharpe_per_period": 0.01 * (i + 1)}, run_id=f"r{i}")
    assert log.count() == 3
    ok, msg = log.verify()
    assert ok and "3 records" in msg
    recs = log.records()
    assert recs[0]["prev_hash"] == TrialLog.GENESIS
    assert recs[1]["prev_hash"] == recs[0]["hash"]
    assert recs[2]["prev_hash"] == recs[1]["hash"]
    assert log.trial_srs() == pytest.approx([0.01, 0.02, 0.03])

    # tampering with any past record breaks the chain
    lines = path.read_text(encoding="utf-8").splitlines()
    tampered = lines[1].replace('"sharpe_per_period": 0.02', '"sharpe_per_period": 0.99')
    assert tampered != lines[1]
    lines[1] = tampered
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok2, msg2 = log.verify()
    assert not ok2
    assert "mismatch" in msg2 or "break" in msg2
