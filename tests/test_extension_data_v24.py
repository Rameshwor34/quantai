from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.btc_minute_daily_observability import (
    audit_btc_minute,
    daily_comparison,
    daily_convention,
    minute_quality,
    read_scoped_minutes,
)


def fixture():
    dates=pd.date_range("2025-01-01",periods=2881,freq="min",tz="UTC")
    p=np.arange(len(dates))+10.
    return pd.DataFrame({"Timestamp":dates.astype("int64")//10**6,
                        "Open":p,"High":p,"Low":p,"Close":p,"Volume":1.})


def test_m921_streamed_scope_and_duplicate_boundary(tmp_path):
    f=fixture()
    path=tmp_path/"minutes.csv"
    f.to_csv(path,index=False)
    actual,meta=read_scoped_minutes(path,(2025,),chunksize=100)
    assert len(actual)==len(f)==meta["source_rows_scanned"]
    pd.concat([f.iloc[:100],f.iloc[99:]]).to_csv(path,index=False)
    with pytest.raises(ValueError,match="duplicate"):
        read_scoped_minutes(path,(2025,),chunksize=100)


def test_m922_quality_invalid_and_zero_volume():
    f=fixture()
    f.loc[0,"High"]=1.
    f.loc[1,"Volume"]=0.
    f.loc[2,"Volume"]=-1.
    g,q=minute_quality(f)
    assert q["ohlc_inconsistent"]==1
    assert q["negative_volume"]==1
    assert q["flat_zero_volume_rows"]==1
    assert g["valid"].sum()==len(f)-2


def test_m923_convention_exact_endpoint_and_gap():
    f=fixture()
    q,_=minute_quality(f.drop(0))
    a=daily_convention(q,2025,"start_label")
    b=daily_convention(q,2025,"end_label")
    assert a.iloc[0]["observed_minutes"]==1439
    assert b.iloc[0]["observed_minutes"]==1440
    assert a.iloc[0]["endpoint_close"]==1449.
    assert b.iloc[0]["endpoint_close"]==1450.


def test_m924_no_compressed_gap_or_zero_endpoint_claim():
    f=fixture()
    f.loc[1439,"Volume"]=0.
    q,_=minute_quality(f)
    d=daily_convention(q,2025,"start_label")
    ref=pd.Series([100.,101.,102.],index=pd.date_range("2025-01-01",periods=3,tz="UTC"))
    r=daily_comparison(d,ref)
    assert r["full_valid_day"]["matched_adjacent_returns"]==1
    assert r["full_valid_day_positive_endpoint"]["matched_adjacent_returns"]==0
    assert r["full_valid_day_positive_endpoint"]["supported_days"]==1


def test_m925_future_mutation_does_not_change_earlier_endpoint():
    f=fixture()
    q,_=minute_quality(f)
    a=daily_convention(q,2025,"start_label")
    f.loc[1440:,["Open","High","Low","Close"]]*=2
    q,_=minute_quality(f)
    b=daily_convention(q,2025,"start_label")
    pd.testing.assert_series_equal(a.iloc[0],b.iloc[0])


def test_m925_gap_endpoint_not_forward_filled():
    q,_=minute_quality(fixture().drop(1439))
    d=daily_convention(q,2025,"start_label")
    assert pd.isna(d.iloc[0]["endpoint_close"])


def test_m926_deterministic_full_fixture(tmp_path):
    path=tmp_path/"minutes.csv"
    fixture().to_csv(path,index=False)
    ref=tmp_path/"ref.csv"
    pd.DataFrame({"time":["2025-01-01","2025-01-02"],"PriceUSD":[1449.,2889.]}).to_csv(ref,index=False)
    a=audit_btc_minute(path,ref,years=(2025,))
    assert a==audit_btc_minute(path,ref,years=(2025,))
    assert a["years"]["2025"]["matched_convention_endpoints"]["different_close_days"]==2
