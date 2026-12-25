from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantai.data.equity_vendor_notional_compatibility import (
    matched_compatibility,
    source_rows,
    summarize_arrays,
)


def raw():
    d=pd.date_range("2020-01-01",periods=5)
    f=pd.DataFrame({"date":d,"close":[2.,4.,6.,8.,10.],"open":[2.,4.,6.,8.,10.],
                    "high":[3.,5.,7.,9.,11.],"low":[1.,3.,5.,7.,9.],"volume":[10.,10.,0.,10.,10.]})
    return f,d


def test_m841_duplicate_labels_rejected():
    f,d=raw()
    with pytest.raises(ValueError,match="duplicate"):
        source_rows(pd.concat([f,f.iloc[:1]]),d,ohlc=True)


def test_m842_ohlc_range_and_noninteger_volume_and_off_calendar():
    f,d=raw()
    f.loc[0,"high"]=1.
    f.loc[1,"volume"]=1.5
    f.loc[2,"low"]=np.nan
    v,q=source_rows(f,d.delete(3),ohlc=True)
    assert q["ohlc_range_inconsistent"]==1
    assert q["invalid_reported_volume"]==1
    assert q["missing_fields"]==1
    assert q["off_calendar_rows"]==1
    assert q["valid_calendar_rows"]==1
    assert v["close"].notna().sum()==1


def test_m843_matched_support_zero_and_spells():
    f,d=raw()
    a,_=source_rows(f,d,ohlc=False)
    b=a.copy()
    b.loc[d[0],"close"]=np.nan
    a.loc[d[1],"close"]=np.nan
    q,arrays=matched_compatibility(a,b,d,[(d[0],d[3]),(d[4],None)])
    assert q["primary_only"]==q["secondary_only"]==1
    assert q["both"]==3
    assert q["both_positive_volume"]==2
    assert q["both_any_zero_volume"]==1
    assert q["adjacent_same_spell_matched_prices"]==1
    assert q["adjacent_same_spell_positive_volumes"]==0
    assert len(arrays["log_price_ratio"])==3


def test_m844_opposite_log_basis_cancellation():
    f,d=raw()
    a,_=source_rows(f,d,ohlc=False)
    b=a.copy()
    b["close"]*=4
    b["volume"]/=4
    q,arrays=matched_compatibility(a,b,d,[(d[0],None)])
    r=summarize_arrays(arrays)
    assert q["both_positive_volume"]==4
    assert r["log_price_ratio"]["signed_quantiles"]["0.5"]==pytest.approx(-np.log(4))
    assert r["log_close_volume_product_ratio"]["absolute_quantiles"]["1.0"]==pytest.approx(0.)
    assert r["large_opposite_sign_level_ratios"]["price_and_volume_both_above_abs_log_2_opposite_product_within_log_1p05"]==4


def test_m845_same_calendar_change_no_gap_or_spell_bridge():
    f,d=raw()
    a,_=source_rows(f,d,ohlc=False)
    b=a.copy()
    b.loc[d[1]:,"close"]*=4
    b.loc[d[1]:,"volume"]*=2
    q,arrays=matched_compatibility(a,b,d,[(d[0],d[1]),(d[3],None)])
    r=summarize_arrays(arrays)
    assert q["adjacent_same_spell_matched_prices"]==2
    assert r["adjacent_log_price_ratio_change"]["above_abs_log_2"]==1
    assert r["adjacent_log_product_ratio_change"]["absolute_quantiles"]["1.0"]==pytest.approx(np.log(8))


def test_m846_hash_deterministic_local_fixture(tmp_path,monkeypatch):
    import json

    import quantai.data.equity_vendor_notional_compatibility as module
    root=tmp_path/"bundle/raw/real"
    root.mkdir(parents=True)
    f,d=raw()
    f["date"]=pd.date_range("2016-01-01",periods=5)
    for n in ("equities_provenance.parquet","equities_candidate_membership.parquet"):
        (root/n).write_text("fixture")
    (root/"equities_provenance.json").write_text(json.dumps({"inputs":{"yahoo:ZZZZ":{"path":"one"},"kaggle:zzzz":{"path":"two"}}}))
    f.rename(columns={c:c.title() for c in f.columns}).to_csv(tmp_path/"two",index=False)
    monkeypatch.setattr(module,"audit_reconstruction",lambda *a:{"verified_source_files":2,"metadata_sha256":"fixture"})
    monkeypatch.setattr(module,"read_table",lambda path: f if path.name!="equities_candidate_membership.parquet" else pd.DataFrame({"ticker":["ZZZZ"],"start":["2016-01-01"],"end":[None]}))
    a=module.audit_vendor_notional(tmp_path/"bundle",tmp_path)
    assert a==module.audit_vendor_notional(tmp_path/"bundle",tmp_path)
    assert a["matched_pair_totals"]["both"]==5

def test_m842_empty_source_keeps_calendar_missing():
    f,d=raw()
    f=f.iloc[:0].astype(object)
    v,q=source_rows(f,d,ohlc=True)
    assert v.isna().all().all()
    assert q["valid_calendar_rows"]==0
