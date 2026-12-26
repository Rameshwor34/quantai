"""Cross-source BIS policy-rate / ECB reference-rate alignment, local description.

All clocks are actual local capture or explicitly hypothetical lag proxies. No
market forecast, portfolio return, trade execution, source redistribution, or
historical first-publication claim.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

from quantai.data import bis_policy_rate as bis
from quantai.data import ecb_reference_fx as ecb

# Explicit source-verified area/currency identities, not country-code string inference.
AREA_CURRENCY = {"US":("United States","USD"),"XM":("Euro area","EUR"),"JP":("Japan","JPY"),
                 "GB":("United Kingdom","GBP"),"CH":("Switzerland","CHF")}
FOREIGN = ("XM","JP","GB","CH")
BERLIN = ZoneInfo("Europe/Berlin")
START = date(1999,1,1)
LAST = date(2026,11,1)  # latest *completed*, directly published BIS month in pinned archive
ISSUE_FIRST,ISSUE_LAST = date(2016,1,1),date(2024,12,1)
BIS_LAGS = (7,14,28)
ECB_LAGS = (1,2,7)
MAX_TERMINAL_GAP = 4
MAX_RATE_AGE_MONTHS = 2
MIN_CORRELATION_N = 12


@dataclass(frozen=True)
class Snapshot:
    month: date
    terminal_day: date
    terminal_fx: Fraction | None
    matched_day: date | None
    matched_fx: Fraction | None
    matched_rate_ticks: int | None
    direct_rate_ticks: int | None


@dataclass(frozen=True)
class Covariate:
    month: date
    direct_bp: Fraction
    matched_bp: Fraction


def _next(month:date)->date:
    if month.day!=1:
        raise ValueError("calendar month label required")
    return date(month.year+(month.month==12),month.month%12+1,1)


def _previous(month:date)->date:
    if month.day!=1:
        raise ValueError("calendar month label required")
    last=month-timedelta(days=1)
    return last.replace(day=1)


def _months(first:date,last:date)->tuple[date,...]:
    out=[]
    m=first
    while m<=last:
        out.append(m)
        m=_next(m)
    return tuple(out)


def _age(old:date,new:date)->int:
    return 12*(new.year-old.year)+new.month-old.month


def _pair_currency(area:str)->str:
    if area not in FOREIGN:
        raise ValueError("only explicit non-US policy-area mappings admitted")
    return AREA_CURRENCY[area][1]


def load_sources(root:Path)->tuple[bis.Pilot,ecb.Archive]:
    root=Path(root)
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("explicit regular local source directory required")
    for name in ("eurofxref-hist.zip","ecb-source-receipt.json"):
        path=root/name
        if not path.is_file() or path.is_symlink() or path.is_junction():
            raise ValueError("regular pinned ECB file required")
    policy=bis.load_pilot(root)
    fx=ecb.load_archive(root/"eurofxref-hist.zip",root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    if (len(fx.rows)!=7165 or fx.rows[0].day!=date(1999,1,4) or fx.rows[-1].day!=date(2026,12,24)
            or fx.capture!=datetime.fromisoformat("2026-12-26T04:32:51.840630+00:00")):
        raise ValueError("unexpected ECB pinned source coverage/capture")
    for area,(expected_name,ccy) in AREA_CURRENCY.items():
        if any(policy.series[freq,area].area!=expected_name for freq in("D","M")):
            raise ValueError("source policy area identity mismatch")
        if ccy not in fx.rows[0].rates:
            raise ValueError("source ECB currency identity mismatch")
    return policy,fx


def build_snapshots(area:str,fx_rows:tuple[ecb.ReferenceRow,...],daily_us:dict[date,int],
                    daily_other:dict[date,int],monthly_us:dict[date,int],
                    monthly_other:dict[date,int],first:date=START,last:date=LAST)->tuple[dict[date,Snapshot],dict]:
    currency=_pair_currency(area)
    groups:dict[date,list[tuple[date,Fraction|None,int|None]]]={}
    previous=date.min
    overlap={"all_fx_source_dates":len(fx_rows),"fx_pair_available_dates":0,"daily_both_rate_dates_on_fx_axis":0,
             "all_three_joint_dates":0,"fx_available_but_us_missing":0,"fx_available_but_foreign_missing":0,
             "fx_available_but_any_rate_missing":0,"daily_pair_dates_without_fx_source_row":0,
             "daily_pair_on_fx_row_but_missing_quote":0}
    fx_dates=set()
    for row in fx_rows:
        if row.day<=previous:
            raise ValueError("duplicate or unordered FX source date")
        previous=row.day
        q=ecb.cross_rate(row,"USD",currency)  # units of quote per one USD
        us,other=daily_us.get(row.day),daily_other.get(row.day)
        diff=us-other if us is not None and other is not None else None
        fx_dates.add(row.day)
        overlap["fx_pair_available_dates"]+=int(q is not None)
        overlap["daily_both_rate_dates_on_fx_axis"]+=int(diff is not None)
        overlap["all_three_joint_dates"]+=int(q is not None and diff is not None)
        overlap["fx_available_but_us_missing"]+=int(q is not None and us is None)
        overlap["fx_available_but_foreign_missing"]+=int(q is not None and other is None)
        overlap["fx_available_but_any_rate_missing"]+=int(q is not None and diff is None)
        overlap["daily_pair_on_fx_row_but_missing_quote"]+=int(diff is not None and q is None)
        month=row.day.replace(day=1)
        if first<=month<=last:
            groups.setdefault(month,[]).append((row.day,q,diff))
    # Restrict rate-only date denominator to inclusive observed FX era (all days).
    if fx_rows:
        overlap["daily_pair_dates_without_fx_source_row"]=sum(
            fx_rows[0].day<=d<=fx_rows[-1].day and d not in fx_dates for d in set(daily_us)&set(daily_other))
    monthly={}
    for month,rows in groups.items():
        terminal_day,terminal_quote,_=rows[-1]
        valid=[(d,q,diff)for d,q,diff in rows if q is not None and diff is not None]
        match=valid[-1]if valid else(None,None,None)
        us,other=monthly_us.get(month),monthly_other.get(month)
        direct=us-other if us is not None and other is not None else None
        monthly[month]=Snapshot(month,terminal_day,terminal_quote,*match,direct)
    return monthly,overlap


def _bp(ticks:int)->Fraction:
    # BIS stores 1/10000 percentage point => 1/100 basis point.
    return Fraction(ticks,100)


def monthly_comparison(snapshots:dict[date,Snapshot],first:date=START,last:date=LAST)->dict:
    months=_months(first,last)
    counts={"requested_complete_month_labels":len(months),"no_fx_source_month":0,"terminal_quote_missing":0,
            "no_joint_daily_match":0,"direct_monthly_rate_missing":0,"both_rate_constructions_present":0,
            "direct_only":0,"matched_daily_only":0,"last_match_exact_terminal_date":0,
            "last_match_earlier_than_terminal":0,"last_match_more_than_4_days_before_terminal":0,
            "joint_compare_equal_rate_differentials":0,"joint_compare_different_rate_differentials":0,
            "joint_last_match_fx_differs_from_terminal":0}
    errors=[]
    gaps=[]
    for month in months:
        s=snapshots.get(month)
        if s is None:
            counts["no_fx_source_month"]+=1
            continue
        counts["terminal_quote_missing"]+=int(s.terminal_fx is None)
        counts["no_joint_daily_match"]+=int(s.matched_day is None)
        counts["direct_monthly_rate_missing"]+=int(s.direct_rate_ticks is None)
        if s.matched_day is not None:
            gap=(s.terminal_day-s.matched_day).days
            gaps.append(gap)
            counts["last_match_exact_terminal_date"]+=int(gap==0)
            counts["last_match_earlier_than_terminal"]+=int(gap>0)
            counts["last_match_more_than_4_days_before_terminal"]+=int(gap>MAX_TERMINAL_GAP)
            counts["joint_last_match_fx_differs_from_terminal"]+=int(s.terminal_fx is not None and s.terminal_fx!=s.matched_fx)
        if s.direct_rate_ticks is not None and s.matched_rate_ticks is not None:
            counts["both_rate_constructions_present"]+=1
            err=s.matched_rate_ticks-s.direct_rate_ticks
            counts["joint_compare_equal_rate_differentials"]+=int(err==0)
            counts["joint_compare_different_rate_differentials"]+=int(err!=0)
            errors.append(abs(err))
        elif s.direct_rate_ticks is not None:
            counts["direct_only"]+=1
        elif s.matched_rate_ticks is not None:
            counts["matched_daily_only"]+=1
    return {**counts,"max_last_match_calendar_gap_days":max(gaps,default=None),
            "max_absolute_mechanical_difference_bp":float(_bp(max(errors)))if errors else None,
            "no_business_day_or_closing_time_validation":True}


def _utc(instant:datetime)->datetime:
    if not isinstance(instant,datetime)or instant.tzinfo is None or instant.utcoffset()is None:
        raise ValueError("aware issue instant required")
    return instant.astimezone(UTC)


def _month_available(month:date,fx_capture:datetime,mode:str,bis_lag:int|None)->datetime:
    if mode=="capture_only"and bis_lag is None:
        return max(_utc(fx_capture),bis.available_at(month,"M",bis.CAPTURE,"capture_only"))
    if mode!="retrospective_emulation"or type(bis_lag)is not int or bis_lag not in BIS_LAGS:
        raise ValueError("unsupported rate clock mode/lag")
    # To know the final matched daily source row in a month, require month completion
    # and the same declared BIS monthly release-lag proxy as the direct monthly quote.
    return bis.available_at(month,"M",bis.CAPTURE,"release_lag_proxy",bis_lag)


def _fx_available(day:date,fx_capture:datetime,mode:str,ecb_lag:int|None)->datetime:
    row=ecb.ReferenceRow(day,{"EUR":Fraction(1)})
    if mode=="capture_only"and ecb_lag is None:
        return ecb.available_at(row,fx_capture,"capture_only")
    if mode!="retrospective_emulation"or type(ecb_lag)is not int or ecb_lag not in ECB_LAGS:
        raise ValueError("unsupported FX clock mode/lag")
    return ecb.available_at(row,fx_capture,"retrospective_emulation",ecb_lag)


def select_covariate(snapshots:dict[date,Snapshot],issue:datetime,fx_capture:datetime,
                     mode:str,bis_lag:int|None,ecb_lag:int|None,first:date=START,last:date=LAST)->tuple[str,Covariate|None]:
    when=_utc(issue)
    # Validate clock settings even for an empty support set.
    _fx_available(first,fx_capture,mode,ecb_lag)
    months=_months(first,last)
    # Candidate periods cannot be selected by whether their captured values exist.
    eligible=[m for m in months if _next(m)<=when.date() and _month_available(m,fx_capture,mode,bis_lag)<=when]
    if not eligible:
        return "rate_clock_unavailable",None
    month=eligible[-1]
    age=_age(month,when.date())
    if age<1:
        raise ValueError("same/future rate source month")
    if age>MAX_RATE_AGE_MONTHS:
        return "rate_month_stale",None
    s=snapshots.get(month)
    if s is None or s.direct_rate_ticks is None or s.matched_rate_ticks is None or s.matched_day is None or s.matched_fx is None:
        return "rate_pair_missing",None
    gap=(s.terminal_day-s.matched_day).days
    if gap<0 or s.matched_day.replace(day=1)!=month:
        raise ValueError("invalid same-month matched source date")
    if gap>MAX_TERMINAL_GAP:
        return "matched_row_stale_within_month",None
    if (_fx_available(s.matched_day,fx_capture,mode,ecb_lag)>when
            or _fx_available(s.terminal_day,fx_capture,mode,ecb_lag)>when):
        return "matched_fx_clock_unavailable",None
    # Checking terminal FX publication means last-match selection is not admitted
    # before publication of the fixed month-terminal FX row, even if an earlier match exists.
    return "supported",Covariate(month,_bp(s.direct_rate_ticks),_bp(s.matched_rate_ticks))


def target_change(snapshots:dict[date,Snapshot],target:date)->Fraction|None:
    """Future reference-price change only across adjacent calendar month terminals."""
    prior=snapshots.get(_previous(target))
    end=snapshots.get(target)
    if prior is None or end is None or prior.terminal_fx is None or end.terminal_fx is None:
        return None
    if prior.terminal_day.replace(day=1)!=_previous(target)or end.terminal_day.replace(day=1)!=target:
        raise ValueError("target month boundary mismatch")
    if prior.terminal_fx<=0 or end.terminal_fx<=0:
        raise ValueError("nonpositive FX reference")
    return (end.terminal_fx/prior.terminal_fx-1)*100


def baseline_status(snapshots:dict[date,Snapshot],target:date,issue:datetime,fx_capture:datetime,
                    mode:str,ecb_lag:int|None)->str:
    when=_utc(issue)
    if target!=when.date().replace(day=1)or when.day!=1 or when.time()!=time.min:
        raise ValueError("issue must be fixed UTC start of target month")
    prior=snapshots.get(_previous(target))
    if prior is None or prior.terminal_fx is None:
        return "baseline_missing"
    if _fx_available(prior.terminal_day,fx_capture,mode,ecb_lag)>when:
        return "baseline_clock_unavailable"
    age=(when.astimezone(BERLIN).date()-prior.terminal_day).days
    if age<1:
        raise ValueError("same-period or future baseline")
    if age>MAX_TERMINAL_GAP:
        return "baseline_stale"
    return "supported"


def _corr_exact(x:list[Fraction],y:list[Fraction])->float|None:
    if len(x)!=len(y):
        raise ValueError("unpaired observations")
    n=len(x)
    if n<MIN_CORRELATION_N:
        return None
    sx,sy=sum(x,Fraction()),sum(y,Fraction())
    xx=n*sum((v*v for v in x),Fraction())-sx*sx
    yy=n*sum((v*v for v in y),Fraction())-sy*sy
    xy=n*sum((a*b for a,b in zip(x,y)),Fraction())-sx*sy
    if xx<=0 or yy<=0:
        return None
    ratio=xy*xy/(xx*yy)
    if ratio>1:
        raise ValueError("exact covariance violates Cauchy-Schwarz")
    return math.copysign(math.sqrt(float(ratio)),float(xy))


def _mean(values:list[Fraction])->float|None:
    return float(sum(values,Fraction())/len(values))if values else None


def relationship(snapshots:dict[date,Snapshot],fx_capture:datetime,mode:str,bis_lag:int|None,ecb_lag:int|None,
                 first:date=ISSUE_FIRST,last:date=ISSUE_LAST,*,allowed_labels:set[date]|None=None,
                 support_sink:set[date]|None=None)->dict:
    months=tuple(m for m in _months(first,last) if allowed_labels is None or m in allowed_labels)
    counts={"target_months":len(months),"target_reference_change_present":0,"baseline_supported":0,
            "rate_covariate_supported":0,"both_inputs_supported":0,"descriptive_triplets":0,
            "target_missing":0,"baseline_missing":0,"baseline_clock_unavailable":0,"baseline_stale":0,
            "rate_clock_unavailable":0,"rate_month_stale":0,"rate_pair_missing":0,
            "matched_row_stale_within_month":0,"matched_fx_clock_unavailable":0}
    targets=[]
    baseline_targets=[]
    paired_targets=[]
    direct=[]
    matched=[]
    ages=[]
    for month in months:
        issue=datetime.combine(month,time.min,UTC)
        # Evaluate baseline and covariate independently of future target availability:
        # future target is used only in the retrospective descriptive association.
        base=baseline_status(snapshots,month,issue,fx_capture,mode,ecb_lag)
        state,cov=select_covariate(snapshots,issue,fx_capture,mode,bis_lag,ecb_lag)
        if base=="supported":
            counts["baseline_supported"]+=1
        else:
            counts[base]+=1
        if state=="supported":
            counts["rate_covariate_supported"]+=1
        else:
            counts[state]+=1
        both=base=="supported"and cov is not None
        counts["both_inputs_supported"]+=int(both)
        target=target_change(snapshots,month)
        if target is None:
            counts["target_missing"]+=1
            continue
        targets.append(target)
        counts["target_reference_change_present"]+=1
        if base=="supported":
            baseline_targets.append(target)
        if both:
            if cov.month>=month:
                raise ValueError("same/future label rate leak")
            ages.append(_age(cov.month,month))
            direct.append(cov.direct_bp)
            matched.append(cov.matched_bp)
            paired_targets.append(target)
            counts["descriptive_triplets"]+=1
            if support_sink is not None:
                support_sink.add(month)
    return {**counts,"mean_target_quote_change_all_percent":_mean(targets),
            "mean_target_quote_change_baseline_eligible_percent":_mean(baseline_targets),
            "mean_target_quote_change_common_supported_percent":_mean(paired_targets),
            "mean_direct_rate_differential_bp":_mean(direct),"mean_matched_rate_differential_bp":_mean(matched),
            "mean_matched_minus_direct_bp":_mean([b-a for a,b in zip(direct,matched)]),
            "correlation_direct_vs_reference_change_common_support":_corr_exact(direct,paired_targets),
            "correlation_matched_vs_reference_change_common_support":_corr_exact(matched,paired_targets),
            "common_support_correlation_min_count":MIN_CORRELATION_N,
            "minimum_rate_source_age_months":min(ages,default=None),"maximum_rate_source_age_months":max(ages,default=None),
            "no_same_label_rate_feature":True}


def audit_macro_fx_alignment(root:Path)->dict:
    policy,fx=load_sources(root)
    pairs={}
    stored_snapshots={}
    all_pair_support={}
    modes=[("capture_only",None,None,"capture_only"),*(("retrospective_emulation",b,e,f"bis_{b}_ecb_{e}")for b in BIS_LAGS for e in ECB_LAGS)]
    for area in FOREIGN:
        snapshots,overlap=build_snapshots(area,fx.rows,policy.series["D","US"].observations,policy.series["D",area].observations,
                                           policy.series["M","US"].observations,policy.series["M",area].observations)
        pair=f"USD-{_pair_currency(area)}"
        stored_snapshots[pair]=snapshots
        results={}
        for mode,b,e,key in modes:
            support=set()
            results[key]=relationship(snapshots,fx.capture,mode,b,e,support_sink=support)
            all_pair_support.setdefault(key,{})[pair]=support
        pairs[pair]={
            "base_currency":"USD","quote_currency":_pair_currency(area),"rate_left_area":"US","rate_right_area":area,
            "quote_direction":"foreign currency units per one USD; positive reference change means more foreign units per USD",
            "same_date_overlap":overlap,"monthly_mechanical_alignment":monthly_comparison(snapshots),
            "descriptive_reference_change":results}
    common_support={}
    for mode,b,e,key in modes:
        labels=set.intersection(*all_pair_support[key].values())
        common_support[key]={"common_triplet_month_count":len(labels),
                             "pair_descriptive_on_identical_months":{
                                 pair:relationship(snapshots,fx.capture,mode,b,e,allowed_labels=labels)
                                 for pair,snapshots in stored_snapshots.items()}}
    result={"schema_version":1,"scope":"local captured historical BIS rates and ECB reference prices, aggregate description only",
            "source":{"BIS_sha256":bis.ZIP_SHA256,"BIS_receipt_sha256":bis.RECEIPT_SHA256,"BIS_capture":bis.CAPTURE.isoformat(),
                      "ECB_sha256":fx.zip_digest,"ECB_receipt_sha256":fx.receipt_digest,"ECB_capture":fx.capture.isoformat(),
                      "BIS_metadata":bis.METADATA_URL,"BIS_terms":bis.TERMS_URL,
                      "ECB_reference":ecb.ECB_REFERENCE,"ECB_terms":ecb.ECB_TERMS,
                      "BIS_attribution":"Bank for International Settlements, Central bank policy rates, WS_CBPOL 1.0, accessed 26 December 2026",
                      "ECB_attribution":"European Central Bank, euro foreign exchange reference rates historical archive, accessed 26 December 2026",
                      "commercial_redistribution_cleared":False},
            "area_currency_mapping":{k:{"provider_area":v[0],"currency":v[1]}for k,v in AREA_CURRENCY.items()},
            "mechanics":{"rate_differential":"BIS US minus mapped foreign policy rate in basis points, exact integer ticks /100; spliced instruments may differ",
                         "monthly_match":"last jointly nonmissing ECB/BIS daily date in each completed month compared to direct BIS monthly end-of-period differential",
                         "label":"adjacent complete ECB month terminal reference quotes: 100*(q_current/q_prior-1), not executed FX return",
                         "no_future_match_selection":True,"max_match_terminal_gap_calendar_days":MAX_TERMINAL_GAP,
                         "baseline_max_calendar_days":MAX_TERMINAL_GAP,
                         "issue":"UTC first day of each target month 2016-2024",
                         "rate_month_age_cap":MAX_RATE_AGE_MONTHS,"BIS_proxy_lag_days_after_completed_month":list(BIS_LAGS),
                         "ECB_proxy_local_midnight_lag_days":list(ECB_LAGS),"nine_proxy_combinations_fixed_not_selected":True,
                         "as_issued_vintage_known":False,"selection":"both direct and matched prior-month rate and known terminal baseline required on identical sample; no fallback to older missing rate"},
            "pairs":pairs,"all_four_identical_month_support":common_support,"limits":{"no_exchange_calendar_or_market_close_time_validation":True,
                                      "shared_US_base_and_overlapping_regional_sources_not_independent":True,
                                      "descriptive_association_not_causal_or_forecast":True,
                                      "no_registered_equity_crypto_holdout_or_trade":True,"raw_rows_exported":False}}
    canonical=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    result["aggregate_sha256"]=hashlib.sha256(canonical.encode()).hexdigest()
    return result
