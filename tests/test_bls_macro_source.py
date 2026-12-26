import calendar
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from quantai.data import bls_macro_source as m
from quantai.data.cftc_position_source import Row


def entry(sid,d,value="100.000",foot=None):
    row={"year":str(d.year),"period":f"M{d.month:02}","periodName":calendar.month_name[d.month],
         "value":value,"footnotes":[{}] if foot is None else foot}
    if d==m.LAST:
        row["latest"]="true"
    return row


@pytest.mark.parametrize("sid,value,expected", [(m.IDS[0],"100.123",100123),(m.IDS[1],"101.456",101456),
    (m.IDS[2],"4.1",41),(m.IDS[3],"150001",150001)])
def test_exact_units(sid,value,expected):
    d=date(2024,1,1)
    assert m.parse_observation(entry(sid,d,value),sid)[1].value==expected


@pytest.mark.parametrize("field,value", [("period","M13"),("periodName","February"),("year","2016"),
    ("value","NaN"),("value","1.23"),("value","0.000"),("footnotes",[{"code":"BAD","text":"unknown"}])])
def test_malformed_or_bad_units(field,value):
    row=entry(m.IDS[0],date(2024,1,1))
    row[field]=value
    with pytest.raises(ValueError):
        m.parse_observation(row,m.IDS[0])


def test_shutdown_missing_not_zero():
    foot=[{"code":"X","text":"Data unavailable due to the 2025 lapse in appropriations"}]
    row=entry(m.IDS[0],m.MISSING,"-",foot)
    assert m.parse_observation(row,m.IDS[0])[1]==m.Observation(None,"shutdown_missing")
    row["value"]="1.000"
    with pytest.raises(ValueError):
        m.parse_observation(row,m.IDS[0])


def test_preliminary_and_latest_marker():
    row=entry(m.IDS[3],m.LAST,"159209",[{"code":"P","text":"preliminary"}])
    assert m.parse_observation(row,m.IDS[3])[1].flag=="preliminary"
    del row["latest"]
    with pytest.raises(ValueError):
        m.parse_observation(row,m.IDS[3])


def test_duplicate_json_and_nan():
    for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'[]'):
        with pytest.raises(ValueError):
            m.json_checked(raw)


def data():
    return {sid:{d:m.Observation(100+i,None) for i,d in enumerate(m.months(m.FIRST,m.LAST))}
            for sid in m.IDS}


def test_features_exact_month_endpoints_and_flags():
    x=data()
    d=date(2026,2,1)
    assert m.features(x,d)[0]["payroll_mom_thousands"]==1
    assert m.features(x,d)[0]["unemployment_mom_tenths_pp"]==1
    x[m.IDS[2]][date(2026,1,1)]=m.Observation(40,"population_control_revision")
    assert m.features(x,d)[1]
    x[m.IDS[0]][m.MISSING]=m.Observation(None,"shutdown_missing")
    for day in (m.MISSING,date(2025,11,1),date(2026,10,1)):
        assert m.features(x,day)==(None,False)


def test_ratio_precision():
    assert m.percent(1000,1010)==m.SCALE
    with pytest.raises(ValueError):
        m.percent(0,100)


def test_treasury_same_date_complete_month():
    days=[date(2020,1,1)+timedelta(days=i) for i in range(31)]
    n={d:{"10 Yr":Decimal("3.00")} for d in days}
    r={d:{"10 YR":Decimal("1.00")} for d in days}
    source={"nominal":SimpleNamespace(rows=n),"real":SimpleNamespace(rows=r)}
    assert m.treasury_means(source)=={date(2020,1,1):200}
    del r[days[10]]
    assert not m.treasury_means(source)


def test_cftc_terminal_coverage_all_codes_no_stale():
    d=date(2025,1,28)
    rs=[Row(d,k,"FIXTURE",("CME","00","1"),"fixture",100,{},(0,0,0,0),0) for k in m.cot.CODES]
    assert m.cot_months(rs,(d,))=={date(2025,1,1)}
    assert not m.cot_months(rs[:-1],(d,))
    assert not m.cot_months(rs,(d,date(2025,1,31)))


def test_fixed_common_support_and_flag_subset():
    x=data()
    x[m.IDS[0]][m.MISSING]=m.Observation(None,"shutdown_missing")
    x[m.IDS[2]][date(2026,1,1)]=m.Observation(40,"population_control_revision")
    result=m.study(x,{date(2018,1,1):150},{date(2025,9,1)})
    assert result["2018-2019"]["macro_and_treasury_same_month"]["months"]==1
    assert result["2025-2026"]["missing_macro_features"]==3
    assert result["2025-2026"]["flagged_macro_feature_months"]==2
    assert result["2025-2026"]["macro_and_cftc_same_month_coverage"]==1


def test_capture_gate():
    assert m.availability(m.CAPTURE-timedelta(microseconds=1))=="capture_not_observed_yet"
    assert m.availability(m.CAPTURE)=="captured_snapshot_available_not_as_issued"
    with pytest.raises(ValueError):
        m.availability(datetime(2026,12,26,tzinfo=None))
    assert m.availability(datetime(2026,12,27,tzinfo=UTC)).startswith("captured")


def test_source_absent(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.load_bls(tmp_path)
