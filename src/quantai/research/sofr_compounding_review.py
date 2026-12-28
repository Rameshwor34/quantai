"""Backward-looking ACT/360 SOFR reference compounding with explicit market closures."""
from __future__ import annotations

from datetime import date, timedelta
from fractions import Fraction

ONE=timedelta(days=1)


def require(ok,message):
    if not ok:
        raise ValueError(message)


def expected_business_dates(start:date,end:date,closed:frozenset[date])->set[date]:
    require(type(start) is date and type(end) is date and start<=end
            and (end-start).days<=3660,"bounded explicit calendar")
    require(type(closed) is frozenset and all(type(d) is date and start<=d<=end and d.weekday()<5 for d in closed),
            "explicit full-close weekdays within supplied calendar")
    return {start+i*ONE for i in range((end-start).days+1)
            if (start+i*ONE).weekday()<5 and start+i*ONE not in closed}


def validate_rates(rates:dict[date,int],business:set[date]):
    require(type(business) is set and bool(business) and all(type(d) is date and d.weekday()<5 for d in business),
            "explicit expected business-date set")
    require(type(rates) is dict and rates.keys()==business,
            "missing or extra expected business-day fixing; not a holiday inference")
    require(all(type(k) is date and type(v) is int and -10000<=v<=10000 for k,v in rates.items()),
            "explicit signed annual basis-point fixing")


def compound_reference(rates:dict[date,int], business:set[date],start:date,end:date)->dict:
    validate_rates(rates,business)
    require(type(start) is date and type(end) is date and min(business)<=start<end<=max(business)
            and end in business, "end is business label; start must be covered")
    factor=Fraction(1)
    naive=Fraction(1)
    segments=[]
    dates=sorted(business)
    for a,b in zip(dates,dates[1:]):
        lo,hi=max(a,start),min(b,end)
        if lo>=hi:
            continue
        n=(hi-lo).days
        daily=Fraction(rates[a],10000*360)
        require(1+n*daily>0,"nonpositive compound factor")
        factor*=1+n*daily
        naive*=(1+daily)**n
        segments.append((a,lo,hi,n))
    days=(end-start).days
    require(sum(x[3] for x in segments)==days,"incomplete calendar coverage")
    scale=Fraction(36000,days)  # ann. percent, not fractional return
    return {"start":start,"end":end,"days":days,"factor":factor,
            "annualized_percent":(factor-1)*scale,
            "incorrect_calendar_day_compound_annualized_percent":(naive-1)*scale,
            "segments":segments,"actual_historical_receipt":None,"executed_funding_cost":None}


def rounded_half_up(value:Fraction,places:int)->Fraction:
    require(type(value) is Fraction and type(places) is int and 0<=places<=12,"exact bounded rounding")
    scaled=abs(value)*10**places+Fraction(1,2)
    return (-1 if value<0 else 1)*Fraction(scaled.numerator//scaled.denominator,10**places)


def index_ratio_bounds(start_index:Fraction,end_index:Fraction,days:int)->dict:
    require(type(start_index) is Fraction and type(end_index) is Fraction
            and start_index*10**8==int(start_index*10**8) and end_index*10**8==int(end_index*10**8)
            and start_index>Fraction(1,2*10**8) and end_index>Fraction(1,2*10**8)
            and type(days) is int and 0<days<=3660,"positive index points exactly displayed at 8 decimals")
    half=Fraction(1,2*10**8)
    return {"display_ratio":end_index/start_index,
            "lower_factor":(end_index-half)/(start_index+half),
            "upper_factor":(end_index+half)/(start_index-half),
            "display_ratio_annualized_percent":(end_index/start_index-1)*Fraction(36000,days),
            "actual_historical_receipt":None}
