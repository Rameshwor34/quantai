"""Calendar, vintage and exact DVP subset accounting tests; no raw external data."""
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

import pytest

from quantai.research.sofr_methodology_vintage_review import (
    FictionalDvpTrade,
    compare_indicative,
    fictional_trim_review,
    methodology_label,
)


def test_actual_notice_boundary():
    a=methodology_label(date(2024,11,21),date(2024,11,22))
    b=methodology_label(date(2024,11,22),date(2024,11,25))
    assert a["official_method"]=="original_official_method"
    assert b["official_method"]=="modified_official_method"
    assert a["planned_update_label_not_verified"]
    assert not b["planned_update_label_not_verified"]
    assert a["actual_publication_utc"] is None and b["actual_historical_receipt"] is None


def test_indicative_span_not_revised_official_rate():
    a=methodology_label(date(2024,6,28),date(2024,7,1))
    b=methodology_label(date(2024,7,1),date(2024,7,2))
    assert a["indicative_workbook_label_in_captured_span"]
    assert not b["indicative_workbook_label_in_captured_span"]
    assert b["planned_update_label_not_verified"]
    assert a["official_method"]==b["official_method"]


@pytest.mark.parametrize(("effective","published"),[
    (date(2024,11,22),date(2024,11,22)),(date(2024,11,22),date(2024,11,21)),
    (date(2024,11,22),date(2024,11,23)),(date(2024,11,23),None),
    (datetime(2024,11,22),None),("2024-11-22",None),
    (date(2024,11,21),"2024-11-22"),(date(2024,11,22),datetime(2024,11,25)),
])
def test_invalid_method_label_rejected(effective,published):
    with pytest.raises(ValueError):
        methodology_label(effective,published)


def test_exact_common_support():
    a,b,c,d,e=(date(2024,6,i) for i in (24,25,26,27,28))
    r=compare_indicative({a:500,b:501,c:502,d:500},{a:502,b:500,c:502,e:503})
    assert (r["matched"],r["official_only"],r["indicative_only"])==(3,1,1)
    assert (r["higher"],r["lower"],r["same"])==(1,1,1)
    assert (r["min_delta_bp"],r["max_delta_bp"])==(-1,2)
    assert r["mean_signed_delta_bp"]=="1/3"
    assert r["mean_absolute_delta_bp"]=="1"
    assert r["median_delta_bp"]=="0"
    assert not r["official_fixing_substituted"] and not r["official_fixing_revision_history_verified"]
    assert r["actual_funding_cost"] is None and r["actual_historical_receipt"] is None


def test_no_common_missing_is_not_zero():
    r=compare_indicative({date(2024,6,27):500},{date(2024,6,28):0})
    assert r["matched"]==0
    assert r["mean_signed_delta_bp"] is None and r["mean_absolute_delta_bp"] is None
    assert r["min_delta_bp"] is None and r["max_delta_bp"] is None


@pytest.mark.parametrize("panel",[
    {},{date(2024,7,1):500},{date(2024,6,29):500},{date(2019,1,1):500},
    {date(2024,6,28):500.0},{date(2024,6,28):True},{date(2024,6,28):10001},
    {date(2024,6,28):None},{datetime(2024,6,28):500},{"2024-06-28":500},
])
def test_reject_unknown_or_out_of_scope_cohort(panel):
    with pytest.raises(ValueError):
        compare_indicative({date(2024,6,28):500},panel)


def test_exact_tied_trim_after_affiliate_exclusion():
    trades=[FictionalDvpTrade("A",480,10,False),FictionalDvpTrade("B",490,12,False),
            FictionalDvpTrade("C",490,18,False),FictionalDvpTrade("D",500,60,False),
            FictionalDvpTrade("E",470,15,True)]
    r=fictional_trim_review(trades)
    assert r["old_threshold_bp"]==490
    assert Fraction(r["old_removed_share"])==Fraction(5,23)
    assert r["new_affiliate_excluded_units"]==15
    assert r["new_eligible_before_trim_units"]==100
    assert Fraction(r["new_trim_share"])==Fraction(1,5)
    assert r["new_tie_fraction"]=="1/3"
    assert r["new_trim_removed_by_id"]=={"A":"10","B":"4","C":"6","D":"0"}
    assert r["new_retained_units"]=="80"
    assert r["actual_transaction_level_SOFR"] is None
    assert fictional_trim_review(list(reversed(trades)))==r


def test_all_tied_pro_rata_and_signed_rate():
    r=fictional_trim_review([FictionalDvpTrade("X",-20,3,False),FictionalDvpTrade("Y",-20,7,False)])
    assert r["old_removed_units"]=="0"
    assert r["new_threshold_bp"]==-20
    assert r["new_trim_removed_by_id"]=={"X":"3/5","Y":"7/5"}
    assert r["new_target_removed_units"]=="2"


def test_dvp_volume_not_trade_count():
    r=fictional_trim_review([FictionalDvpTrade("X",100,95,False),FictionalDvpTrade("Y",200,5,False)])
    assert r["new_threshold_bp"]==100
    assert r["new_trim_removed_by_id"]=={"X":"20","Y":"0"}
    assert r["new_retained_units"]=="80"


@pytest.mark.parametrize("values",[
    ("",100,1,False),("x",True,1,False),("x",1,0,False),("x",1,1.0,False),
    ("x",1,-1,False),("x",10001,1,False),("x",1,1,None),("x",1,1,0),
])
def test_invalid_fictional_trade(values):
    with pytest.raises(ValueError):
        FictionalDvpTrade(*values)


def test_missing_eligible_or_duplicate_trades():
    x=FictionalDvpTrade("X",100,20,True)
    y=FictionalDvpTrade("Y",100,20,False)
    for cohort in ([],[x],[y,y],[object()],(y,)):
        with pytest.raises(ValueError):
            fictional_trim_review(cohort)


@pytest.mark.parametrize(("raw","bp","residual"),[
    ("1.55",155,"0"),("1.5500000000000004",155,"4e-16"),("-0.050000000000000003",-5,"3e-18"),
    ("0.00",0,"0"),("0.009999999999999999",1,"1e-18"),
])
def test_source_display_serialization(raw,bp,residual):
    from scripts.audit_sofr_methodology_vintage import display_rate
    result,delta=display_rate(Decimal(raw))
    assert result==bp and delta==Decimal(residual)


@pytest.mark.parametrize("raw",["1.555","1.550001","NaN","Infinity","101.00"])
def test_real_precision_or_nonfinite_refused(raw):
    from scripts.audit_sofr_methodology_vintage import display_rate
    with pytest.raises(ValueError):
        display_rate(Decimal(raw))


def test_pin_refuses_modified_or_unbounded_data(tmp_path):
    from scripts.audit_sofr_methodology_vintage import pinned
    p=tmp_path/"fake.xlsx"
    p.write_bytes(b"test")
    import hashlib
    expected=hashlib.sha256(b"test").hexdigest()
    assert pinned(p,expected,4)==b"test"
    with pytest.raises(ValueError):
        pinned(p,expected,3)
    with pytest.raises(ValueError):
        pinned(p,"0"*64,4)
