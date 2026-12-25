from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.crypto_peg_proxy import (
    aggregate_sensitivity,
    load_local_candidates,
    monthly_peg_sensitivity,
    peg_proxy_evidence,
)


def _bars():
    dates = pd.date_range("2019-10-01", "2020-03-31")
    prices = pd.DataFrame({"PEG": 1., "NONPEG": 5., "AMB": 1., "UNKNOWN": 5.}, index=dates)
    prices.loc[:"2019-11-15", "AMB"] = 2.
    prices.loc["2019-11-01", "UNKNOWN"] = np.nan
    volume = pd.DataFrame({"PEG": 1000., "NONPEG": 10., "AMB": 100., "UNKNOWN": 500.}, index=dates)
    return prices, volume


def test_m201_strict_90_day_peg_proxy_support_and_explicit_uncertainty():
    p, _ = _bars()
    evidence = peg_proxy_evidence(p, "2019-12-31").set_index("ticker")
    assert evidence.loc["PEG", "state"] == "peg_proxy"
    assert evidence.loc["NONPEG", "state"] == "nonpeg_proxy"
    assert evidence.loc["AMB", "state"] == "ambiguous"
    assert evidence.loc["UNKNOWN", "state"] == "unknown"
    assert evidence.loc["UNKNOWN", "observations"] == 89
    assert pd.isna(evidence.loc["UNKNOWN", "near_one_share"])
    assert evidence.loc["PEG", "window_start"] == pd.Timestamp("2019-10-03")


def test_m202_cutoff_immutability_and_closed_band_boundaries():
    p, _ = _bars()
    p["PEG"] = 0.95
    p.loc["2019-11-01", "PEG"] = 1.05
    first = peg_proxy_evidence(p, "2019-12-31")
    p.loc["2020-01-01":, :] = 999.
    pd.testing.assert_frame_equal(first, peg_proxy_evidence(p, "2019-12-31"))
    assert first.loc[first.ticker == "PEG", "state"].item() == "peg_proxy"
    with pytest.raises(ValueError, match="calendar"):
        peg_proxy_evidence(p, "2020-01-01 03:00")


def test_m203_predeclared_policies_preserve_volume_ranking():
    p, v = _bars()
    study = monthly_peg_sensitivity(p, v, start="2020-01-01", end="2020-01-31", top_n=2)
    selected = study["selections"]
    assert selected["include_unknown"]["ticker"].tolist() == ["PEG", "UNKNOWN"]
    assert selected["exclude_peg_proxy"]["ticker"].tolist() == ["UNKNOWN", "AMB"]
    assert selected["conservative_supported_nonpeg"]["ticker"].tolist() == ["NONPEG"]
    assert selected["exclude_peg_proxy"]["rank"].tolist() == [1, 2]
    future = p.copy()
    future.loc["2020-01-01":] = 50.
    second = monthly_peg_sensitivity(future, v, start="2020-01-01", end="2020-01-31", top_n=2)
    for policy in selected:
        pd.testing.assert_frame_equal(selected[policy], second["selections"][policy])


def test_m204_selection_overlap_churn_and_empty_month_metrics():
    p, v = _bars()
    study = monthly_peg_sensitivity(p, v, start="2020-01-01", end="2020-02-29", top_n=2)
    report = aggregate_sensitivity(study, p, v)
    policy = report["policies"]["conservative_supported_nonpeg"]
    assert policy["membership_additions_after_first_month"] == 1  # UNKNOWN now has full support
    assert policy["months_below_top_n"] == 1
    assert policy["mean_monthly_jaccard_vs_include_unknown"] == pytest.approx(1/6)
    allpeg = p.assign(PEG=1., AMB=1., NONPEG=1., UNKNOWN=1.)
    empty = aggregate_sensitivity(monthly_peg_sensitivity(allpeg, v, start="2020-01-01", end="2020-01-31"),
                                  allpeg, v)["policies"]["conservative_supported_nonpeg"]
    assert empty["empty_months"] == 1
    assert empty["observed_coverage"] is None


def test_m205_member_day_coverage_is_observation_not_policy_eligibility():
    p, v = _bars()
    study = monthly_peg_sensitivity(p, v, start="2020-01-01", end="2020-01-05", top_n=2)
    p.loc["2020-01-02", "PEG"] = np.nan
    v.loc["2020-01-03", "PEG"] = 0.
    metrics = aggregate_sensitivity(study, p, v)["policies"]["include_unknown"]
    assert metrics["planned_member_days"] == 10
    assert metrics["observed_member_days"] == 9
    assert metrics["positive_liquidity_member_days"] == 8
    assert metrics["missing_member_days"] == 1
    assert metrics["zero_reported_volume_days"] == 1


def test_m206_source_inventory_digest_and_static_identity(tmp_path):
    dates = pd.date_range("2019-01-01", periods=99)
    for name, price in (("coin", 5.), ("coin_alt", 1.)):
        pd.DataFrame({"time": dates, "PriceUSD": price, "volume_reported_spot_usd_1d": 1.}).to_csv(
            tmp_path / f"{name}.csv", index=False)
    prices, volume, report = load_local_candidates(tmp_path)
    assert list(prices.columns) == ["COIN"]
    assert prices["COIN"].eq(5.).all()
    assert volume["COIN"].eq(1.).all()
    assert report["files_examined"] == 2
    assert report["canonical_candidates"] == 1
    assert report["inventory_sha256"] == load_local_candidates(tmp_path)[2]["inventory_sha256"]
    with (tmp_path / "coin_alt.csv").open("a", encoding="utf-8") as file:
        file.write("2020-01-01,1,1\n")
    assert report["inventory_sha256"] != load_local_candidates(tmp_path)[2]["inventory_sha256"]
