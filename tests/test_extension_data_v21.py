from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.btc_monthly_availability import (
    audit_btc_monthly,
    availability,
    monthly_rows,
    read_daily,
)


def fixture(tmp_path):
    dates=pd.date_range("2020-01-01","2020-04-30")
    clocks=dates.tz_localize("UTC")+pd.Timedelta(days=1,hours=1)
    f=pd.DataFrame({"time":dates,"PriceUSD":np.arange(len(dates))+100.,
                    "HashRate":2.,"BlkCnt":3.,
                    "AssetEODCompletionTime":clocks.astype("int64")//10**6,
                    "AssetCompletionTime":clocks.astype("int64")//10**6})
    path=tmp_path/"btc.csv"
    f.to_csv(path,index=False)
    return path


def test_m801_daily_lineage_and_integral_counts(tmp_path):
    path=fixture(tmp_path)
    f,digest=read_daily(path)
    assert len(f)==121 and len(digest)==64
    source=pd.read_csv(path)
    source["BlkCnt"]=source["BlkCnt"].astype(float)
    source.loc[0,"BlkCnt"]=1.5
    source.to_csv(path,index=False)
    with pytest.raises(ValueError,match="integral"):
        read_daily(path)


def test_m801_duplicate_daily_labels(tmp_path):
    path=fixture(tmp_path)
    source=pd.read_csv(path)
    pd.concat([source,source.iloc[:1]]).to_csv(path,index=False)
    with pytest.raises(ValueError,match="duplicate"):
        read_daily(path)


def test_m802_independent_block_weighted_aggregate(tmp_path):
    f,_=read_daily(fixture(tmp_path))
    f.loc[0,"hashrate"]=4.
    f.loc[0,"blocks"]=9.
    m,c=monthly_rows(f)
    assert m.iloc[0]["difficulty"]==pytest.approx((4+30*2)*1e12*86400/((9+30*3)*2**32))
    assert m.iloc[0]["price"]==130.
    assert c["joint_positive_days"]==121


def test_m802_missing_day_and_partial_boundary_not_bridged(tmp_path):
    f,_=read_daily(fixture(tmp_path))
    f=f.drop(index=[0,45])
    m,c=monthly_rows(f)
    assert c["missing_label_days"]==2
    assert m["difficulty"].isna().tolist()==[True,True,False,False]
    assert m["full_joint_calendar"].tolist()==[False,False,True,True]


def test_m803_independent_clock_missing_and_alt_not_substituted(tmp_path):
    path=fixture(tmp_path)
    source=pd.read_csv(path)
    source.loc[0,"AssetEODCompletionTime"]=np.nan
    source.to_csv(path,index=False)
    f,_=read_daily(path)
    m,c=monthly_rows(f)
    assert pd.isna(m.loc[0,"difficulty_completion"])
    assert pd.notna(m.loc[0,"price_completion"])
    assert c["joint_metric_clock_states"]["missing_completion"]==1


def test_m804_fixed_deadline_and_predictor_pairs(tmp_path):
    f,_=read_daily(fixture(tmp_path))
    m,_=monthly_rows(f)
    a=availability(m)
    assert a["raw_lagged_price_return_current_difficulty_pairs"]==2
    assert a["fixed_deadline_offsets_days"]["0"]["month_end_price_supported"]==0
    assert a["fixed_deadline_offsets_days"]["1"]["month_end_price_supported"]==4
    assert a["fixed_deadline_offsets_days"]["1"]["lagged_price_return_current_difficulty_pairs"]==2


def test_m805_future_mutation_earlier_clock_block(tmp_path):
    f,_=read_daily(fixture(tmp_path))
    original,_=monthly_rows(f)
    f.loc[f["date"].ge("2020-03-01"),"eod_completion"]+=pd.Timedelta(days=100)
    changed,_=monthly_rows(f)
    pd.testing.assert_frame_equal(original.iloc[:2],changed.iloc[:2])
    assert availability(changed)["fixed_deadline_offsets_days"]["30"]["full_month_difficulty_supported"]==2


def test_m806_archived_byte_comparison_and_repeat(tmp_path):
    path=fixture(tmp_path)
    archive=tmp_path/"archive.csv"
    archive.write_bytes(path.read_bytes())
    f,_=read_daily(path)
    m,_=monthly_rows(f)
    stored=tmp_path/"monthly.parquet"
    m[["month","price","difficulty"]].to_parquet(stored,index=False)
    r=audit_btc_monthly(path,archive,stored)
    assert r==audit_btc_monthly(path,archive,stored)
    assert r["source"]["byte_identical"]
    assert r["stored_comparison"]["matched_joint_complete_months"]==4
    source=pd.read_csv(archive)
    source.loc[0,"PriceUSD"]+=1
    source.to_csv(archive,index=False)
    assert audit_btc_monthly(path,archive,stored)["source"]["matched_value_differences"]["price"]==1
