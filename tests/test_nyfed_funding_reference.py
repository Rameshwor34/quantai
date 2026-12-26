import json
from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import nyfed_funding_reference as r

A,B,C,D=(date(2025,1,v) for v in (6,7,8,9))


def raw(d=A,name="SOFR",**overrides):
    item={"effectiveDate":d.isoformat(),"type":name,"percentRate":Decimal("4.25"),
          "percentPercentile1":Decimal("4.20"),"percentPercentile25":Decimal("4.21"),
          "percentPercentile75":Decimal("4.30"),"percentPercentile99":Decimal("4.31"),"revisionIndicator":""}
    item.update(overrides)
    return item


def json_raw(d):
    return json.dumps(d,default=float).encode()


@pytest.mark.parametrize("v,bp",[(Decimal("4.25"),425),(0,0),(Decimal("-0.10"),-10)])
def test_exact_rate_units(v,bp):
    assert r.bp(v)==bp


@pytest.mark.parametrize("v",[True,4.2,"NA",Decimal("4.255"),Decimal("NaN"),Decimal("Infinity")])
def test_rate_invalid(v):
    with pytest.raises(ValueError):
        r.bp(v)


def test_percentile_order_and_schema():
    assert r.row(raw(),"SOFR").percentiles==(420,421,430,431)
    with pytest.raises(ValueError):
        r.row(raw(percentPercentile25=Decimal("4.26")),"SOFR")
    with pytest.raises(ValueError):
        r.row(raw(volume=10),"SOFR")


def test_missing_percentiles_require_exact_SOF_R_state():
    vals={k:"NA" for k in r.PERCENTILES}
    a=r.row(raw(footnoteId=2,**vals),"SOFR")
    assert a.percentiles is None and not r.clean(a)
    with pytest.raises(ValueError):
        r.row(raw(**vals),"SOFR")
    with pytest.raises(ValueError):
        r.row(raw(name="OBFR",footnoteId=1,**vals),"OBFR")
    with pytest.raises(ValueError):
        r.row(raw(percentPercentile25="NA"),"SOFR")


def test_revision_and_footnote_not_clean():
    assert not r.clean(r.row(raw(name="OBFR",revisionIndicator="r"),"OBFR"))
    assert not r.clean(r.row(raw(name="OBFR",footnoteId=1),"OBFR"))
    assert r.clean(r.row(raw(),"SOFR"))
    with pytest.raises(ValueError):
        r.row(raw(revisionIndicator="unknown"),"SOFR")


def test_series_and_date_identity():
    with pytest.raises(ValueError):
        r.row(raw(name="OBFR"),"SOFR")
    with pytest.raises(ValueError):
        r.row(raw(date(2025,1,5)),"SOFR")


def test_schema_duplicate_keys_nonfinite():
    with pytest.raises(ValueError):
        r.decode(b'{"refRates":[],"refRates":[]}')
    with pytest.raises(ValueError):
        r.decode(b'{"refRates":NaN}')


def test_descending_date_order_and_capture_bound():
    cap=datetime(2025,1,10,tzinfo=UTC)
    good=r.parse(json_raw({"refRates":[raw(B),raw(A)]}),"SOFR",2,cap)
    assert set(good)=={A,B}
    for rows in ([raw(A),raw(B)],[raw(A),raw(A)],[raw(date(2025,1,10))]):
        with pytest.raises(ValueError):
            r.parse(json_raw({"refRates":rows}),"SOFR",len(rows),cap)


def test_no_extra_root_fields_or_wrong_count():
    cap=datetime(2025,1,10,tzinfo=UTC)
    with pytest.raises(ValueError):
        r.parse(json_raw({"refRates":[raw(A)],"other":0}),"SOFR",1,cap)
    with pytest.raises(ValueError):
        r.parse(json_raw({"refRates":[raw(A)]}),"SOFR",2,cap)


def test_exact_joint_dates_clean_subset_and_no_impute():
    s={A:r.Rate(A,400,(390,395,405,410),False,None),
       B:r.Rate(B,410,None,False,2),C:r.Rate(C,420,(400,410,430,440),False,None)}
    o={A:r.Rate(A,395,(390,395,405,410),False,None),
       B:r.Rate(B,405,(390,400,410,420),False,None),D:r.Rate(D,415,(390,400,420,430),True,None)}
    b={A:{"13 WEEKS COUPON EQUIVALENT":Decimal("4.10")}, B:{"13 WEEKS COUPON EQUIVALENT":Decimal("4.30")},
       C:{"13 WEEKS COUPON EQUIVALENT":None}}
    f={A:ReferenceRow(A,{"USD":Fraction(1)}),B:ReferenceRow(B,{"USD":Fraction(1)}),
       C:ReferenceRow(C,{"USD":None})}
    p=r.fixed_window(s,o,b,f,A,D)
    assert p["both_funding_dates"]==2 and p["both_funding_clean_dates"]==1
    assert p["joint_funding_bill_FX_dates"]==2 and p["joint_clean_dates"]==1
    assert p["SOFR_minus_OBFR_bp_all_common"]["median_bp"]==[5,1]
    assert p["SOFR_minus_Treasury_13week_coupon_bp_joint"]["median_bp"]==[-15,1]
    assert p["union"]==4 and sum(p["joint_complete_partition_SOFR_OBFR_Treasury_ECB"].values())==4
    assert p["actual_capture_only_historical_support"]==0


def test_empty_support_and_reversed_window():
    p=r.fixed_window({}, {}, {}, {},A,B)
    assert p["SOFR_minus_OBFR_bp_all_common"]["median_bp"] is None
    assert p["latest_joint_effective_label"] is None
    with pytest.raises(ValueError):
        r.fixed_window({}, {}, {}, {},B,A)


def test_half_bp_median_and_zero():
    assert r.brief([-1,0])["median_bp"]==[-1,2]
    assert r.brief([-1,0])["zero"]==1
