"""Issuer-display NAV/basis and retrospective USO creation/clearing constraints."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from fractions import Fraction as F

ORDER_DAY=date(2021,11,8)


def require(ok,message):
    if not ok:
        raise ValueError(message)


def money(s:str)->F:
    require(type(s) is str and bool(re.fullmatch(r"(?:0|[1-9][0-9]{0,13})\.[0-9]{2}",s)),
            "explicit USD decimal cents")
    return F(s)


def rounded(s:F,places:int)->F:
    scaled=abs(s)*10**places+F(1,2)
    return (1 if s>=0 else -1)*F(scaled.numerator//scaled.denominator,10**places)


@dataclass(frozen=True)
class PoolDisplay:
    label_day:date
    shares:int
    net_assets_usd:str
    nav_usd:str
    quoted_midpoint_usd:str
    last_trade_usd:str
    disclosed_premium_percent:str
    midpoint_label_minute:int
    scheduled_core_close_minute:int

    def __post_init__(self):
        require(type(self.label_day) is date and type(self.shares) is int and 0<self.shares<=10**12,
                "explicit issuer date and share denominator")
        require(all(money(getattr(self,k))>0 for k in ("net_assets_usd","nav_usd","quoted_midpoint_usd","last_trade_usd")),
                "positive monetary display")
        require(type(self.disclosed_premium_percent) is str and bool(re.fullmatch(
            r"-?(?:0|[1-9][0-9]{0,5})\.[0-9]{2}",self.disclosed_premium_percent)),"signed displayed percentage")
        require(type(self.midpoint_label_minute) is int and type(self.scheduled_core_close_minute) is int
                and 0<=self.midpoint_label_minute<1440 and 0<=self.scheduled_core_close_minute<1440,
                "explicit same-zone clock labels; not measured quote timestamps")


def display_review(d:PoolDisplay)->dict:
    n=money(d.nav_usd)
    mid=money(d.quoted_midpoint_usd)
    last=money(d.last_trade_usd)
    implied=money(d.net_assets_usd)/d.shares
    premium=100*(mid/n-1)
    alternative=100*(last/n-1)
    display=F(d.disclosed_premium_percent)
    clock_gap=d.midpoint_label_minute-d.scheduled_core_close_minute
    return {
        "date_label":d.label_day.isoformat(),
        "implied_nav_from_displayed_net_assets_and_shares":str(implied),
        "nav_display_matches":rounded(implied,2)==n,
        "midpoint_premium_percent_from_displays":str(premium),
        "midpoint_rounded_percent_matches_disclosed":rounded(premium,2)==display,
        "last_trade_premium_counterfactual_percent":str(alternative),
        "last_trade_rounded_percent_matches_disclosed":rounded(alternative,2)==display,
        "midpoint_label_minus_scheduled_core_close_minutes":clock_gap,
        "clock_status":"nominal_label_differs_from_scheduled_core_close" if clock_gap!=0 else
        "equal_labels_not_authentication",
        "actual_synchronized_NAV_and_quote_verified":False,"actual_historical_receipt":None,
        "actual_strategy_return":None,
    }


def futures_notional_check(*,contracts:int,multiplier:int,displayed_price:str,
                           reported_row_amount:str,net_assets_usd:str) -> dict:
    require(type(contracts) is int and 0<abs(contracts)<=10**9
            and type(multiplier) is int and 0<multiplier<=10**6,"explicit signed contracts and contract multiplier")
    require(type(displayed_price) is str and bool(re.fullmatch(r"-?(?:0|[1-9][0-9]{0,7})\.[0-9]{4}",
                                                             displayed_price)),"explicit four-decimal signed price")
    # Observed sponsor row is positive; other signed hypothetical prices are not mapped to its field.
    row=money(reported_row_amount)
    nav=money(net_assets_usd)
    require(nav>0,"positive total net assets")
    value=contracts*multiplier*F(displayed_price)
    return {"orientation":"signed_contract_quantity_times_multiplier_times_price",
            "derived_exposure_notional_usd":str(value),"sponsor_row_amount_matches_notional":value==row,
            "notional_over_net_assets":str(value/nav),
            "futures_accounting_asset_value":None,"complete_nav_reconciliation":None,
            "actual_position_PnL":None,"actual_futures_execution":None}


def documented_2020_state(event_day:date,observer_label:date)->dict:
    """Retrospective November 2021 order findings, never a 2020 point-in-time trading feature."""
    require(type(event_day) is date and type(observer_label) is date and event_day<=observer_label,
            "explicit order/event observation labels")
    require(date(2020,4,1)<=event_day<=date(2020,6,20),"bounded documentary interval")
    if observer_label<=ORDER_DAY:
        return {"event_day":event_day.isoformat(),"observer_label":observer_label.isoformat(),
                "status":"order_not_available_by_conservative_document_date_gate",
                "actual_historical_receipt":None,"retrospective_state":None}
    registration=("status_not_established_for_earlier_dates" if event_day<date(2020,4,21) else
                  "creation_suspended_documented_approximate_dates" if event_day<date(2020,6,12) else
                  "additional_shares_authorized_not_actual_creation" if event_day<date(2020,6,20) else
                  "issuer_announced_creation_offers_not_actual_fills")
    old_fcm=("restriction_not_established_before_oral_notice" if event_day<date(2020,4,22) else
             "oral_notice_reported" if event_day==date(2020,4,22) else
             "written_limit_on_new_creation_funded_futures_reported" if event_day<=date(2020,6,12) else
             "later_limit_status_not_established")
    report_stage=("specific_restriction_not_explicitly_disclosed_in_cited_prior_notices"
                  if date(2020,4,22)<=event_day<date(2020,5,21) else
                  "pre_effective_amendment_reported_not_new_effective_prospectus"
                  if date(2020,5,21)<=event_day<date(2020,6,12) else
                  "amended_registration_and_new_disclosure_reported"
                  if event_day>=date(2020,6,12) else "earlier_disclosure_scope_not_established")
    return {"event_day":event_day.isoformat(),"observer_label":observer_label.isoformat(),
            "status":"retrospective_order_facts_not_as_known",
            "retrospective_state":{
                "creation_registration_state":registration,"original_fcm_state":old_fcm,
                "disclosure_stage":report_stage,
                "benchmark_contract":"May_2020_WTI" if event_day==date(2020,4,1) else
                "June_2020_WTI" if event_day==date(2020,4,20) else None,
                "may_contract_position_zero":True if event_day==date(2020,4,20) else None,
                "redemption_and_secondary_trading_continued_reported":True if event_day==date(2020,4,21) else None,
                "additional_fcm_agreements_reported":2 if event_day>=date(2020,6,9) else
                1 if event_day>=date(2020,5,28) else 0 if event_day==date(2020,5,21) else None,
                "actual_creation_capacity":None,"actual_hedging_capacity":None,"actual_order_fill":None,
                "actual_fund_return":None,"actual_arbitrage":None,
            },"actual_historical_receipt":None}
