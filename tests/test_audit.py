"""Vendor-error controls: schema checks, split / bad-tick detection, cross-source audit."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.data.audit import cross_source_audit, membership_check, schema_check, suspect_jumps


def _long_panel(n_days: int = 200, n_assets: int = 6, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=n_days)
    rows = []
    for j in range(n_assets):
        px = 50.0 * np.exp(np.cumsum(rng.normal(0.0002, 0.01, n_days)))
        vol = rng.lognormal(12, 0.3, n_days)
        rows.append(pd.DataFrame({"date": dates, "ticker": f"T{j}", "close": px, "volume": vol}))
    return pd.concat(rows, ignore_index=True)


def test_clean_panel_passes_schema() -> None:
    out = schema_check(_long_panel())
    assert out["passed"], out["issues"]
    assert out["tickers"] == 6
    assert out["duplicates"] == 0


def test_schema_catches_each_hard_issue() -> None:
    p = _long_panel()
    p.loc[3, "close"] = -1.0
    p.loc[4, "close"] = np.nan
    p.loc[5, "volume"] = -10.0
    p = pd.concat([p, p.iloc[[10]]], ignore_index=True)  # duplicate (date, ticker)
    out = schema_check(p)
    assert not out["passed"]
    assert out["non_positive_prices"] == 1
    assert out["null_prices"] == 1
    assert out["negative_volumes"] == 1
    assert out["duplicates"] == 1


def test_schema_reports_missing_columns() -> None:
    out = schema_check(_long_panel().drop(columns=["volume"]))
    assert not out["passed"]
    assert "missing columns" in out["issues"][0]


def test_zero_volume_is_a_warning_not_a_failure() -> None:
    p = _long_panel()
    p.loc[: len(p) // 4, "volume"] = 0.0
    out = schema_check(p)
    assert out["passed"]
    assert out["warnings"]


def test_membership_check_counts_rows_outside_membership_without_failing() -> None:
    p = _long_panel(n_days=50, n_assets=2)
    mem = pd.DataFrame({"ticker": ["T0", "T1"], "start": ["2020-01-01", "2020-01-15"], "end": [None, None]})
    out = membership_check(mem, p)
    assert out["passed"]  # a stock trades before it joins an index; the campaign masks those days
    assert out["panel_rows_outside_interval"] == 10  # T1 trades on 10 business days before joining
    mem_ok = pd.DataFrame({"ticker": ["T0", "T1"], "start": ["2020-01-01", "2020-01-01"], "end": [None, None]})
    assert membership_check(mem_ok, p)["passed"]


def test_membership_check_accepts_rejoining_but_flags_overlap_and_unknown_tickers() -> None:
    p = _long_panel(n_days=50, n_assets=1)
    rejoin = pd.DataFrame({"ticker": ["T0", "T0"], "start": ["2020-01-01", "2020-02-03"], "end": ["2020-01-10", None]})
    out = membership_check(rejoin, p)
    assert out["passed"] and out["tickers_with_several_intervals"] == 1
    assert out["panel_rows_outside_interval"] == 15  # 13 Jan .. 31 Jan
    overlap = rejoin.assign(start=["2020-01-01", "2020-01-08"])
    assert "overlapping" in membership_check(overlap, p)["issues"][0]
    assert membership_check(rejoin.assign(ticker="ZZ"), p)["panel_rows_without_interval"] == 50


def test_membership_check_flags_inverted_interval() -> None:
    mem = pd.DataFrame({"ticker": ["A"], "start": ["2021-01-01"], "end": ["2020-01-01"]})
    assert not membership_check(mem)["passed"]


def test_suspect_jumps_classifies_split_bad_tick_and_jump() -> None:
    p = _long_panel(n_days=120, n_assets=3, seed=4)
    t0 = p["ticker"] == "T0"
    idx0 = p.index[t0]
    p.loc[idx0[60:], "close"] = p.loc[idx0[60:], "close"] / 2.0  # unadjusted 2:1 split
    t1 = p.index[p["ticker"] == "T1"]
    p.loc[t1[40], "close"] = p.loc[t1[40], "close"] * 5.0  # one bad tick, reverts next bar
    t2 = p.index[p["ticker"] == "T2"]
    p.loc[t2[80:], "close"] = p.loc[t2[80:], "close"] * 0.37  # crash that stays (not a split ratio)
    kinds = {(j["ticker"], j["kind"]) for j in suspect_jumps(p)}
    assert ("T0", "split_like") in kinds
    assert ("T1", "bad_tick") in kinds
    assert ("T2", "jump") in kinds
    assert ("T1", "split_like") not in kinds  # the reverting leg of the tick is not a second event
    assert len(suspect_jumps(_long_panel())) == 0


def test_cross_source_identical_and_rescaled_sources_agree() -> None:
    a = _long_panel()
    b = a.copy()
    b["close"] = b["close"] * 0.97  # adjusted vs unadjusted level: constant factor
    out = cross_source_audit(a, b)
    assert out["passed"]
    assert out["mismatches"] == 0
    assert all(t["level_ratio_log_std"] < 1e-12 for t in out["per_ticker"])


def test_cross_source_catches_split_in_one_vendor() -> None:
    a = _long_panel()
    b = a.copy()
    sel = b.index[b["ticker"] == "T2"][100:]
    b.loc[sel, "close"] = b.loc[sel, "close"] / 3.0
    out = cross_source_audit(a, b, max_mismatch_rate=0.0)
    assert not out["passed"]
    assert out["mismatches"] == 1
    assert out["worst"][0]["ticker"] == "T2"


def test_cross_source_reports_missing_dates_and_no_overlap() -> None:
    a = _long_panel()
    b = a.drop(index=a.index[(a["ticker"] == "T0")][50:55])
    out = cross_source_audit(a, b)
    assert out["dates_only_in_a"] == 5
    c = a.assign(ticker=a["ticker"] + "_X")
    none = cross_source_audit(a, c)
    assert not none["passed"] and none["reason"] == "no shared tickers"


def test_cross_source_sampling_is_deterministic() -> None:
    a = _long_panel(n_assets=12)
    r1 = cross_source_audit(a, a, max_tickers=5, seed=7)
    r2 = cross_source_audit(a, a, max_tickers=5, seed=7)
    assert [t["ticker"] for t in r1["per_ticker"]] == [t["ticker"] for t in r2["per_ticker"]]
    assert r1["tickers_compared"] == 5
