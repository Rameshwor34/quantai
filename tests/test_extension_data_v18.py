from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.crypto_source_identity_sensitivity import (
    aggregate_identity_sensitivity,
    audit_source_identity,
    conditional_selections,
    matched_sources,
    source_groups,
)


def fixture():
    d = pd.date_range("2020-01-01", "2020-06-30")
    p = pd.DataFrame({"a_chain": 1., "a": 2., "b": 3.}, index=d)
    v = pd.DataFrame({"a_chain": 10., "a": 20., "b": 5.}, index=d)
    p.loc[:"2020-03-31", "a"] = np.nan
    v.loc[:"2020-03-31", "a"] = np.nan
    return p, v


def study(p, v, **kwargs):
    return conditional_selections(p, v, start="2020-03-01", end="2020-06-30", **kwargs)


def test_m681_collision_and_base_preference():
    assert source_groups(["a_z", "a_b", "a"]) == {"A": ["a", "a_b", "a_z"]}
    with pytest.raises(ValueError):
        source_groups(["a", "A"])
    with pytest.raises(ValueError):
        source_groups(["a_x", "A_y"])


def test_m682_conditional_base_preference_and_no_summing():
    p, v = fixture()
    s = study(p, v, top_n=1)
    rows = s["selections"]["cutoff_qualified_source"]
    assert [r["source"] for r in rows] == ["a_chain", "a_chain", "a_chain", "a"]
    assert [r["score"] for r in rows] == [10., 10., 10., 20.]
    assert [r["source"] for r in s["selections"]["fixed_global_source"]] == ["b", "b", "b", "a"]


def test_m682_full_lookback_required():
    p, v = fixture()
    p.loc["2020-02-15", "a_chain"] = np.nan
    assert study(p, v, top_n=1)["selections"]["cutoff_qualified_source"][0]["source"] == "b"


def test_m683_monthly_disagreement_exact_and_coverage():
    p, v = fixture()
    r = aggregate_identity_sensitivity(study(p, v, top_n=1), p, v)
    assert r["selected_fixed_only"] == r["selected_cutoff_only"] == 3
    assert r["qualified_cutoff_only_base_months"] == 3
    assert r["selected_shared_base_months"] == 1
    assert r["policy_results"]["cutoff_qualified_source"]["observed_member_days"] == 122
    assert r["policy_results"]["cutoff_qualified_source"]["source_switch_intervals_excluded"] == 1
    assert r["policy_results"]["cutoff_qualified_source"]["same_source_complete_adjacent_intervals"] == 120


def test_m684_pair_gap_never_bridges_missing_day():
    d = pd.date_range("2020-01-01", periods=5)
    x = pd.Series([1., 2., np.nan, 4., 8.], index=d)
    y = pd.Series([2., 4., 6., 8., 16.], index=d)
    v = pd.Series(1., index=d)
    result = matched_sources(x, y, v, v, d)
    assert result["both_complete_days"] == 4
    assert result["both_adjacent_intervals"] == 2
    assert result["absolute_log_return_gap"]["1.0"] == pytest.approx(0.)
    assert result["absolute_log_price_ratio"]["0.5"] == pytest.approx(np.log(2))


def test_m685_future_source_appearance_cutoff_invariance():
    p, v = fixture()
    before = study(p.drop(columns="a"), v.drop(columns="a"), top_n=1)
    after = study(p, v, top_n=1)
    assert before["selections"]["cutoff_qualified_source"][:3] == after["selections"]["cutoff_qualified_source"][:3]
    assert before["selections"]["fixed_global_source"][:3] != after["selections"]["fixed_global_source"][:3]


def test_m686_offline_inventory_hash_and_deterministic_replay(tmp_path):
    p, v = fixture()
    for s in p:
        pd.DataFrame({"time": p.index, "PriceUSD": p[s].to_numpy(),
                      "volume_reported_spot_usd_1d": v[s].to_numpy()}).to_csv(tmp_path / f"{s}.csv", index=False)
    options = {"start": "2020-03-01", "end": "2020-06-30", "top_n": 1}
    first = audit_source_identity(tmp_path, **options)
    assert first == audit_source_identity(tmp_path, **options)
    assert first["inventory"]["files_examined"] == 3
    source = tmp_path / "a.csv"
    source.write_text(source.read_text() + "\n")
    assert first["aggregate_sha256"] != audit_source_identity(tmp_path, **options)["aggregate_sha256"]
