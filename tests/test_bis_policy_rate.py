from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest

from quantai.data.bis_policy_rate import (
    META,
    PeriodIndex,
    Series,
    _axes,
    _parse_row,
    _rate,
    _read_pin,
    _unzip,
    available_at,
    changes,
    compare_monthly,
    coverage,
    differential_stats,
    matched_differential,
)


def _meta(freq="D",code="US"):
    frequency="Daily"if freq=="D"else"Monthly"
    return [freq,frequency,code,"United States","","","source definition","4","Four","Federal Reserve","",
            f" Central bank policy rates - United States - {frequency} - End of period",f"{freq}:{code}"]


def _fixture():
    return (("M",date(2024,1,1)),("D",date(2024,1,1)),("D",date(2024,1,2)),
            ("D",date(2024,1,3)),("M",date(2024,2,1)))


def test_wide_frequency_identity_and_axes():
    d,m,periods,labels=_axes()
    assert len(d)==29940 and len(m)==983 and len(labels)==30923
    assert labels==tuple(sorted(labels))
    assert len(META)==13
    s=_parse_row(_meta()+["","-0.1","NaN","790799.14",""],_fixture())
    assert s.observations=={date(2024,1,1):-1000,date(2024,1,3):7907991400}
    assert s.explicit_nan=={date(2024,1,2)}
    c=coverage(s,tuple(d for freq,d in _fixture()if freq=="D"))
    assert c["negative_observations"]==1 and c["missing_interior"]==1
    assert c["explicit_nan"]==1 and c["blank"]==0 and c["maximum_annual_percent"]==790799.14
    for bad in (_meta()+["1","","","",""],_meta()+["NaN","","","",""],_meta()+["","1","",""],_meta(code="XX")+["","1","","",""]):
        with pytest.raises(ValueError):
            _parse_row(bad,_fixture())


@pytest.mark.parametrize("bad",["nan","inf"," -0.1","1e6","01","0.12345","-99.99x","10000000"])
def test_strict_rate_tokens(bad):
    with pytest.raises(ValueError):
        _rate(bad)


def test_blank_nan_zero_negative_distinct():
    assert _rate("") is None and _rate("NaN")is None
    assert _rate("0")==0
    assert _rate("-0.0001")==-1
    assert _rate("790799.14")==7907991400


def test_pin_and_zip_member(tmp_path):
    p=tmp_path/"raw.zip"
    p.write_bytes(b"abc")
    sha=hashlib.sha256(b"abc").hexdigest()
    assert _read_pin(tmp_path,p.name,sha,3)==b"abc"
    with pytest.raises(ValueError,match="cap"):
        _read_pin(tmp_path,p.name,sha,2)
    p.write_bytes(b"xyz")
    with pytest.raises(ValueError,match="identity"):
        _read_pin(tmp_path,p.name,sha,3)
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED)as z:
        z.writestr("safe.csv","a")
    data=stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(data))as z:
        size=z.infolist()[0].compress_size
    assert _unzip(data,"safe.csv",1,size)==b"a"
    with pytest.raises(ValueError):
        _unzip(data.replace(b"safe.csv",b"saf\\.csv"),"safe.csv",1,size)
    with pytest.raises(ValueError):
        _unzip(data,"other.csv",1,size)


def test_monthly_last_value_comparison_and_old_match():
    jan,feb,mar,apr=(date(2024,m,1)for m in range(1,5))
    d={date(2024,1,3):10000,date(2024,1,30):20000,date(2024,2,1):30000,date(2024,4,30):40000}
    m={jan:19999,feb:30000,mar:20000}
    result=compare_monthly(d,m,(jan,feb,mar))
    assert result["shared_month_labels"]==2
    assert result["mechanical_differences"]==1 and result["max_abs_mechanical_difference_bp"]==0.01
    assert result["exact_match_even_when_last_daily_more_than_7_days_old"]==1
    assert result["monthly_labels_without_daily_value"]==1
    assert result["daily_months_outside_monthly_axis"]==1


def test_adjacent_rate_changes_no_gap_bridge():
    d={date(2024,1,1):10000,date(2024,1,2):11000,date(2024,1,4):5000,date(2024,1,5):5000}
    c=changes(d,"D")
    assert c["up"]==1 and c["equal"]==1 and c["down"]==0
    assert c["nonadjacent_observed_pairs_excluded"]==1
    assert c["max_absolute_adjacent_change_bp"]==10
    monthly={date(2024,1,1):10000,date(2024,2,1):9000,date(2024,4,1):10000}
    assert changes(monthly,"M")["down"]==1
    assert changes(monthly,"M")["nonadjacent_observed_pairs_excluded"]==1


def test_exact_differential_same_date_and_rate_units():
    jan,feb,mar=(date(2024,m,1)for m in(1,2,3))
    a={jan:10000,feb:12500}
    b={feb:-1000,mar:10000}
    assert matched_differential(a,b)=={feb:13500}
    out=differential_stats(a,b,"M")
    assert out["joint_observed_periods"]==1 and out["a_only"]==out["b_only"]==1
    assert out["mean_bp"]==135


def test_strict_clock_and_proxy_no_same_period_or_unbounded_age():
    capture=datetime(2026,12,26,tzinfo=UTC)
    d=date(2026,12,21)
    m=date(2026,11,1)
    assert available_at(d,"D",capture,"release_lag_proxy",7)==datetime(2026,12,29,tzinfo=UTC)
    assert available_at(m,"M",capture,"release_lag_proxy",7)==datetime(2026,12,8,tzinfo=UTC)
    idx=PeriodIndex({d:100},"D","capture_only",capture=capture)
    assert idx.lookup(capture-timedelta(microseconds=1))==("clock_unavailable",None,None)
    assert idx.lookup(capture)==("supported",d,100)
    assert idx.lookup(datetime(2027,2,1,tzinfo=UTC))==("stale",None,None)
    midx=PeriodIndex({m:10},"M","release_lag_proxy",7,capture)
    assert midx.lookup(datetime(2026,11,30,tzinfo=UTC))==("clock_unavailable",None,None)
    assert midx.lookup(datetime(2026,12,8,tzinfo=UTC))==("supported",m,10)
    assert midx.lookup(datetime(2027,2,1,tzinfo=UTC))==("stale",None,None)
    with pytest.raises(ValueError):
        available_at(d,"D",datetime(2026,12,21,tzinfo=UTC),"capture_only")
    with pytest.raises(ValueError):
        available_at(m,"M",capture,"release_lag_proxy",0)
    with pytest.raises(ValueError):
        idx.lookup(datetime(2026,12,26))


def test_explicit_nan_is_not_a_numeric_rate_or_zero():
    s=Series("D","US","United States",{date(2024,1,2):0},frozenset({date(2024,1,3)}),"h","m","")
    c=coverage(s,(date(2024,1,1),date(2024,1,2),date(2024,1,3),date(2024,1,4)))
    assert c["observed"]==c["zero_observations"]==c["explicit_nan"]==1
    assert c["blank"]==2 and c["missing_before_first"]==1 and c["missing_after_last"]==2
