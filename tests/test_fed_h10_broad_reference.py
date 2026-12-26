from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.data.ecb_reference_fx import ReferenceRow
from quantai.research import fed_h10_broad_reference as r


def synthetic():
    head=('<!-- BEGIN DATA HERE -->'
          '<div class="dates">Release Date: Monday, December 21, 2026</div>'
          '<h5 class="tablehead">Nominal Broad Dollar Index - Daily Index</h5>'
          '<span class="tableunit">(Higher levels indicate U.S. dollar appreciation)</span>'
          '<div data-table-popout="" class="data-table">'
          '<table class="pubtables" data-sticky-columns="1" data-sticky-rows="1" '
          'data-other-sticky-ids="t4_nav,navbar-mobile" title="Nominal Broad Dollar Index - Daily Index">'
          '<thead><th scope=col>Date</th><th scope=col>Rate</th></thead>')
    rows=[]
    for d in r.axis():
        label=f"{d.day}-{r.MONTHS[d.month-1]}-{d.year%100:02d}"
        rows.append(f'<tr><th id="r1" headers="a1">{label}</th><td headers="a2 a1 r1">100.0000</td></tr>')
    return (head+"".join(rows)+"</table>").encode()


@pytest.mark.parametrize("s,v",[("100.0000",1000000),("0.0001",1),("ND",None)])
def test_level_precision_and_missing(s,v):
    assert r.level(s)==v


@pytest.mark.parametrize("s",["0.0000","100","-10.0000","NaN","100.00001"," 100.0000"])
def test_level_rejects_bad(s):
    with pytest.raises(ValueError):
        r.level(s)


@pytest.mark.parametrize("s",["2-JAN-05","7-JAN-06","19-DEC-26","1-XXX-06","29-FEB-06"])
def test_date_reject_scope_weekend_and_bad_calendar(s):
    with pytest.raises(ValueError):
        r.day(s)


def test_native_weekday_axis_and_rebase():
    p=r.parse(synthetic())
    assert len(p)==5470 and p[r.START]==1000000 and p[r.END]==1000000
    assert r.rebase(p)["mean_minus_100_index_ticks_fraction"]==[0,1]


def test_explicit_nd_is_not_zero():
    p=r.parse(synthetic().replace(b"100.0000",b"ND",1))
    assert p[r.START] is None
    with pytest.raises(ValueError):
        r.rebase(p)


@pytest.mark.parametrize("old,new",[(b"2-JAN-06",b"3-JAN-06"),(b"Date</th>",b"Other</th>"),
                                    (b"Monday, December 21, 2026",b"Monday, December 28, 2026"),
                                    (b"100.0000",b"n/a"),(b"</table>",b"<script>x</script></table>")])
def test_exact_table_grammar_tamper(old,new):
    with pytest.raises(ValueError):
        r.parse(synthetic().replace(old,new,1))


def test_multiple_tables_fail():
    with pytest.raises(ValueError):
        r.parse(synthetic()+b"<table></table>")


def test_rebase_precision_bound():
    values={d:1000001 for d in r.axis() if d.year==2006 and d.month==1}
    with pytest.raises(ValueError):
        r.rebase(values)
    values[min(values)]=1000000
    for d in sorted(values)[:14]:
        values[d]=1000000
    assert r.rebase(values)["consistent_with_rebased_monthly_average_at_display_precision"]


def test_exact_source_presence_and_nd_no_fill():
    a,b,c=(date(2025,1,x) for x in (6,7,8))
    panel={a:1100000,b:None,c:1200000}
    fx={a:ReferenceRow(a,{"USD":Fraction(1)}),b:ReferenceRow(b,{"USD":Fraction(1)}),
        c:ReferenceRow(c,{"USD":None})}
    t={d:{"2 Yr":Decimal("2"),"10 Yr":Decimal("3")}for d in panel}
    p=r.window(panel,fx,t,{a:1,b:1},{a:1,b:1},a,c)
    assert p["H10_explicit_ND"]==1
    assert p["H10_ECB_Treasury_exact_date_common"]==1
    assert p["H10_ECB_Treasury_funding_exact_date_common"]==1
    assert sum(p["presence_partition_H10_ECB_Treasury_funding"].values())==3
    assert p["H10_level_all_numeric"]["median_index_ticks"]==[1150000,1]
    assert p["actual_capture_only_historical_support"]==0


def test_empty_and_reverse():
    a,b=date(2025,1,6),date(2025,1,7)
    assert r.window({}, {}, {}, {}, {},a,b)["H10_level_all_numeric"]["median_index_ticks"] is None
    with pytest.raises(ValueError):
        r.window({}, {}, {}, {}, {},b,a)
