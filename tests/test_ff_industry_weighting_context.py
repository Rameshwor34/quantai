"""Generated native industry archive, exact weight and association controls."""
from datetime import date

import pytest

from quantai.research import ff_industry_weighting_context as m


def fixture()->bytes:
    ls=["This file was created using the 202610 CRSP database.",
        "It contains value- and equal-weighted returns for 49 industry portfolios.","",
        "The portfolios are constructed at the end of June.","","The annual returns are from January to December.",
        "","Missing data are indicated by -99.99 or -999.","",""]
    for key,title,_n,kind,value_kind in m.SECTIONS:
        ls+=[title,","+",".join(m.COLUMNS)]
        for d in m.axis(kind):
            label=f"{d.year:04}{d.month:02}" if kind=="month" else str(d)
            v="2" if value_kind=="count" else "1.00"
            ls.append(label+","+",".join([v]*49))
        ls+=["",""] if key!="be_me_vw" else ["","Copyright 2026 Eugene F. Fama and Kenneth R. French"]
    return ("\n".join(ls)+"\n").encode()


def test_full_native_fixture():
    p=m.parse(fixture())
    assert len(p)==8
    assert len(p["vw_month"])==1204 and len(p["vw_annual"])==99
    assert len(p["be_me_total"])==101
    assert p["firms"][date(1926,7,1)]["Softw"]==2
    assert p["ew_month"][date(2026,10,1)]["Chips"]==100


@pytest.mark.parametrize(("s","kind","value"),[(" -99.99","return",None),("-999","return",None),
    ("-999.00","other",None),("2.34","return",234),("-2.34","return",-234),("0","count",0),("827","count",827)])
def test_native_values(s,kind,value):
    assert m.number(s,kind)==value


@pytest.mark.parametrize(("s","kind"),[("1.2","return"),("NaN","return"),("1e2","return"),("-101.00","return"),
    ("-1","count"),("2.00","count"),("", "other")])
def test_invalid_native_values(s,kind):
    with pytest.raises(ValueError):
        m.number(s,kind)


@pytest.mark.parametrize(("before","after"),[(b"202610 CRSP",b"202611 CRSP"),
    (b"Average Value Weighted Returns -- Monthly",b"Average Equal Weighted Returns -- Monthly"),
    (b",Softw,",b",SoftX,"),(b"192607,1.00",b"192608,1.00"),
    (b"192607,1.00",b"192607,NaN")])
def test_mutated_native_fixture_rejected(before,after):
    with pytest.raises(ValueError):
        m.parse(fixture().replace(before,after,1))


def test_native_missing_and_zero_count():
    d=date(2020,1,1)
    p={"vw_month":{d:{"Softw":10}},"ew_month":{d:{"Softw":-10}},"firms":{d:{"Softw":0}}}
    assert m.row(p,d,"Softw") is None
    p["firms"][d]["Softw"]=2
    assert m.row(p,d,"Softw")== (10,-10,2)
    p["ew_month"][d]["Softw"]=None
    assert m.row(p,d,"Softw") is None


def test_weight_stats_direction_and_exact_mean():
    a=m.weight_stats([(10,-10,20),(-5,-6,19),(0,0,50)])
    assert a["weighting_sign_disagreement"]==1
    assert a["mean_ew_minus_vw_bp"]==[-7,1]
    assert a["mean_abs_ew_minus_vw_bp"]==[7,1]
    assert a["firm_count_below_20"]==1 and a["zero_ties"]==1


def test_empty_weight_not_zero_mean():
    assert m.weight_stats([])["mean_ew_minus_vw_bp"] is None


def test_exact_correlation_direction_and_square():
    assert m.correlation([(i,-2*i+1) for i in range(8)])=={"n":8,"r_sign":-1,"r_squared":[1,1]}
    assert m.correlation([(i,0) for i in range(8)])["r_squared"] is None
    assert m.correlation([(i,i) for i in range(5)])["r_squared"] is None


def test_capture_pin(tmp_path):
    (tmp_path/"ff-industry-source-receipt.json").write_text("{}")
    with pytest.raises(ValueError,match="pin"):
        m.load(tmp_path)


def test_fixed_window_only():
    with pytest.raises(ValueError):
        m.fixed_weight({},date(1991,1,1),date(1999,12,1))
