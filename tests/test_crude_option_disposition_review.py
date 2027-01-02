from datetime import date, datetime, timedelta

import pytest

from quantai.research.crude_option_disposition_review import (
    compare_hypothetical_claim,
    disposition,
    option_expiry_from_calendar,
)

START = date(2027, 1, 4)
EXPIRY = date(2027, 1, 7)
LAST = date(2027, 1, 12)
CAL = tuple((START+timedelta(days=i), (START+timedelta(days=i)).weekday() < 5) for i in range(9))


def args(**kw):
    return (dict(product="LC", kind="call", position=2, allocated=2, action="exercise",
                 event_day=EXPIRY, announced_expiry=EXPIRY, future_last_trade=LAST,
                 calendar=CAL, future_id="GENERATED-CL", strike_ticks=-500,
                 settlement_reference_ticks=-200) | kw)


def test_third_prior_business_date_not_calendar_day():
    assert option_expiry_from_calendar(CAL, LAST, EXPIRY) == EXPIRY
    assert LAST-EXPIRY == timedelta(days=5)


@pytest.mark.parametrize("bad", [CAL[:-1], CAL[:2]+CAL[3:], CAL[:1]+CAL[:1]+CAL[1:], CAL[:-1]+((LAST, False),)])
def test_missing_duplicate_wrong_terminal_calendar_rejected(bad):
    with pytest.raises(ValueError):
        option_expiry_from_calendar(bad, LAST, EXPIRY)


def test_announced_date_must_match_declared_business_count():
    with pytest.raises(ValueError):
        option_expiry_from_calendar(CAL, LAST, EXPIRY+timedelta(days=1))


@pytest.mark.parametrize(("kind","pos","reference","expected"), [
    ("call", 2, -200, 600000), ("call", -2, -200, -600000),
    ("put", 2, -800, 600000), ("put", -2, -800, -600000),
    ("call", 2, -500, 0), ("put", -2, -200, 0),
    ("call", 2, 0, 1000000), ("put", 2, -500, 0),
])
def test_lc_signed_cash_intrinsic_not_physical(kind, pos, reference, expected):
    r = disposition(**args(kind=kind, position=pos, action="exercise" if pos>0 else "assignment",
                           settlement_reference_ticks=reference))
    assert r["expected_option_exercise_cash_minor"] == expected
    assert r["expected_named_futures_contracts"] == 0
    assert r["all_allocated_option_exercise_cash_minor"] == expected
    assert r["actual_physical_barrels"] is r["actual_settlement_cash_minor"] is None


@pytest.mark.parametrize(("kind", "pos", "expect"), [("call",2,2),("call",-2,-2),
                                                     ("put",2,-2),("put",-2,2)])
@pytest.mark.parametrize("day", [date(2027, 1, 5), EXPIRY])
def test_lo_exercise_into_named_futures_not_barrels_or_cash(kind,pos,expect,day):
    r = disposition(**args(product="LO", kind=kind, position=pos,
                           action="exercise" if pos>0 else "assignment",
                           event_day=day, settlement_reference_ticks=None))
    assert r["expected_named_futures_contracts"] == expect
    assert r["expected_named_future_id"] == "GENERATED-CL"
    assert r["expected_futures_entry_strike_ticks"] == -500
    assert r["expected_option_exercise_cash_minor"] is r["actual_variation_cash_minor"] is None
    assert r["actual_physical_barrels"] is None


def test_lc_no_early_exercise_and_lo_must_use_business_day():
    for variant in (args(event_day=date(2027, 1, 5)),
                    args(product="LO",event_day=date(2027,1,3),settlement_reference_ticks=None),
                    args(product="LO",event_day=EXPIRY+timedelta(days=1),settlement_reference_ticks=None)):
        with pytest.raises(ValueError):
            disposition(**variant)


def test_expire_unexercised_requires_expiry_and_no_reference():
    for style in ("LC","LO"):
        r=disposition(**args(product=style, action="expire_unexercised",settlement_reference_ticks=None))
        assert r["expected_option_exercise_cash_minor"] == r["expected_named_futures_contracts"] == 0
        with pytest.raises(ValueError):
            disposition(**args(product=style, action="expire_unexercised",event_day=date(2027,1,5),
                               settlement_reference_ticks=None))


def test_missing_lc_settlement_and_missing_disposition_count_not_zero():
    r=disposition(**args(settlement_reference_ticks=None,allocated=1))
    assert r["expected_option_exercise_cash_minor"] is None
    assert r["unallocated_contracts"] == 1 and r["all_allocated_named_futures_contracts"] is None
    c = {"option_exercise_cash_minor":0,"named_futures_contracts":0,
         "named_future_id":None,"futures_entry_strike_ticks":None}
    assert compare_hypothetical_claim(r,c)["status"] == "expected_reference_missing"
    assert compare_hypothetical_claim(r,None)["status"] == "claim_missing"


@pytest.mark.parametrize("kw", [{"product":"CL"}, {"action":"assignment"}, {"allocated":3},
                               {"strike_ticks":False}, {"settlement_reference_ticks":False},
                               {"event_day":datetime(2027,1,7)}, {"product":"LO"}])
def test_mismatched_product_action_numeric_and_reference_rejected(kw):
    with pytest.raises(ValueError):
        disposition(**args(**kw))


def test_hypothetical_cash_and_futures_claim_separation():
    c=disposition(**args())
    f=disposition(**args(product="LO",settlement_reference_ticks=None))
    cash={"option_exercise_cash_minor":600000,"named_futures_contracts":0,
          "named_future_id":None,"futures_entry_strike_ticks":None}
    future={"option_exercise_cash_minor":None,"named_futures_contracts":2,
            "named_future_id":"GENERATED-CL","futures_entry_strike_ticks":-500}
    assert compare_hypothetical_claim(c,cash)["status"]=="fictional_claim_matches"
    assert compare_hypothetical_claim(f,future)["status"]=="fictional_claim_matches"
    assert compare_hypothetical_claim(f,cash)["status"]=="fictional_claim_mismatch"
    assert compare_hypothetical_claim(c,future)["status"]=="fictional_claim_mismatch"
    wrong=future | {"named_future_id":"WRONG-CL"}
    assert compare_hypothetical_claim(f,wrong)["status"]=="fictional_claim_mismatch"
    wrong=future | {"futures_entry_strike_ticks":-499}
    assert compare_hypothetical_claim(f,wrong)["status"]=="fictional_claim_mismatch"


def test_claim_boolean_cannot_pass_integer_equality():
    with pytest.raises(ValueError):
        compare_hypothetical_claim(disposition(**args(allocated=1)),{
            "option_exercise_cash_minor":300000,"named_futures_contracts":False,
            "named_future_id":None,"futures_entry_strike_ticks":None})
