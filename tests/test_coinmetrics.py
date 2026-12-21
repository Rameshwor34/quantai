"""Coin Metrics loaders: difficulty recovery, monthly series, point-in-time crypto universe."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantai.data.coinmetrics import (
    btc_monthly_from_daily,
    build_crypto_panel,
    difficulty_from_hashrate,
    find_duplicates,
    is_stablecoin,
    monthly_top_n_membership,
)


def test_difficulty_recovery_matches_published_values():
    # Coin Metrics HashRate (TH/s) and BlkCnt on two days, with the network difficulty in force.
    hr = np.array([648_454_181.4327914, 137_764_026.73355144])
    blocks = np.array([151.0, 149.0])
    d = difficulty_from_hashrate(hr, blocks)
    assert d[0] == pytest.approx(86.39e12, rel=1e-3)  # 2024-04-19, the pre-halving difficulty
    assert d[1] == pytest.approx(18.60e12, rel=1e-3)  # 2021-01-01


def test_difficulty_recovery_rejects_zero_blocks():
    d = difficulty_from_hashrate(np.array([1.0, 1.0]), np.array([0.0, np.nan]))
    assert np.isnan(d).all()


def _daily(n_days: int = 100, start: str = "2024-01-01") -> pd.DataFrame:
    dates = pd.date_range(start, periods=n_days, freq="D")
    return pd.DataFrame(
        {
            "date": dates,
            "price": np.linspace(100.0, 200.0, n_days),
            "hashrate_ths": 1.0,
            "blocks": 144.0,
            "difficulty": np.linspace(1.0, 2.0, n_days),
        }
    )


def test_monthly_series_drops_incomplete_last_month_and_is_causal():
    m = btc_monthly_from_daily(_daily(100))  # Jan 1 .. Apr 9: April is incomplete
    assert list(m["month"].dt.month) == [1, 2, 3]
    assert np.isnan(m["ret_price"].iloc[0])
    jan_end, feb_end = 100 + 30 * (100 / 99), 100 + 59 * (100 / 99)
    assert m["ret_price"].iloc[1] == pytest.approx(feb_end / jan_end - 1.0)


def test_stablecoin_rule():
    assert is_stablecoin(pd.Series(1.0 + 0.001 * np.sin(np.arange(200))))
    assert not is_stablecoin(pd.Series(np.linspace(1.0, 3.0, 200)))


def test_duplicate_detection_keeps_longer_history():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2020-01-01", periods=400, freq="D")
    base = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.03, 400))), index=idx)
    wrapped = base.iloc[100:] * 1.001
    other = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.03, 400))), index=idx)
    dup = find_duplicates({"btc": base, "wbtc": wrapped, "eth": other})
    assert dup == {"wbtc"}


def test_membership_is_point_in_time_and_drops_dead_coins():
    idx = pd.date_range("2020-01-01", "2020-06-30", freq="D")
    vol = pd.DataFrame({"A": 100.0, "B": 10.0, "C": 50.0}, index=idx)
    vol.loc["2020-03-01":, "B"] = 1000.0  # B jumps in March: ranked in from April, not March
    vol.loc["2020-04-16":, "C"] = np.nan  # C dies mid-April
    mem = monthly_top_n_membership(vol, top_n=2, start=pd.Timestamp("2020-03-01"), end=idx[-1], min_history_days=30)
    rows = {(r.ticker, r.start): r.end for r in mem.itertuples()}
    # March ranks on February: A and C. B enters in April (ranked on March).
    assert ("B", "2020-04-01") in rows
    assert not any(t == "B" and s == "2020-03-01" for t, s in rows)
    # C's membership is cut at its last observation and it is not chosen after it dies.
    c_end = [e for (t, _s), e in rows.items() if t == "C"]
    assert c_end and all(not pd.isna(e) and e <= "2020-04-15" for e in c_end)
    # A survives to the end: open interval.
    assert any(t == "A" and pd.isna(e) for (t, _s), e in rows.items())


def _write_asset(path: Path, dates: pd.DatetimeIndex, price: np.ndarray, vol: np.ndarray) -> None:
    pd.DataFrame(
        {"time": dates.strftime("%Y-%m-%d"), "PriceUSD": price, "volume_reported_spot_usd_1d": vol, "Other": 1}
    ).to_csv(path, index=False)


def test_build_crypto_panel_end_to_end(tmp_path: Path):
    rng = np.random.default_rng(1)
    dates = pd.date_range("2019-06-01", "2020-12-31", freq="D")
    n = len(dates)
    for name, scale in (("aaa", 1e9), ("bbb", 5e8), ("ccc", 1e8)):
        _write_asset(tmp_path / f"{name}.csv", dates, np.exp(np.cumsum(rng.normal(0, 0.04, n))) * 10, np.full(n, scale))
    _write_asset(tmp_path / "usdx.csv", dates, 1.0 + rng.normal(0, 0.001, n), np.full(n, 5e9))  # stablecoin
    _write_asset(tmp_path / "aaa_eth.csv", dates[200:], np.ones(n - 200), np.full(n - 200, 1e9))  # chain copy
    dead = dates[: n // 2]
    _write_asset(tmp_path / "ddd.csv", dead, np.exp(np.cumsum(rng.normal(0, 0.05, len(dead)))), np.full(len(dead), 2e9))
    pd.DataFrame({"time": dates.strftime("%Y-%m-%d"), "PriceUSD": 1.0}).to_csv(tmp_path / "novol.csv", index=False)

    out = build_crypto_panel(tmp_path, start="2020-01-01", top_n=2)
    rep, panel, mem = out["report"], out["panel"], out["membership"]
    assert rep["stablecoins_dropped"] == ["usdx"]
    assert rep["multichain_copies_dropped"] == ["aaa_eth"]
    assert set(panel.columns) == {"date", "ticker", "close", "volume"}
    assert panel["date"].min() >= "2020-01-01"
    assert "DDD" in set(mem["ticker"])  # the dead coin was a member while it traded
    assert "DDD" in rep["ended_before_last_date"]
    ddd_end = mem.loc[mem["ticker"] == "DDD", "end"]
    assert ddd_end.notna().all()
    # volume is stored in units: dollar volume / price
    row = panel[panel["ticker"] == "AAA"].iloc[0]
    assert row["volume"] * row["close"] == pytest.approx(1e9)
