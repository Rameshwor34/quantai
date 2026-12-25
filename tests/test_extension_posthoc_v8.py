"""Synthetic fixtures for post-hoc synchronized-date inference."""
import numpy as np
import pandas as pd
import pytest

from quantai.research import posthoc_robustness as ph


def _frame():
    dates = pd.bdate_range("2020-01-01", periods=180)
    r = np.random.default_rng(42).normal(0, .01, (180,3))
    return pd.DataFrame(r, index=dates, columns=ph.SEEDS)


def test_m287_receipt_allowlist_is_checked_before_loading(tmp_path, monkeypatch):
    def verify(folder, *, expected_sha256):
        assert expected_sha256 == ph.PINS["equities"]
        raise ValueError("pinned mismatch")
    monkeypatch.setattr(ph, "verify_replay", verify)
    with pytest.raises(ValueError, match="pinned mismatch"):
        ph.read_replay(tmp_path, "equities")
    with pytest.raises(ValueError, match="unknown"):
        ph.read_replay(tmp_path, "unknown")


def test_m288_exact_calendar_and_seed_alignment():
    a = _frame()
    with pytest.raises(ValueError, match="identical"):
        ph.paired_seed_block_inference(a, a.shift(freq="D"), ppy=252, block_len=5, n_boot=99)
    with pytest.raises(ValueError, match="identical"):
        ph.paired_seed_block_inference(a, a.iloc[:,::-1], ppy=252, block_len=5, n_boot=99)


def test_m289_synchronous_null_centering_identical_and_shift():
    a = _frame()
    same = ph.paired_seed_block_inference(a, a, ppy=252, block_len=5, n_boot=99)
    assert same["gap"] == 0
    assert same["null_centered_two_sided_p_plus_one"] == 1
    assert same["observations"] == len(a) and same["seed_repetitions"] == 3
    shifted = ph.paired_seed_block_inference(a+.005, a, ppy=252, block_len=5,n_boot=99)
    assert shifted["gap"] > 5
    assert shifted["null_centered_two_sided_p_plus_one"] <= .05


def test_m290_subperiod_partition_and_ledger_reconciliation():
    a = _frame()
    result = ph._subperiods(a+.001, a, a.mean(axis=1), 252)
    assert sum(r["observations"] for r in result["regimes"].values()) == len(a)
    assert sum(r["observations"] for r in result["years"].values()) == len(a)
    assert len(result["leave_63_bar_block_out"]) == 3
    cols = [f"ridge|pit|pwf|5|{seed}" for seed in ph.SEEDS]
    gross = a.copy()
    gross.columns = cols
    net = gross-.0001
    turnover = gross*0+.2
    recon = ph._accounting({"gross":gross,"net":net,"turnover":turnover},"ridge","pwf",252)
    assert all(abs(row["mean_identity_error"]) < 1e-12 for row in recon["per_seed"])
    assert recon["minimum_cost"] == pytest.approx(.0001)


def test_m291_full_family_holm_block_sensitivity(monkeypatch):
    a = _frame()
    cols = [f"{model}|pit|{split}|{cost}|{seed}"
            for model in ("ridge","lightgbm","lstm","buy_and_hold")
            for split in ("pwf","kfold") for cost in (0,5) for seed in ph.SEEDS]
    f = pd.DataFrame({col:a.iloc[:,i%3] for i,col in enumerate(cols)}, index=a.index)
    frames = {"net":f,"gross":f+.0001,"turnover":f*0+.2}
    monkeypatch.setattr(ph, "read_replay", lambda folder, market: ((frames,{},{"periods_per_year":252}),{"market":market}))
    monkeypatch.setattr(ph, "N_BOOT", 99)
    # Keep this fixture bounded; real CLI separately runs all 999 draws.
    original = ph.paired_seed_block_inference
    def small(a,b,*,ppy,block_len):
        return original(a,b,ppy=ppy,block_len=block_len,n_boot=99)
    monkeypatch.setattr(ph,"paired_seed_block_inference",small)
    receipt=ph.audit_posthoc({"equities":None,"crypto":None})
    assert len(receipt["comparisons"]) == 8
    assert all(row["inference"][0]["holm_eight_contrast_family"] == 1 for row in receipt["comparisons"])
    assert all([r["block_len"] for r in row["inference"]] == [5,11,21] for row in receipt["comparisons"])
    assert receipt["receipt_sha256"] == ph._digest({k:v for k,v in receipt.items() if k != "receipt_sha256"})


def test_m292_repeatable_calendar_bootstrap():
    a = _frame()
    b = a+.0005
    assert ph.paired_seed_block_inference(a,b,ppy=252,block_len=11,n_boot=99) == ph.paired_seed_block_inference(a,b,ppy=252,block_len=11,n_boot=99)
