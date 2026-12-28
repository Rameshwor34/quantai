"""Documentary ADR ratio and per-share basis bridges; not executable arbitrage."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from fractions import Fraction as F
from zoneinfo import ZoneInfo


def require(ok,message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class RatioChange:
    ordinary_split:F
    old_ordinary_per_ads:int
    new_ordinary_per_ads:int
    record:date
    effective:date
    notice:date
    supported_through:date

    def __post_init__(self):
        require(type(self.ordinary_split) is F and self.ordinary_split>0
                and type(self.old_ordinary_per_ads) is int and self.old_ordinary_per_ads>0
                and type(self.new_ordinary_per_ads) is int and self.new_ordinary_per_ads>0,
                "explicit positive split and ratio")
        require(all(type(x) is date for x in (self.notice,self.record,self.effective,self.supported_through))
                and self.notice<self.record<self.effective<=self.supported_through,"notice, record and effective chronology")

    def ratio_on(self,day:date)->int:
        require(type(day) is date and self.notice<=day<=self.supported_through,"bounded documentary ratio label")
        return self.old_ordinary_per_ads if day<self.effective else self.new_ordinary_per_ads

    def bridge(self,hypothetical_ads:int)->dict:
        require(type(hypothetical_ads) is int and 0<hypothetical_ads<=1_000_000,"explicit hypothetical ADS units")
        pre=hypothetical_ads*self.old_ordinary_per_ads
        post=pre*self.ordinary_split
        return {"ordinary_pre":pre,"ordinary_post":str(post),
                "hypothetical_ads_equivalent_post":str(post/self.new_ordinary_per_ads),
                "ratio_offset_preserves_ads_quantity":post/self.new_ordinary_per_ads==hypothetical_ads,
                "actual_holder_units":None,"actual_depositary_settlement":None}


@dataclass(frozen=True)
class OrdinaryDividend:
    record:date
    declared:date
    effective:date
    jpy_per_record_basis_ordinary:F
    basis:str

    def __post_init__(self):
        require(all(type(d) is date for d in (self.record,self.declared,self.effective))
                and self.record<=self.declared<=self.effective,"distinct record, declaration and payment labels")
        require(type(self.jpy_per_record_basis_ordinary) is F and self.jpy_per_record_basis_ordinary>=0,
                "exact nonnegative JPY per recorded ordinary share")
        require(self.basis in ("pre_split","post_split"),"explicit share basis")


def conditional_gross_entitlement(change:RatioChange,d:OrdinaryDividend)->dict:
    pre=d.record<change.effective
    require(d.basis==("pre_split" if pre else "post_split"),"record-date share basis mismatch")
    gross=d.jpy_per_record_basis_ordinary*change.ratio_on(d.record)
    return {"record":d.record.isoformat(),"declared":d.declared.isoformat(),
            "domestic_effective_payment_label":d.effective.isoformat(),
            "ordinary_per_ads_on_record":change.ratio_on(d.record),
            "normalized_post_split_jpy_per_ordinary":str(d.jpy_per_record_basis_ordinary/change.ordinary_split if pre
                                                        else d.jpy_per_record_basis_ordinary),
            "conditional_gross_jpy_per_ads":str(gross),
            "actual_ads_record_date":None,"actual_ads_payment_date":None,"actual_fx_execution":None,
            "actual_depositary_fee_or_withholding":None,"actual_holder_cash_usd":None}


@dataclass(frozen=True)
class ReferenceFx:
    effective:date
    weekly_document:date
    jpy_per_usd:F|None

    def __post_init__(self):
        require(type(self.effective) is date and type(self.weekly_document) is date
                and self.effective<self.weekly_document,"separate later weekly archive publication label")
        require(self.jpy_per_usd is None or (type(self.jpy_per_usd) is F and self.jpy_per_usd>0),
                "explicit JPY per USD or unavailable reference")


def gross_reference_proxy(gross_jpy:F,domestic_payment:date,rate:ReferenceFx)->dict:
    require(type(gross_jpy) is F and gross_jpy>=0 and type(domestic_payment) is date,
            "explicit gross JPY and domestic payment label")
    require(rate.effective==domestic_payment,"reference must match exact domestic payment date; no nearest-date substitution")
    return {"reference_status":"missing_same_day_reference" if rate.jpy_per_usd is None else
            "retrospective_same_label_reference_not_actual_depositary_fx",
            "conditional_gross_usd_reference":str(gross_jpy/rate.jpy_per_usd) if rate.jpy_per_usd is not None else None,
            "reference_weekly_document":rate.weekly_document.isoformat(),
            "actual_historical_receipt":None,"actual_holder_net_usd":None}


def split_reference_scenario(change:RatioChange,old_price:F,new_price:F,
                             old_fx:ReferenceFx,new_fx:ReferenceFx)->dict:
    require(type(old_price) is F and type(new_price) is F and old_price>0 and new_price>0
            and old_price==new_price*change.ordinary_split,"explicit conditional price continuity scenario")
    require(change.notice<=old_fx.effective<change.effective<=new_fx.effective<=change.supported_through
            and old_fx.jpy_per_usd is not None and new_fx.jpy_per_usd is not None,
            "documented pre/post reference labels and available rates")
    old=old_price*change.old_ordinary_per_ads/old_fx.jpy_per_usd
    new=new_price*change.new_ordinary_per_ads/new_fx.jpy_per_usd
    wrong=new_price*change.old_ordinary_per_ads/new_fx.jpy_per_usd
    return {"hypothetical_before_usd_reference":str(old),"hypothetical_after_usd_reference":str(new),
            "conditional_change_fraction":str(new/old-1),"stale_ratio_after_reference":str(wrong),
            "stale_ratio_relative_error":str(wrong/new-1),
            "actual_return":None,"actual_synchronized_price_or_execution":None}


def nominal_endpoints(day:date,*,known_tokyo_close:time)->dict:
    require(type(day) is date and day.weekday()<5 and type(known_tokyo_close) is time
            and known_tokyo_close.tzinfo is None and known_tokyo_close in (time(15),time(15,30)),
            "explicit nominal weekday session labels")
    change_day=date(2024,11,5)
    require(known_tokyo_close==(time(15) if day<change_day else time(15,30)),"Tokyo dated market-hours regime")
    tok=datetime.combine(day,known_tokyo_close,ZoneInfo("Asia/Tokyo")).astimezone(UTC)
    fx=datetime.combine(day,time(12),ZoneInfo("America/New_York")).astimezone(UTC)
    ny=datetime.combine(day,time(16),ZoneInfo("America/New_York")).astimezone(UTC)
    return {"tokyo_scheduled_close_utc":tok.isoformat(),"NY_noon_reference_label_utc":fx.isoformat(),
            "NY_regular_close_label_utc":ny.isoformat(),
            "NY_noon_minus_tokyo_minutes":int((fx-tok).total_seconds()/60),
            "NY_close_minus_tokyo_minutes":int((ny-tok).total_seconds()/60),
            "actual_synchronized_observations":False,"actual_historical_receipt":None}
