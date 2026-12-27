"""Listing evidence, observed price warmup and index-membership separation."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantai.backtest.models import make_long_frame, run_ml_oof
from quantai.data.equity_supervised_cohort_coverage import listing_seasoning_support


def inputs():
    i=pd.date_range("2025-01-01T16:00:00Z",periods=10)
    price=pd.DataFrame(True,index=i,columns=["A","B","C"])
    price.loc[i[5],"A"]=False
    claims={"A":{"listing_effective_at":i[1].isoformat(),"listing_observed_at":i[0].isoformat(),"source_receipt_sha256":"a"*64},
            "B":{"listing_effective_at":i[0].isoformat(),"listing_observed_at":i[6].isoformat(),"source_receipt_sha256":"b"*64}}
    return i,price,claims


def test_listing_as_known_and_contiguous_return_warmup():
    i,p,c=inputs()
    mask,reasons,out=listing_seasoning_support(p,c,lookback=2)
    assert reasons.loc[i[0],"A"]=="not_yet_listed"
    assert reasons.loc[i[2],"A"]=="insufficient_listing_calendar_warmup"
    assert mask.loc[i[3],"A"]
    assert reasons.loc[i[5],"A"]=="incomplete_supported_price_window"
    assert not mask.loc[i[7],"A"] and mask.loc[i[8],"A"]
    assert reasons.loc[i[5],"B"]=="listing_not_observed_by_decision"
    assert mask.loc[i[6],"B"]
    assert not mask.C.any() and reasons.C.eq("listing_evidence_absent").all()
    assert sum(out["partition"].values())==30


def test_prefix_invariance_and_no_listing_assumption():
    i,p,c=inputs()
    a,_,_=listing_seasoning_support(p,c,lookback=2)
    b,_,_=listing_seasoning_support(p.iloc[:7],c,lookback=2)
    pd.testing.assert_frame_equal(a.iloc[:7],b)
    c["B"]["listing_observed_at"]="2025-01-01"
    with pytest.raises(ValueError,match="explicit UTC"):
        listing_seasoning_support(p,c,lookback=2)


def test_strict_seasoning_excludes_ineligible_from_scores_and_normalization():
    i=pd.date_range("2024-01-01T16:00:00Z",periods=140)
    t=np.arange(len(i),dtype=float)
    close=pd.DataFrame({"A":100+t,"B":80+t*.4,"C":20+t*t},index=i)
    volume=pd.DataFrame(1000,index=i,columns=close.columns)
    support=pd.DataFrame(True,index=i,columns=close.columns)
    claims={a:{"listing_effective_at":i[0].isoformat(),"listing_observed_at":i[0].isoformat(),"source_receipt_sha256":"a"*64} for a in ("A","B")}
    season,_,_=listing_seasoning_support(support,claims,lookback=2)
    membership=support.copy()
    membership.loc[i[120],"A"]=False
    # Session index is explicitly timezone-aware; long rows use the
    # existing date/time_idx convention and the source mask remains exact.
    long=make_long_frame(close,volume,member=membership,seasoning_eligible=season)
    assert long[long.ticker.eq("C")]["ret_1d"].isna().all()
    assert long["decision_at_utc"].iloc[0].endswith("+00:00")
    changed=close.copy()
    changed["C"]*=100
    l2=make_long_frame(changed,volume,member=membership,seasoning_eligible=season)
    pd.testing.assert_series_equal(long.ret_1d,l2.ret_1d)
    assert not long[(long.ticker=="A")&(long.time_idx==120)].decision_eligible.iloc[0]
    # Even a deliberately filled feature cannot bypass the explicit mask.
    long.loc[~long.decision_eligible,"ret_1d"]=0.
    folds=[SimpleNamespace(train=np.arange(100),test=np.arange(100,140),index=0)]
    oof=run_ml_oof("ridge",long,folds,feature_cols=["ret_1d"],tune=False).predictions
    assert not oof.empty and "C" not in set(oof.ticker)
    assert not ((oof.ticker=="A")&(oof.time_idx==120)).any()
    with pytest.raises(ValueError,match="sequence support"):
        run_ml_oof("lstm",long,folds,close=close)


def test_default_252_returns_requires_253_supported_bars_after_listing():
    i=pd.bdate_range("2023-01-02T16:00:00Z",periods=254)
    support=pd.DataFrame(True,index=i,columns=["A"])
    claim={"A":{"listing_effective_at":i[1].isoformat(),"listing_observed_at":i[0].isoformat(),"source_receipt_sha256":"a"*64}}
    mask,_,r=listing_seasoning_support(support,claim)
    assert r["required_supported_bars"]==253
    assert not mask.iloc[:253].A.any() and mask.iloc[253].A
