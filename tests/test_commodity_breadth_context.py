"""Generated group breadth and prior-only context contracts."""
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.research import commodity_breadth_context as m


def p():
    return {date(2023,1,1):{c:Decimal(100) for c in m.SERIES},
            date(2023,2,1):{c:Decimal(110) for c in m.SERIES}}


def test_exact_monthly_percentage_not_raw_level():
    v,s=m.changes(p(),date(2023,2,1))
    assert set(v.values())=={1000}
    assert set(s.values())=={"admitted"}


def test_scale_invariance():
    a=p()
    for row in a.values():
        row["gold"]*=Decimal(10)
    v,_=m.changes(a,date(2023,2,1))
    assert v["gold"]==1000


def test_no_missing_pair_or_bridge():
    a=p()
    del a[date(2023,1,1)]["cocoa"]
    v,s=m.changes(a,date(2023,2,1))
    assert v is None and s["cocoa"]=="missing_pair"


def test_nonpositive_pair_rejected():
    a=p()
    a[date(2023,1,1)]["brent"]=Decimal(0)
    v,s=m.changes(a,date(2023,2,1))
    assert v is None and s["brent"]=="nonpositive_pair"


def test_known_definition_change_excluded():
    a={date(2025,5,1):{c:Decimal(100) for c in m.SERIES},
       date(2025,6,1):{c:Decimal(110) for c in m.SERIES}}
    v,s=m.changes(a,date(2025,6,1))
    assert v is None and s["gold"]=="known_source_definition_break"


@pytest.mark.parametrize(("x","expected"),[(1,"positive"),(0,"zero"),(-1,"negative")])
def test_sign(x,expected):
    assert m.sign(x)==expected


def test_prior_feature_excludes_target():
    target=date(2023,6,1)
    d={date(2023,3,1):Fraction(100),date(2023,4,1):Fraction(101)}
    assert m.state(d,target,2)=="positive"
    d[date(2023,5,1)]=Fraction(-1000)
    d[target]=Fraction(-1000)
    assert m.state(d,target,2)=="positive"


def test_missing_prior_not_imputed():
    assert m.state({date(2023,4,1):100},date(2023,6,1),2) is None


@pytest.mark.parametrize("bad",[True,0,4,2.0])
def test_invalid_lag(bad):
    with pytest.raises(ValueError):
        m.state({},date(2023,6,1),bad)


def test_index_requires_15_and_three_quarters():
    d=[date(2023,2,1)+timedelta(days=i) for i in range(20)]
    v={x:100 if i<15 else None for i,x in enumerate(d)}
    assert m.monthly_index(v)=={date(2023,2,1):100}
    v[d[0]]=None
    assert m.monthly_index(v)=={}


def test_category_median_dispersion():
    v={c:x for c,x in zip(m.SERIES,[1,2,9,-4,-2,2,0,0,3],strict=True)}
    a=m.row_metrics(v)
    assert a["group_median"]=={"energy":2,"agriculture":-2,"metals":0}
    assert a["dispersion"]["energy"]==Fraction(8,3)
    assert a["mixed_group_directions"] and (a["positive"],a["negative"],a["zero"])==(5,2,2)


def test_incomplete_group_rejected():
    with pytest.raises(ValueError):
        m.row_metrics({"brent":1})


def test_empty_summary_not_zero():
    assert m.stats([])["mean_category_median_bp"] is None


def test_exact_aggregate():
    a=m.row_metrics(dict.fromkeys(m.SERIES,5))
    b=m.row_metrics(dict.fromkeys(m.SERIES,-2))
    s=m.stats([a,b])
    assert s["n"]==2 and s["positive_commodity_cells"]==s["negative_commodity_cells"]==9
    assert s["mean_category_median_bp"]["energy"]==[3,2]
    assert s["mean_category_abs_dispersion_bp"]["energy"]==[0,1]


def test_same_lag_support_partition():
    index={date(2022,10,1):100,date(2022,11,1):99,date(2022,12,1):100,date(2023,1,1):101}
    w=m.window(p(),index,*m.WINDOWS[2])
    assert w["all_lag_common"]==1
    assert w["commodity_complete"]==1
    for lag in m.LAGS:
        assert sum(x["n"] for x in w["fixed_lag_partitions"][str(lag)].values())==1
    del index[date(2022,10,1)]
    assert m.window(p(),index,*m.WINDOWS[2])["all_lag_common"]==0


def test_free_window_rejected():
    with pytest.raises(ValueError):
        m.window({}, {}, date(2023,1,1),date(2026,10,1))


def test_failed_capture_pin(tmp_path):
    folder=tmp_path/"fao-food-price-private"
    folder.mkdir()
    (folder/"fao-food-source-receipt.json").write_text("{}")
    with pytest.raises(ValueError,match="pin"):
        m.failure_evidence(tmp_path)
