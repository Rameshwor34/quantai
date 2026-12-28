"""Bounded first-quarter Treasury FRN issuance/reopening arithmetic (31 CFR 356 App. B)."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction as F

from quantai.research.treasury_coupon import round_cash

ONE=timedelta(days=1)


def require(ok,message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class BillAuction:
    auction:date
    issue:date
    maturity:date
    discount_percent:F

    def __post_init__(self):
        require(all(type(d) is date for d in (self.auction,self.issue,self.maturity))
                and self.auction<self.issue<self.maturity and 80<=(self.maturity-self.issue).days<=100,
                "explicit bounded 13-week bill auction and actual term")
        require(type(self.discount_percent) is F and 0<=self.discount_percent<=25,
                "exact nonnegative bank-discount percent")

    def index_percent(self)->F:
        days=(self.maturity-self.issue).days
        return round_cash(self.discount_percent/(1-self.discount_percent*days/36000),9)


def preceding_business_days(settlement:date,closed:frozenset[date])->tuple[date,date]:
    require(type(settlement) is date and type(closed) is frozenset
            and all(type(d) is date and d.weekday()<5 for d in closed)
            and settlement.weekday()<5 and settlement not in closed,"explicit open settlement calendar")
    found=[]
    cur=settlement
    while len(found)<2:
        cur-=ONE
        if cur.weekday()<5 and cur not in closed:
            found.append(cur)
    return found[1],found[0]


def effective_schedule(bills:tuple[BillAuction,...],expected_dates:frozenset[date],
                       settlements:tuple[date,...],closed:frozenset[date])->dict[date,BillAuction]:
    require(type(bills) is tuple and 0<len(bills)<=100 and all(type(b) is BillAuction for b in bills),
            "explicit bounded actual auction cohort")
    dates=tuple(b.auction for b in bills)
    require(type(expected_dates) is frozenset and set(dates)==expected_dates
            and dates==tuple(sorted(set(dates))),"exact expected auction dates; no missing or duplicate reset")
    require(type(settlements) is tuple and settlements==tuple(sorted(set(settlements))),
            "strict ordered known settlement dates")
    locks=[(preceding_business_days(s,closed)[0],s) for s in settlements]
    require(all(a[1]<b[0] for a,b in zip(locks,locks[1:])),"nonoverlapping lockout windows required")
    schedule={}
    for b in bills:
        effective=b.auction+ONE
        for lo,settlement in locks:
            if lo<=effective<=settlement:
                effective=settlement+ONE
        require(effective not in schedule,"multiple effective resets require separate source confirmation")
        schedule[effective]=b
    return schedule


def active_bill(schedule:dict[date,BillAuction],day:date)->BillAuction:
    require(type(day) is date,"explicit calendar accrual day")
    prior=[d for d in schedule if d<=day]
    require(bool(prior),"missing prior available auction reset")
    return schedule[max(prior)]


def daily_interest_per100(index_percent:F,spread_percent:F)->F:
    require(type(index_percent) is F and 0<=index_percent<=30 and
            type(spread_percent) is F and -5<=spread_percent<=5,"explicit bounded index and spread percent")
    return round_cash(max(index_percent+spread_percent,F(0))/360,9)


def accrued_interest(schedule:dict[date,BillAuction],start:date,end:date,spread_percent:F)->F:
    require(type(start) is date and type(end) is date and start<=end and (end-start).days<=100,
            "bounded first-quarter accrual dates")
    require(type(spread_percent) is F and -5<=spread_percent<=5,"exact spread")
    return sum((daily_interest_per100(active_bill(schedule,start+i*ONE).index_percent(),spread_percent)
                for i in range((end-start).days)),F(0))


def payments(dated:date,maturity:date)->tuple[date,...]:
    require(type(dated) is date and type(maturity) is date and dated.day==calendar.monthrange(dated.year,dated.month)[1],
            "explicit calendar-month-end dated anchor")
    result=[]
    for i in range(1,9):
        y,m=divmod(dated.year*12+dated.month-1+3*i,12)
        m+=1
        result.append(date(y,m,calendar.monthrange(y,m)[1]))
    require(result[-1]==maturity,"exact regular two-year FRN maturity")
    return tuple(result)


def projected_price(*,dated:date,maturity:date,settlement:date,
                    index_percent:F,spread_percent:F,discount_margin_percent:F,accrued_per100:F)->dict:
    """Auction projected constant index, not a yield curve or future realized coupon."""
    pay=payments(dated,maturity)
    require(type(settlement) is date and dated<=settlement<pay[0],"bounded first coupon period")
    require(type(accrued_per100) is F and 0<=accrued_per100<=10
            and accrued_per100*10**9==int(accrued_per100*10**9),"nine-decimal accrued amount")
    require(type(discount_margin_percent) is F and -5<=discount_margin_percent<=5,"explicit exact discount margin")
    daily=daily_interest_per100(index_percent,spread_percent)
    pv=F(0)
    product=F(1)
    no_round_pv=F(0)
    no_round_product=F(1)
    for i,(a,b) in enumerate(zip((settlement,*pay[:-1]),pay,strict=True)):
        n=(b-a).days
        cf=daily*n+(100 if i==7 else 0)+(accrued_per100 if i==0 else 0)
        raw_factor=1+(index_percent+discount_margin_percent)*n/36000
        require(raw_factor>0,"nonpositive discount factor")
        factor=round_cash(raw_factor,9)
        require(factor>0,"rounded nonpositive discount factor")
        product*=factor
        pv+=cf/product
        no_round_product*=raw_factor
        no_round_pv+=cf/no_round_product
    clean=round_cash(pv-accrued_per100,6)
    return {"clean_per100":clean,"dirty_pv_display_per100":round_cash(pv,6),
            "conditional_invoice_from_displayed_clean_plus_accrued":clean+accrued_per100,
            "unrounded_factor_clean_display_counterfactual":round_cash(no_round_pv-accrued_per100,6),
            "accrued_per100":accrued_per100,"daily_projected_coupon_per100":daily,
            "actual_future_coupon":None,"actual_investor_settlement":None,"actual_historical_receipt":None}
