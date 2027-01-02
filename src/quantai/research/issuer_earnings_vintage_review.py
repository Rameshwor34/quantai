"""Retrospective public issuer earnings display vintages, not SEC tagged fact admission."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

MONEY_FIELDS=("net_sales","total_revenue","cost_of_sales","gross_margin","operating_income",
              "pretax_income","tax_contribution","net_income")


def require(ok,message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class EarningsDisplay:
    issuer:str
    start:date
    end:date
    weeks:int
    document_day:date
    vintage:str
    net_sales:int
    total_revenue:int
    cost_of_sales:int
    gross_margin:int
    operating_income:int
    pretax_income:int
    tax_contribution:int
    net_income:int
    diluted_eps:str

    def __post_init__(self):
        require(type(self.issuer) is str and bool(re.fullmatch(r"[A-Z0-9_-]{1,32}",self.issuer)),
                "explicit issuer identity")
        require(type(self.start) is date and type(self.end) is date and type(self.document_day) is date
                and type(self.weeks) is int and self.weeks in {13,14,26,39,52,53}
                and (self.end-self.start).days+1==self.weeks*7 and self.end<self.document_day,
                "explicit exact fiscal period and later public document label")
        require(self.vintage in {"original_display","later_revised_comparative","current_with_catchup"},
                "explicit documentary vintage")
        require(all(type(getattr(self,k)) is int and abs(getattr(self,k))<=10**9 for k in MONEY_FIELDS),
                "exact displayed signed USD million integers")
        require(0<self.net_sales<=self.total_revenue and self.cost_of_sales>=0,
                "positive net sales denominator and nonnegative expense magnitude")
        require(type(self.diluted_eps) is str and bool(re.fullmatch(r"-?(?:0|[1-9][0-9]{0,6})\.[0-9]{2}",
                                                                   self.diluted_eps)),
                "explicit displayed diluted USD/share")


def display_review(d:EarningsDisplay)->dict:
    residuals={"gross_minus_sales_less_cost":d.gross_margin-(d.net_sales-d.cost_of_sales),
               "net_minus_pretax_plus_tax":d.net_income-(d.pretax_income+d.tax_contribution)}
    # Each of three independently rounded million displays admits ±0.5m; do not overwrite values.
    return {"unit":"USD_million_displayed","gross_margin_percent":str(Fraction(100*d.gross_margin,d.net_sales)),
            "operating_margin_percent":str(Fraction(100*d.operating_income,d.total_revenue)),
            "net_margin_percent":str(Fraction(100*d.net_income,d.total_revenue)),
            "arithmetic_residuals":residuals,
            "compatible_with_individual_million_rounding":{k:abs(v)<=Fraction(3,2) for k,v in residuals.items()},
            "actual_historical_receipt":None,"actual_tagged_fact":None}


def revision_comparison(old:EarningsDisplay,new:EarningsDisplay)->dict:
    require((old.issuer,old.start,old.end,old.weeks)==(new.issuer,new.start,new.end,new.weeks)
            and old.document_day<new.document_day,"same issuer and exact period, strictly later source")
    require(old.vintage=="original_display" and new.vintage=="later_revised_comparative",
            "compare original and later revised comparative; not equivalent to a formal amendment")
    deltas={k:getattr(new,k)-getattr(old,k) for k in MONEY_FIELDS}
    return {
        "period_end":old.end.isoformat(),"weeks":old.weeks,
        "original_document":old.document_day.isoformat(),"later_document":new.document_day.isoformat(),
        "signed_amount_differences_USD_million":deltas,
        "gross_margin_rate_difference_bp":str(Fraction(new.gross_margin*10000,new.net_sales)
                                              -Fraction(old.gross_margin*10000,old.net_sales)),
        "diluted_eps_difference_displayed":str(Fraction(new.diluted_eps)-Fraction(old.diluted_eps)),
        "formal_SEC_amendment_verified":False,
        "exact_unrounded_financial_revision":None,"actual_historical_receipt":None,
        "actual_earnings_surprise_vs_consensus":None}


def available_label(d:EarningsDisplay,evaluation_day:date)->dict:
    require(type(evaluation_day) is date,"explicit evaluation date")
    status=("before_observed_document_label" if evaluation_day<d.document_day else
            "same_date_intraday_order_unknown" if evaluation_day==d.document_day else
            "later_than_observed_document_not_actual_receipt")
    return {"status":status,"actual_historical_availability_verified":False,
            "actual_historical_receipt":None}


def period_bridge(ytd:EarningsDisplay,quarter:EarningsDisplay,annual:EarningsDisplay)->dict:
    require(ytd.issuer==quarter.issuer==annual.issuer and ytd.vintage==quarter.vintage==annual.vintage,
            "same issuer and explicit display vintage category")
    require(ytd.weeks==39 and quarter.weeks in {13,14} and annual.weeks==ytd.weeks+quarter.weeks
            and ytd.start==annual.start and ytd.end+timedelta(days=1)==quarter.start
            and quarter.end==annual.end,"exact disjoint contiguous fiscal spans")
    residuals={k:getattr(annual,k)-getattr(ytd,k)-getattr(quarter,k) for k in MONEY_FIELDS}
    return {"weeks":annual.weeks,"latest_observed_document_label":max(ytd.document_day,quarter.document_day,
                                                                     annual.document_day).isoformat(),
            "annual_minus_sum_ytd_and_quarter_USD_million":residuals,
            "compatible_with_individual_million_rounding":{k:abs(v)<=Fraction(3,2) for k,v in residuals.items()},
            "diluted_eps_bridge":None,"actual_historical_receipt":None}


def catchup_timing_review(d:EarningsDisplay,total_adjustment:int,prior_period_portion:int)->dict:
    require(d.vintage=="current_with_catchup","explicit source-described catchup quarter")
    require(type(total_adjustment) is int and type(prior_period_portion) is int
            and 0<=prior_period_portion<=total_adjustment<=d.cost_of_sales,
            "explicit ordered displayed expense amounts")
    return {"reported_cost_of_sales":d.cost_of_sales,"reported_gross_margin":d.gross_margin,
            "documented_approximate_total_adjustment":total_adjustment,
            "documented_approximate_prior_period_portion":prior_period_portion,
            "conditional_own_quarter_adjustment_portion":total_adjustment-prior_period_portion,
            "conditional_cost_if_prior_charge_separated":d.cost_of_sales-prior_period_portion,
            "conditional_gross_if_prior_charge_separated":d.gross_margin+prior_period_portion,
            "conditional_gross_margin_rate_effect_bp":str(Fraction(prior_period_portion*10000,d.net_sales)),
            "actual_revised_quarter_net_income":None,"prior_quarter_allocation":None,
            "actual_historical_receipt":None}
