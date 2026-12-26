from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest

from quantai.research import treasury_current_coverage as m


def element(field,text,attrs):
    node=ET.Element(m.D+field,attrs)
    node.text=text
    return node


@pytest.mark.parametrize("value,expected",[("4.25",Decimal("4.25")),("0.00",Decimal(0)),("-0.05",Decimal("-0.05"))])
def test_rate_exact_decimal(value,expected):
    assert m.rate(element("x",value,{m.M+"type":"Edm.Double"}))==expected


@pytest.mark.parametrize("value",["NaN","1e3","1.234"," 1.00","101"])
def test_bad_rate(value):
    with pytest.raises(ValueError):
        m.rate(element("x",value,{m.M+"type":"Edm.Double"}))


def test_structured_null_not_zero():
    assert m.rate(element("x",None,{m.M+"type":"Edm.Double",m.M+"null":"true"})) is None
    with pytest.raises(ValueError):
        m.rate(element("x",None,{m.M+"type":"Edm.Double"}))


def test_quote_date_exact_midnight():
    assert m.date_value(element("NEW_DATE","2026-01-02T00:00:00",{m.M+"type":"Edm.DateTime"}))==date(2026,1,2)
    with pytest.raises(ValueError):
        m.date_value(element("NEW_DATE","2026-01-02T12:00:00",{m.M+"type":"Edm.DateTime"}))


def test_schema_addition_exact_no_early_fill():
    old=m.expected_fields("nominal",date(2025,2,14),False)
    new=m.expected_fields("nominal",date(2025,2,18),False)
    assert "BC_1_5MONTH" not in old and "BC_1_5MONTH" in new
    old=m.expected_fields("bill",date(2025,2,14),False)
    new=m.expected_fields("bill",date(2025,2,18),True)
    assert "ROUND_B1_CLOSE_6WK_2" not in old
    assert "ROUND_B1_CLOSE_6WK_2" in new and "DailyTreasuryBillRateDataId" in new


def test_mapping_distinct_close_and_coupon():
    assert m.BILL["ROUND_B1_CLOSE_13WK_2"]=="13 WEEKS BANK DISCOUNT"
    assert m.BILL["ROUND_B1_YIELD_13WK_2"]=="13 WEEKS COUPON EQUIVALENT"
    assert "CS_13WK_CLOSE_AVG" not in m.BILL


@pytest.mark.parametrize("data",[b"<!DOCTYPE foo><foo/>",b"<foo/>",b"<!ENTITY x 'y'><foo/>"])
def test_invalid_xml(data):
    with pytest.raises(ValueError):
        m.parse(data,2025,"nominal")


def fixture():
    day=date(2024,12,31)
    nfields=tuple(v for v in m.NOM.values() if v!="1.5 Mo")
    bfields=tuple(v for v in m.BILL.values() if not v.startswith("6 WEEKS"))
    old={"nominal":SimpleNamespace(rows={day:dict.fromkeys(nfields,Decimal("1"))},columns=nfields),
         "bill":SimpleNamespace(rows={day:dict.fromkeys(bfields,Decimal("1"))},columns=bfields)}
    v={}
    for year in (2025,2026):
        d=date(year,1,2)
        v[year,"nominal"]={d:dict.fromkeys(m.NOM.values(),Decimal("2"))}
        v[year,"bill"]={d:dict.fromkeys(m.BILL.values(),Decimal("3"))}
    return old,v


def test_extend_no_overlap_and_preserve_prior():
    old,v=fixture()
    n,b,boundary=m.combine(old,v)
    assert len(n)==len(b)==3
    assert len(old["nominal"].rows)==1
    assert boundary["overlapping_date_labels"]==0
    assert boundary["common_legacy_nominal_fields"]==13
    assert boundary["common_legacy_bill_fields"]==12


def test_overlap_rejected_no_silent_replacement():
    old,v=fixture()
    v[2025,"nominal"][date(2024,12,31)]={}
    with pytest.raises(ValueError):
        m.combine(old,v)


def test_missing_exact_quote_coverage():
    _,v=fixture()
    d=date(2025,1,2)
    n,b=v[2025,"nominal"],v[2025,"bill"]
    assert m.quote_coverage(n,b)["selected_same_date_complete"]==1
    b[d]["13 WEEKS COUPON EQUIVALENT"]=None
    x=m.quote_coverage(n,b)
    assert x["selected_same_date_complete"]==0
    assert x["latest_common_complete_label"] is None


def test_bad_receipt_pin(tmp_path):
    (tmp_path/m.RECEIPT).write_bytes(b"[]")
    with pytest.raises(ValueError):
        m.load(tmp_path)


def test_official_documented_year_url():
    assert "data=daily_treasury_bill_rates&field_tdr_date_value=2026" in m.source_url(2026,"bill")
