from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.crypto_volume_rank_robustness import cutoff_rank, rank_robustness


def fixture():
    idx = pd.date_range("2020-01-01", "2020-04-30")
    v = pd.DataFrame({"A": 1., "B": 2., "C": 0., "D": 2.}, index=idx)
    v.loc["2020-02-28", "A"] = 1000.
    return v


def test_m721_complete_prior_calendar_and_zero_support():
    v = fixture()
    v.loc["2020-02-20", "D"] = np.nan
    r = cutoff_rank(v, "2020-02-29", 1)
    assert r["complete_window_candidates"] == 3
    assert r["supported_candidates"] == 3
    assert r["zero_total_supported"] == 1
    assert r["eligible_candidates"] == 2


def test_m721_invalid_volume():
    v = fixture()
    v.iloc[0,0] = -1.
    with pytest.raises(ValueError):
        cutoff_rank(v, "2020-02-29")


def test_m722_robust_estimands_ties_and_concentration():
    r = cutoff_rank(fixture(), "2020-02-29", 1)
    assert r["picks"] == {"mean": ["A"], "median": ["B"], "trimmed_mean": ["B"]}
    assert r["max_day_shares"]["A"] == pytest.approx(1000/1029)


def test_m723_common_day_omission_same_support():
    r = cutoff_rank(fixture(), "2020-02-29", 1)
    assert r["common_day_omission"] == {"guaranteed": [], "possible": ["A", "B"],
                                        "changed_days": 1, "min_overlap_with_mean": 0, "omissions": 30}
    assert r["rank_ranges"]["A"] == {"best": 1, "worst": 3, "unranked_omissions": 0}


def test_m723_large_single_day_does_not_destroy_remaining_values():
    v = fixture()
    v.loc["2020-02-28", "A"] = 1e100
    r = cutoff_rank(v, "2020-02-29", 1)
    assert r["rank_ranges"]["A"]["unranked_omissions"] == 0


def test_m724_observed_future_coverage_separate_and_empty_months():
    v = fixture()
    p = pd.DataFrame(1., index=v.index, columns=v.columns)
    p.loc["2020-03-15","A"] = np.nan
    r = rank_robustness(p,v,start="2020-02-01",end="2020-03-31",top_n=1)
    assert r["policy_results"]["mean"]["selected_asset_months"] == 1
    assert r["policy_results"]["mean"]["empty_months"] == 1
    assert r["policy_results"]["mean"]["planned_member_days"] == 31
    assert r["policy_results"]["mean"]["observed_member_days"] == 30
    assert r["policy_results"]["median"]["observed_member_days"] == 31


def test_m725_future_mutation_preserves_cutoff_decisions():
    v = fixture()
    r = cutoff_rank(v,"2020-02-29",1)
    v.loc["2020-03-01":] *= 1e5
    assert r == cutoff_rank(v,"2020-02-29",1)


def test_m726_actual_fixture_inventory_and_determinism(tmp_path):
    from quantai.data.crypto_volume_rank_robustness import audit_volume_rank
    v = fixture()
    for s in v:
        pd.DataFrame({"time": v.index, "PriceUSD": 1., "volume_reported_spot_usd_1d": v[s].to_numpy()}).to_csv(tmp_path/f"{s.lower()}.csv",index=False)
    opt = {"start":"2020-03-01","end":"2020-03-31","top_n":1}
    a = audit_volume_rank(tmp_path,**opt)
    assert a == audit_volume_rank(tmp_path,**opt)
    assert a["inventory"]["files_examined"] == 4
