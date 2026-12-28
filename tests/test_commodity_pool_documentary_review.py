"""Point-in-time caution for commodity pool displays and retrospective constraint evidence."""
from dataclasses import replace
from datetime import date, datetime
from fractions import Fraction

import pytest

from quantai.research.commodity_pool_documentary_review import (
    PoolDisplay,
    display_review,
    documented_2020_state,
    futures_notional_check,
)


@pytest.fixture
def display():
    return PoolDisplay(date(2026,12,24),100,"10000.00","100.00","99.50","99.00","-0.50",960,780)


def test_nav_midpoint_separate_last_trade_and_nominal_clock(display):
    r=display_review(display)
    assert r["nav_display_matches"]
    assert r["midpoint_rounded_percent_matches_disclosed"]
    assert not r["last_trade_rounded_percent_matches_disclosed"]
    assert Fraction(r["midpoint_premium_percent_from_displays"])==Fraction("-0.5")
    assert r["midpoint_label_minus_scheduled_core_close_minutes"]==180
    assert not r["actual_synchronized_NAV_and_quote_verified"]
    assert r["actual_strategy_return"] is None


def test_rounding_conflict_not_corrected(display):
    r=display_review(replace(display,nav_usd="101.00",disclosed_premium_percent="0.00"))
    assert not r["nav_display_matches"] and not r["midpoint_rounded_percent_matches_disclosed"]


def test_equal_nominal_label_not_synchronized(display):
    r=display_review(replace(display,scheduled_core_close_minute=960))
    assert r["clock_status"]=="equal_labels_not_authentication"
    assert not r["actual_synchronized_NAV_and_quote_verified"]


@pytest.mark.parametrize("changes",[
    {"label_day":datetime(2026,12,24)},{"shares":0},{"shares":True},{"shares":100.0},
    {"net_assets_usd":"10000"},{"nav_usd":"0.00"},{"nav_usd":"100.000"},
    {"quoted_midpoint_usd":"-1.00"},{"last_trade_usd":"NaN"},
    {"disclosed_premium_percent":"-0.505"},{"disclosed_premium_percent":-.50},
    {"midpoint_label_minute":1440},{"scheduled_core_close_minute":-1},{"midpoint_label_minute":True},
])
def test_invalid_display_rejected(display,changes):
    with pytest.raises(ValueError):
        replace(display,**changes)


def test_notional_not_book_asset():
    r=futures_notional_check(contracts=20,multiplier=1000,displayed_price="50.0000",
                             reported_row_amount="1000000.00",net_assets_usd="2000000.00")
    assert r["sponsor_row_amount_matches_notional"] and r["notional_over_net_assets"]=="1/2"
    assert r["complete_nav_reconciliation"] is None and r["futures_accounting_asset_value"] is None
    assert r["actual_position_PnL"] is None


def test_signed_futures_display_no_silent_abs():
    r=futures_notional_check(contracts=20,multiplier=1000,displayed_price="-20.0000",
                             reported_row_amount="400000.00",net_assets_usd="2000000.00")
    assert r["derived_exposure_notional_usd"]=="-400000"
    assert not r["sponsor_row_amount_matches_notional"]


@pytest.mark.parametrize("changes",[
    {"contracts":True},{"contracts":0},{"multiplier":0},{"displayed_price":"50.00"},
    {"reported_row_amount":"1000000"},{"net_assets_usd":"0.00"},
])
def test_invalid_notional_inputs(changes):
    p=dict(contracts=20,multiplier=1000,displayed_price="50.0000",
           reported_row_amount="1000000.00",net_assets_usd="2000000.00")
    p.update(changes)
    with pytest.raises(ValueError):
        futures_notional_check(**p)


@pytest.mark.parametrize("observer",[date(2020,4,22),date(2021,11,7),date(2021,11,8)])
def test_no_retrospective_order_feature_before_or_same_date(observer):
    r=documented_2020_state(date(2020,4,22),observer)
    assert r["retrospective_state"] is None
    assert r["actual_historical_receipt"] is None


def test_specific_contract_not_generic_front_month():
    a=documented_2020_state(date(2020,4,1),date(2021,11,9))["retrospective_state"]
    b=documented_2020_state(date(2020,4,20),date(2021,11,9))["retrospective_state"]
    assert a["benchmark_contract"]=="May_2020_WTI"
    assert b["benchmark_contract"]=="June_2020_WTI" and b["may_contract_position_zero"]
    assert b["actual_fund_return"] is None


def test_creation_suspension_not_secondary_trading_halt():
    r=documented_2020_state(date(2020,4,21),date(2021,11,9))["retrospective_state"]
    assert r["creation_registration_state"]=="creation_suspended_documented_approximate_dates"
    assert r["redemption_and_secondary_trading_continued_reported"]
    assert r["actual_creation_capacity"] is None and r["actual_order_fill"] is None


def test_separate_oral_written_and_later_disclosure():
    states=[documented_2020_state(date.fromisoformat(s),date(2021,11,9))["retrospective_state"]
            for s in ("2020-04-22","2020-04-23","2020-05-21","2020-06-12","2020-06-20")]
    assert states[0]["original_fcm_state"]=="oral_notice_reported"
    assert states[1]["original_fcm_state"]=="written_limit_on_new_creation_funded_futures_reported"
    assert states[2]["disclosure_stage"]=="pre_effective_amendment_reported_not_new_effective_prospectus"
    assert states[3]["creation_registration_state"]=="additional_shares_authorized_not_actual_creation"
    assert states[4]["creation_registration_state"]=="issuer_announced_creation_offers_not_actual_fills"
    assert states[3]["additional_fcm_agreements_reported"]==2
    assert all(s["actual_hedging_capacity"] is None for s in states)


@pytest.mark.parametrize(("event","observer"),[
    (date(2020,3,31),date(2021,11,9)),(date(2020,6,21),date(2021,11,9)),
    (date(2020,4,22),date(2020,4,21)),(datetime(2020,4,22),date(2021,11,9)),
])
def test_invalid_documentary_date(event,observer):
    with pytest.raises(ValueError):
        documented_2020_state(event,observer)


def test_actual_issuer_snapshot_requires_pinned_private_input(tmp_path):
    from scripts.audit_uso_documentary_basis import audit, read_private_display
    f=tmp_path/"fake.json"
    f.write_text("{}")
    with pytest.raises(ValueError,match="exact private"):
        read_private_display(f)
    with pytest.raises(ValueError,match="exact private"):
        audit(f)
    with pytest.raises(FileNotFoundError):
        audit(tmp_path/"absent.json")
