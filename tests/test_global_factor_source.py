from __future__ import annotations

import hashlib
import io
import zipfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from quantai.data.global_factor_source import (
    FACTORS,
    _block,
    _calendar_weekdays,
    _member,
    _read_pin,
    _value,
    aggregate_daily,
    coverage,
    month_clock,
    month_lookup,
    paired,
)


def _zip(entries):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,value in entries:
            z.writestr(name,value)
    return stream.getvalue()


def test_archive_pin_size_and_unexpected_member(tmp_path):
    p=tmp_path/"a.csv"
    p.write_bytes(b"abc")
    pin=hashlib.sha256(b"abc").hexdigest()
    assert _read_pin(tmp_path,p.name,pin,3)==b"abc"
    with pytest.raises(ValueError,match="cap"):
        _read_pin(tmp_path,p.name,pin,2)
    p.write_bytes(b"xyz")
    with pytest.raises(ValueError,match="identity"):
        _read_pin(tmp_path,p.name,pin,3)
    data=_zip([("safe.csv","a")])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        size=z.infolist()[0].compress_size
    assert _member(data,"safe.csv",1,size)==b"a"
    for bad in (_zip([("../safe.csv","a")]),_zip([("safe.csv","a"),("other.csv","b")]),
                data.replace(b"safe.csv",b"saf\\.csv")):
        with pytest.raises(ValueError):
            _member(bad,"safe.csv",1,size)


@pytest.mark.parametrize("bad",["","NaN","Inf","99.990","1000.00","0.1","-999.99"," 0.00"])
def test_invalid_factor_tokens(bad):
    with pytest.raises(ValueError):
        _value(bad)


def test_missing_sentinel_and_no_duplicate_period():
    assert _value("-99.99") is None
    assert _value("0.00")==0
    a=_block(["19900702 ,0.10,-0.20,-99.99,0.31,-0.10,0.01"],8)
    assert a[date(1990,7,2)]["HML"] is None
    assert coverage(a)["factor_support"]["HML"]["missing_leading"]==1
    for bad in (["19900702,0.10,0.20,0.00,0.31,0.10,0.01"]*2,
                ["199007,0.10,0.20,0.00,0.31,0.10,0.01"],
                ["19901302,0.10,0.20,0.00,0.31,0.10,0.01"],
                ["19900702,0.10,0.20,0.00,0.31,0.10"]):
        with pytest.raises(ValueError):
            _block(bad,8)


def _row(market="1.00",rf="0.10",smb="0.50"):
    return {"Mkt-RF":Decimal(market),"RF":Decimal(rf),"SMB":Decimal(smb),
            "HML":Decimal("0.20"),"RMW":Decimal("-0.10"),"CMA":Decimal("0.05")}


def test_daily_to_monthly_compound_total_market_minus_rf_not_spread():
    month=date(2024,2,1)
    weekdays=sorted(_calendar_weekdays(month,date(2024,2,29)))
    vals={d:_row() for d in weekdays}
    out,evidence=aggregate_daily(vals)
    n=len(weekdays)
    assert n==21
    assert float(out[month]["Mkt-RF"])==pytest.approx((1.011**n-1.001**n)*100,rel=1e-12)
    assert float(out[month]["RF"])==pytest.approx((1.001**n-1)*100,rel=1e-11)
    assert out[month]["SMB"]==Decimal("0.50")*n
    assert evidence["max_abs_wrong_direct_excess_compound_gap_percentage_points"]>0


def test_missing_weekday_or_factor_blocks_whole_month():
    month=date(2024,2,1)
    weekdays=sorted(_calendar_weekdays(month,date(2024,2,29)))
    vals={d:_row() for d in weekdays[1:]}
    out,evidence=aggregate_daily(vals)
    assert out=={} and evidence["missing_weekday_label_months"]==1
    vals[weekdays[0]]=_row()
    vals[weekdays[0]]["HML"]=None
    out,evidence=aggregate_daily(vals)
    assert out=={} and evidence["missing_factor_months"]==1


def test_pairwise_matching_not_fill_and_constant_corr_undefined():
    d1,d2,d3=date(2024,1,1),date(2024,2,1),date(2024,3,1)
    a={d1:_row(),d2:_row(),d3:_row()}
    b={d2:_row(),d3:_row(market="2.00")}
    b[d2]["CMA"]=None
    result=paired(a,b)
    assert result["common_date_labels"]==2
    assert result["Mkt-RF"]["pairs"]==2
    assert result["Mkt-RF"]["correlation"] is None
    assert result["RF"]["equal_printed_value_pairs"]==2
    assert result["CMA"]["pairs"]==1
    assert result["all_six_joint_periods"]==1


def test_publication_proxy_and_capture_boundary():
    capture=datetime(2026,12,26,tzinfo=UTC)
    month=date(2026,10,1)
    rows={month:_row()}
    assert month_clock(month,capture,"publication_lag_proxy",30)==datetime(2026,12,1,tzinfo=UTC)
    assert month_lookup(rows,capture-timedelta(microseconds=1),capture,"capture_only")==("clock_unavailable",None)
    assert month_lookup(rows,capture,capture,"capture_only")==("supported",2)
    assert month_lookup(rows,datetime(2026,11,30,tzinfo=UTC),capture,"publication_lag_proxy",30)==("clock_unavailable",None)
    assert month_lookup(rows,datetime(2027,2,1,tzinfo=UTC),capture,"capture_only")==("stale",None)
    for mode,lag in [("capture_only",30),("publication_lag_proxy",0)]:
        with pytest.raises(ValueError):
            month_clock(month,capture,mode,lag)
    with pytest.raises(ValueError):
        month_clock(month,datetime(2026,10,31,tzinfo=UTC),"capture_only")
    with pytest.raises(ValueError):
        month_lookup(rows,datetime(2026,12,26),capture,"capture_only")


def test_all_six_vector_required():
    row={f:Decimal("1.00") for f in FACTORS}
    row["CMA"]=None
    capture=datetime(2026,12,26,tzinfo=UTC)
    assert month_lookup({date(2026,10,1):row},capture,capture,"capture_only")==("clock_unavailable",None)



def test_full_emerging_monthly_and_annual_grammar_separation():
    from quantai.data.global_factor_source import (
        HEADER,
        MONTHLY_FIRST,
        MONTHLY_LAST,
        PREAMBLE,
        _month_sequence,
        parse_csv,
    )

    suffix=",1.00,2.00,3.00,4.00,5.00,0.01"
    monthly=[m.strftime("%Y%m")+suffix for m in _month_sequence(MONTHLY_FIRST,MONTHLY_LAST)]
    annual=[str(y)+suffix for y in range(1990,2026)]
    annual[0]="1990,1.00,-99.99,3.00,4.00,5.00,0.01"
    lines=[*PREAMBLE,*monthly,"","",""," Annual Factors: January-December",HEADER,*annual]
    payload="\n".join(lines).encode()
    capture=datetime(2026,12,26,tzinfo=UTC)
    source=parse_csv(payload,"emerging",capture)
    assert len(source.monthly)==448 and len(source.annual)==36 and not source.daily
    assert source.monthly[date(1990,1,1)]["SMB"]==2
    assert source.annual[date(1990,1,1)]["SMB"] is None
    for mutation in (lines[:-36], lines[:-1]+[lines[-2]], lines[:7]+lines[8:],
                     [x if x!=HEADER or i==6 else ",bad" for i,x in enumerate(lines)]):
        with pytest.raises(ValueError):
            parse_csv("\n".join(mutation).encode(),"emerging",capture)
