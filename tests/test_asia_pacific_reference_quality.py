from datetime import date, timedelta
from fractions import Fraction

import pytest

from quantai.data import asia_pacific_reference_quality as m
from quantai.data import bis_policy_rate as bis
from quantai.data.ecb_reference_fx import ReferenceRow


def series(area,freq,obs,missing=()):
    return bis.Series(freq,area,m.AREAS[area][0],obs,frozenset(missing),"fixture","fixture","")


def ref(day,missing=None):
    values={"EUR":Fraction(1),"USD":Fraction(5,4),"AUD":Fraction(2),
            "NZD":Fraction(3),"JPY":Fraction(200),"CNY":Fraction(8),
            "KRW":Fraction(1800),"INR":Fraction(100)}
    if missing:
        values[missing]=None
    return ReferenceRow(day,values)


@pytest.mark.parametrize("area,expected",[("NZ",Fraction(3,2)),("JP",Fraction(100)),("CN",Fraction(4)),
    ("KR",Fraction(900)),("IN",Fraction(50))])
def test_aud_quote_direction_and_triangle(area,expected):
    assert m.quote(ref(date(2020,1,1)),area)==expected


def test_missing_cross_not_filled_and_unknown_area():
    assert m.quote(ref(date(2020,1,1),"JPY"),"JP") is None
    assert m.quote(ref(date(2020,1,1),"AUD"),"JP") is None
    with pytest.raises(ValueError):
        m.quote(ref(date(2020,1,1)),"AU")


def test_rate_state_classification():
    d=date(2020,1,5)
    last=d+timedelta(days=4)
    s=series("AU","D",{d:1,last:2},[d+timedelta(days=1)])
    assert m.status(s,d,d,last)=="observed"
    assert m.status(s,d+timedelta(days=1),d,last)=="explicit_missing"
    assert m.status(s,d+timedelta(days=2),d,last)=="internal_blank"
    assert m.status(s,d-timedelta(days=1),d,last)=="before_first_valid"
    assert m.status(s,last+timedelta(days=1),d,last)=="after_last_valid"


def test_rate_state_overlap_invalid():
    d=date(2020,1,5)
    s=series("AU","D",{d:1},[d])
    with pytest.raises(ValueError):
        m.status(s,d,d,d)


def test_month_cutoff_partial_excluded():
    assert m.month_axis(2025,2026)[-1]==date(2026,11,1)
    assert len(m.month_axis(2025,2026))==23


def test_same_month_pair_vs_all_six():
    month=date(2020,1,1)
    d=date(2020,1,29)
    e=date(2020,1,31)
    rows={month:[(d,{a:Fraction(1) for a in m.FOREIGN}),(e,{a:Fraction(1) for a in m.FOREIGN})]}
    daily={a:series(a,"D",{d:100,e:200}) for a in m.AREAS}
    daily["JP"]=series("JP","D",{d:90})
    monthly={a:series(a,"M",{month:100}) for a in m.AREAS}
    pair=m.month_checks(rows,daily,monthly,(month,),("AU","NZ"))
    joint=m.month_checks(rows,daily,monthly,(month,),tuple(m.AREAS))
    assert pair["counts"]["last_joint_equals_reference_terminal"]==1
    assert joint["counts"]["earlier_than_reference_terminal"]==1
    assert joint["differential_mechanical_comparison"]["JP"]["different_differential"]==1
    assert joint["differential_mechanical_comparison"]["JP"]["max_abs_differential_delta_ticks"]==10


def test_month_no_old_fallback():
    month=date(2020,1,1)
    d=date(2020,1,15)
    e=date(2020,1,31)
    rows={month:[(d,{a:Fraction(1) for a in m.FOREIGN}),(e,{a:Fraction(1) for a in m.FOREIGN})]}
    daily={a:series(a,"D",{d:100}) for a in m.AREAS}
    monthly={a:series(a,"M",{month:100}) for a in m.AREAS}
    result=m.month_checks(rows,daily,monthly,(month,),tuple(m.AREAS))
    assert result["counts"]["common_daily_label_too_early"]==1
    assert result["counts"]["eligible_same_month_comparisons"]==0
    assert result["differential_mechanical_comparison"]["JP"]["max_abs_differential_delta_ticks"] is None


def test_direct_monthly_missing_not_zero():
    month=date(2020,1,1)
    d=date(2020,1,31)
    rows={month:[(d,{a:Fraction(1) for a in m.FOREIGN})]}
    daily={a:series(a,"D",{d:100}) for a in m.AREAS}
    monthly={a:series(a,"M",{month:100}) for a in m.AREAS}
    monthly["JP"]=series("JP","M",{date(2020,2,1):0})
    r=m.month_checks(rows,daily,monthly,(month,),tuple(m.AREAS))
    assert r["counts"]["missing_direct_monthly_any_area"]==1
    assert r["counts"]["eligible_same_month_comparisons"]==0


def test_common_daily_state_and_frontier():
    d=date(2025,1,2)
    e=d+timedelta(days=1)
    daily={a:series(a,"D",{d:100,e:100}) for a in m.AREAS}
    monthly={a:series(a,"M",{date(2025,1,1):100}) for a in m.AREAS}
    daily["JP"]=series("JP","D",{d:90},[e])
    result=m.study((ref(d),ref(e)),daily,monthly)
    r=result["windows"]["2025-2026"]
    assert r["daily_common"]["all_six_policy_and_five_cross_common"]==1
    assert r["per_pair_daily"]["JP"]["area_daily_state_counts"]["explicit_missing"]==1
    assert result["latest_source_label_frontier"]["JP"]["latest_daily_observed_label"]==d.isoformat()


def test_duplicate_fx_rejects():
    d=date(2025,1,2)
    daily={a:series(a,"D",{d:100}) for a in m.AREAS}
    monthly={a:series(a,"M",{date(2025,1,1):100}) for a in m.AREAS}
    with pytest.raises(ValueError):
        m.study((ref(d),ref(d)),daily,monthly)


def test_mismatched_area_rejects():
    d=date(2025,1,2)
    daily={a:series(a,"D",{d:100}) for a in m.AREAS}
    monthly={a:series(a,"M",{date(2025,1,1):100}) for a in m.AREAS}
    daily["IN"]=daily["CN"]
    with pytest.raises(ValueError):
        m.validate_series(daily,monthly)


def test_failed_receipt_tamper(tmp_path):
    p=tmp_path/"failed.json"
    p.write_bytes(b"{}")
    with pytest.raises(ValueError):
        m.pinned_failure(p)
