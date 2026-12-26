from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from quantai.data.cftc_position_source import Row
from quantai.research import treasury_cftc_regime_coverage as m


def table(days):
    nom={d:{"10 Yr":Decimal("3.00"),"2 Yr":Decimal("4.00")} for d in days}
    bill={d:{"13 WEEKS COUPON EQUIVALENT":Decimal("3.01"),
             "13 WEEKS BANK DISCOUNT":Decimal("2.99")} for d in days}
    return nom,bill


@pytest.mark.parametrize("x,group",[(99,"below_1pct"),(100,"1_to_below_3pct"),(299,"1_to_below_3pct"),(300,"at_least_3pct")])
def test_exact_regime(x,group):
    assert m.regime(x)==group


@pytest.mark.parametrize("value,expected",[(Decimal("-0.01"),-1),(Decimal("0.00"),0),(None,None),(Decimal("2.51"),251)])
def test_bp_units(value,expected):
    assert m.bp(value)==expected


def test_quote_convention_and_strict_midnight():
    d=date(2024,1,2)
    e=d+timedelta(days=1)
    n,b=table([d,e,date(2024,1,5)])
    ctx=m.TreasuryContext(n,b)
    issue=datetime(2024,1,4,5,tzinfo=UTC)  # Jan 3 +1d NY midnight exact; excluded
    status,x=ctx.lookup(issue,1,7)
    assert status=="supported" and x["label"]==d
    status,y=ctx.lookup(issue+timedelta(microseconds=1),1,7)
    assert status=="supported" and y["label"]==e
    assert y["coupon_regime"]=="at_least_3pct"
    assert y["discount_regime"]=="1_to_below_3pct"
    assert y["curve_inverted"]


def test_age_caps_and_no_future():
    days=[date(2024,1,1),date(2024,1,20)]
    n,b=table(days)
    ctx=m.TreasuryContext(n,b)
    issue=datetime(2024,1,10,0,tzinfo=UTC)
    assert ctx.lookup(issue,1,7)[0]=="latest_label_stale"
    assert ctx.lookup(issue,1,10)[0]=="supported"
    assert ctx.lookup(datetime(2024,1,1,0,tzinfo=UTC),1,7)[0]=="no_prior_source_label"
    assert ctx.lookup(datetime(2025,1,7,0,tzinfo=UTC),1,10)[0]=="outside_archive_as_of_local_date"


def test_missing_exact_label_no_fallback():
    days=[date(2024,1,2),date(2024,1,3),date(2024,1,5)]
    n,b=table(days)
    del b[days[1]]
    ctx=m.TreasuryContext(n,b)
    issue=datetime(2024,1,5,0,tzinfo=UTC)
    assert ctx.lookup(issue,1,7)[0]=="no_same_label_bill_row"
    n,b=table(days)
    b[days[1]]["13 WEEKS BANK DISCOUNT"]=None
    assert m.TreasuryContext(n,b).lookup(issue,1,7)[0]=="missing_exact_leg"


def test_bad_clock_and_lag():
    n,b=table([date(2024,1,1)])
    ctx=m.TreasuryContext(n,b)
    with pytest.raises(ValueError):
        ctx.lookup(datetime(2024,1,1),1,7)
    with pytest.raises(ValueError):
        ctx.lookup(datetime(2024,1,1,tzinfo=UTC),0,7)


def row(d,oi=100,code="133741",units="FIXTURE"):
    return Row(d,code,"FIXTURE",("CME","00","133"),units,oi,{},(0,0,0,0),0)


def test_weekly_exact_outcome_and_prior_proxy_chain():
    d=date(2024,2,6)
    panel={d-timedelta(days=7*i):row(d-timedelta(days=7*i),v) for i,v in enumerate((120,100,80,70))}
    assert m.weekly_record(panel,d)==("supported",20*m.SCALE)
    del panel[d-timedelta(days=14)]
    assert m.weekly_record(panel,d)==("missing_exact_week_chain",None)
    assert m.weekly_record({},date(2026,12,14))[0]=="not_registered_weekly_target"


def test_weekly_identity_and_missing_data():
    d=date(2024,2,6)
    panel={d-timedelta(days=7*i):row(d-timedelta(days=7*i)) for i in range(4)}
    old=d-timedelta(days=21)
    panel[old]=row(old,units="OTHER")
    assert m.weekly_record(panel,d)[0]=="noncomparable_or_unreconciled_chain"


def test_regime_cells_paired_and_suppressed():
    d=date(2020,1,1)
    vals={d:100}
    contexts={d:{"coupon_regime":"below_1pct","discount_regime":"at_least_3pct","curve_inverted":True,"age":2}}
    x=m.regime_cells(vals,contexts)
    assert x["coupon_regime_cells"]["below_1pct"]=={"targets":1,"suppressed":True}
    assert x["bill_convention_regime_disagreement"]==1
    with pytest.raises(ValueError):
        m.regime_cells(vals,{})


def test_full_study_common_support_no_pool():
    days=[date(2020,1,7)+timedelta(days=7*i) for i in range(30)]
    axes={y:() for y in m.YEARS}
    axes[2020]=tuple(days)
    rows=[row(d,100+i,c) for c in m.CODES for i,d in enumerate(days) if c!="133742" or i>=2]
    from datetime import date as day_type
    nd=[day_type(2019,12,20)+timedelta(days=i) for i in range(250)]
    n,b=table(nd)
    x=m.study(rows,axes,m.TreasuryContext(n,b))["2019-2021"]
    assert x["core_three_cftc_only_targets"]==27
    assert x["all_four_cftc_only_targets"]==25
    assert x["all_scenarios_four_code_targets"]<=25


def test_missing_source(tmp_path):
    with pytest.raises((ValueError,OSError)):
        m.receipt_bytes(tmp_path,tmp_path,tmp_path)
