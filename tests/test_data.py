"""Point-in-time universe, synthetic data generators and the manifest."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.pit import PointInTimeUniverse, check_universe_violations


def _frame():
    return pd.DataFrame(
        {
            "ticker": ["AAA", "BBB", "CCC"],
            "start": [pd.Timestamp("2021-01-04"), pd.Timestamp("2021-04-01"), pd.Timestamp("2021-01-04")],
            "end": [pd.Timestamp("2021-03-31"), pd.NaT, pd.NaT],
        }
    )


def test_from_intervals_and_queries():
    uni = PointInTimeUniverse.from_intervals(_frame())
    assert uni.tickers() == ["AAA", "BBB", "CCC"]
    assert uni.members("2021-01-04") == {"AAA", "CCC"}
    assert uni.members("2021-03-31") == {"AAA", "CCC"}
    assert uni.members("2021-04-01") == {"BBB", "CCC"}
    assert uni.is_member("AAA", "2021-03-31") and not uni.is_member("AAA", "2021-04-01")
    assert not uni.is_member("BBB", "2021-03-31")


def test_from_snapshots_carries_membership_until_next_snapshot():
    snaps = {
        pd.Timestamp("2021-01-01"): ["A", "B"],
        pd.Timestamp("2021-07-01"): ["B", "C"],
    }
    uni = PointInTimeUniverse.from_snapshots(snaps, end=pd.Timestamp("2021-12-31"))
    assert uni.members("2021-03-01") == {"A", "B"}
    assert uni.members("2021-09-01") == {"B", "C"}
    assert uni.is_member("C", "2021-12-31")
    assert not uni.is_member("A", "2021-07-02")


def test_mask_frame_and_violations():
    uni = PointInTimeUniverse.from_intervals(_frame())
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    panel = pd.DataFrame(1.0, index=dates, columns=["AAA", "BBB", "CCC"])
    assert check_universe_violations(panel, uni) > 0
    masked = uni.mask_frame(panel, fill=np.nan)
    assert np.isnan(masked.loc["2021-04-05", "AAA"])
    assert masked.loc["2021-04-05", "BBB"] == 1.0
    # fill=0 variant has no violations
    zeroed = uni.mask_frame(panel, fill=0.0)
    assert check_universe_violations(zeroed, uni) == 0


def test_survivors_only_backfills_todays_members():
    uni = PointInTimeUniverse.from_intervals(_frame())
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    surv = uni.survivors_only(dates, asof=pd.Timestamp("2021-06-30"))
    assert surv.tickers() == ["BBB", "CCC"]
    assert surv.is_member("BBB", "2021-01-05")
    assert not surv.is_member("AAA", "2021-06-30")


def test_coverage_report_counts_missing_members():
    uni = PointInTimeUniverse.from_intervals(_frame())
    dates = pd.bdate_range("2021-01-04", "2021-06-30")
    panel = pd.DataFrame(np.nan, index=dates, columns=["AAA", "BBB", "CCC"])
    panel.loc[:, "CCC"] = 1.0  # only CCC has data
    cov = uni.coverage_report(panel)
    assert "2021" in cov
    assert 0 < cov["2021"]["coverage_pct"] < 100


def test_synthetic_generators_are_deterministic():
    from quantai.data.synthetic import (
        generate_btc_monthly,
        generate_elliptic_synthetic,
        generate_example_graph,
    )

    a = generate_btc_monthly(n_months=24, seed=5)
    b = generate_btc_monthly(n_months=24, seed=5)
    assert a.equals(b)
    assert len(a) == 24

    g1 = generate_example_graph(seed=3)
    g2 = generate_example_graph(seed=3)
    assert g1 == g2
    assert len(g1["nodes"]) == 320
    assert g1["meta"]["n_nodes"] == 320
    assert all("key" in n and "label" in n and "step" in n for n in g1["nodes"])
    assert g1["meta"]["synthetic"] is True

    graph = generate_elliptic_synthetic(seed=7)
    assert graph["labels"].shape[0] == 203_769
    assert int((graph["labels"] == 1).sum()) == 4203
    assert int((graph["labels"] == 0).sum()) == 42019
    assert set(np.unique(graph["labels"]).tolist()) == {-1, 0, 1}


def test_manifest_records_synthetic_datasets():
    import yaml

    from quantai.config import DATA_DIR

    path = DATA_DIR / "manifest.yaml"
    if not path.exists():
        pytest.skip("data/manifest.yaml not built")
    m = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert "datasets" in m and len(m["datasets"]) >= 4
    for name, e in m["datasets"].items():
        assert e.get("sha256"), f"{name} has no sha256"
        assert e.get("source"), f"{name} has no source"
        assert "synthetic" in e


def test_verify_manifest_can_limit_to_named_datasets(tmp_path):
    """A clean clone has no local-only real data: verifying only the synthetic entries must pass."""
    from quantai.data.manifest import register_dataset, verify_manifest

    f = tmp_path / "raw" / "synthetic" / "x.parquet"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"synthetic bytes")
    m: dict = {"datasets": {}}
    register_dataset(m, "synth_v1", source="generator", licence="CC0-1.0", path="raw/synthetic/x.parquet",
                     timestamps=True, rows=1, synthetic=True, coverage={"rows": 1}, base_dir=tmp_path)
    m["datasets"]["real_v1"] = {**m["datasets"]["synth_v1"], "path": "raw/real/missing.parquet", "synthetic": False}
    assert any("real_v1: file missing" in p for p in verify_manifest(m, tmp_path))
    assert verify_manifest(m, tmp_path, names=["synth_v1"]) == []
    f.write_bytes(b"tampered")
    assert verify_manifest(m, tmp_path, names=["synth_v1"]) == ["synth_v1: SHA-256 mismatch"]
