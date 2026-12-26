"""Pinned BIS WS_CBPOL latest-capture policy-rate source audit.

Read-only aggregate diagnostics; no exchange calendars, as-issued/vintage claims,
market prediction, trading, paid dependency or source redistribution.
"""
from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import re
import stat
import statistics
import zipfile
from bisect import bisect_right
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

SOURCE_URL = "https://data.bis.org/static/bulk/WS_CBPOL_csv_col.zip"
METADATA_URL = "https://data.bis.org/topics/CBPOL"
TERMS_URL = "https://data.bis.org/help/legal"
ZIP = "WS_CBPOL_csv_col.zip"
MEMBER = "WS_CBPOL_csv_col.csv"
ZIP_SHA256 = "3b6083d6c3ff64e603890ded24f69aa1895fea1039667b73468f7c9adadbb54d"
RECEIPT = "bis-policy-rate-source-receipt.json"
RECEIPT_SHA256 = "9506b2c8da636a256ffdf44345e40a314c45c1937f4ada2124b8e70c060da427"
CAPTURE = datetime.fromisoformat("2026-12-26T04:59:06.651088+00:00")
FIRST_DAY, LAST_DAY = date(1945,1,1), date(2026,12,21)
LAST_MONTH = date(2026,11,1)
META = ("FREQ","Frequency","REF_AREA","Reference area","TIME_FORMAT","Time Format",
        "COMPILATION","DECIMALS","Decimals","SOURCE_REF","SUPP_INFO_BREAKS","TITLE","Series")
AREAS = tuple("AR AT AU BE BR CA CH CL CN CO CZ DE DK ES FR GB GR HK HR HU ID IL IN IS IT JP KR KW MA MK MX MY NL NO NZ PE PH PL PT RO RS RU SA SE TH TR US XM ZA".split())
NATIONAL_DISCONTINUED = {**{code:date(1999,1,1) for code in ("AT","BE","DE","ES","FR","IT","NL","PT")},
                         "GR":date(2001,1,1),"HR":date(2023,1,1)}
PAIR_AREAS = (("US","XM"),("US","JP"),("US","GB"),("US","IN"),("US","CN"),("US","CH"),("US","BR"))
LAGS = (7,14,28)
# Decimal 4dp percentage points are stored as exact integers. 1 tick = .0001
# percentage point = .01 basis point; never interpreted as a holding-period yield.


@dataclass(frozen=True)
class Series:
    freq: str
    code: str
    area: str
    observations: dict[date,int]
    explicit_nan: frozenset[date]
    metadata_hash: str
    compilation: str
    breaks: str


@dataclass(frozen=True)
class Pilot:
    daily_axis: tuple[date,...]
    monthly_axis: tuple[date,...]
    series: dict[tuple[str,str],Series]


def _read_pin(root:Path,filename:str,expected:str,cap:int)->bytes:
    root=Path(root)
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("explicit regular local source folder required")
    p=root/filename
    if not p.is_file() or p.is_symlink() or p.is_junction():
        raise ValueError("regular pinned source file required")
    before=p.stat()
    if before.st_size>cap:
        raise ValueError("source size cap")
    with p.open("rb") as f:
        data=f.read(cap+1)
    after=p.stat()
    ident=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)  # noqa: E731
    if len(data)>cap or ident(before)!=ident(after) or hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError("source identity mismatch")
    return data


def _unzip(data:bytes,member:str=MEMBER,size:int=5550505,compressed:int=284715)->bytes:
    if not data or len(data)>1024*1024 or not 0<size<=6*1024*1024:
        raise ValueError("BIS archive size cap")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        m=z.infolist()
        if len(m)!=1:
            raise ValueError("exact single CSV archive required")
        item=m[0]
        if (item.filename!=member or item.orig_filename!=member or item.is_dir()
                or item.file_size!=size or item.compress_size!=compressed or item.flag_bits&1
                or stat.S_ISLNK(item.external_attr>>16) or item.compress_type not in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED}):
            raise ValueError("unsafe/unexpected ZIP member")
        with z.open(item) as f:
            payload=f.read(size+1)
        if len(payload)!=size:
            raise ValueError("ZIP payload length mismatch")
    return payload


def _next_month(d:date)->date:
    if d.day!=1:
        raise ValueError("month label must begin on day one")
    return date(d.year+(d.month==12),d.month%12+1,1)


def _day_axis(first:date=FIRST_DAY,last:date=LAST_DAY)->tuple[date,...]:
    return tuple(first+timedelta(days=i) for i in range((last-first).days+1))


def _month_axis(first:date=FIRST_DAY,last:date=LAST_MONTH)->tuple[date,...]:
    out=[]
    m=first
    while m<=last:
        out.append(m)
        m=_next_month(m)
    return tuple(out)


def _axes()->tuple[tuple[date,...],tuple[date,...],tuple[tuple[str,date],...],tuple[str,...]]:
    daily=_day_axis()
    monthly=_month_axis()
    periods=tuple(sorted([("D",d)for d in daily]+[("M",d)for d in monthly],
                         key=lambda f:f[1].isoformat() if f[0]=="D" else f[1].isoformat()[:7]))
    labels=tuple(d.isoformat() if f=="D" else d.isoformat()[:7] for f,d in periods)
    return daily,monthly,periods,labels


def _rate(text:str)->int|None:
    if text in {"","NaN"}:
        return None
    if not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,4})?",text):
        raise ValueError("invalid annual rate quotation")
    # Source max historical nominal rate may be extremely high; preserve it exactly.
    d=Decimal(text)
    return int(d*10000)


def _parse_row(row:list[str],periods:tuple[tuple[str,date],...])->Series:
    if len(row)!=len(META)+len(periods):
        raise ValueError("wrong wide CSV row width")
    freq,frequency,code,area,fmt,fmt_label,comp,digits,digit_label,source,breaks,title,key=row[:13]
    if (freq not in {"D","M"} or frequency!=("Daily" if freq=="D" else "Monthly")
            or code not in AREAS or not area.strip() or fmt!="" or fmt_label!="" or not comp.strip()
            or digits!="4" or digit_label!="Four" or not source.strip()
            or title!=f" Central bank policy rates - {area} - {frequency} - End of period" or key!=f"{freq}:{code}"):
        raise ValueError("unexpected series identity/metadata")
    observations={}
    nans=set()
    for (axis_freq,d),token in zip(periods,row[13:]):
        if axis_freq!=freq:
            if token!="":
                raise ValueError("observation in wrong frequency column")
            continue
        value=_rate(token)
        if value is not None:
            observations[d]=value
        elif token=="NaN":
            nans.add(d)
    if not observations:
        raise ValueError("empty policy series")
    meta_hash=hashlib.sha256(json.dumps(row[:13],ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
    return Series(freq,code,area,observations,frozenset(nans),meta_hash,comp,breaks)


def parse_csv(data:bytes)->Pilot:
    if not data or len(data)>6*1024*1024:
        raise ValueError("wide CSV size cap")
    daily,monthly,periods,labels=_axes()
    reader=csv.reader(io.StringIO(data.decode("utf-8-sig"),newline=""),strict=True)
    header=tuple(next(reader,()))
    if header!=(*META,*labels):
        raise ValueError("unexpected wide date/frequency header")
    found={}
    for row in reader:
        s=_parse_row(row,periods)
        key=(s.freq,s.code)
        if key in found or len(found)>=98:
            raise ValueError("duplicate/extra area frequency")
        found[key]=s
    if set(found)!={(freq,code)for freq in ("D","M")for code in AREAS}:
        raise ValueError("missing area/frequency")
    for code in AREAS:
        if found["D",code].area!=found["M",code].area:
            raise ValueError("daily/monthly area names differ")
    return Pilot(daily,monthly,found)


def load_pilot(root:Path)->Pilot:
    receipt=json.loads(_read_pin(root,RECEIPT,RECEIPT_SHA256,4096))
    if receipt!={"source":SOURCE_URL,"bytes":284869,"sha256":ZIP_SHA256,"retrieved_utc":CAPTURE.isoformat(),
                "members":[{"name":MEMBER,"bytes":5550505,"compressed":284715}],
                "use":"local conditional-review; BIS permitted-use terms https://data.bis.org/help/legal"}:
        raise ValueError("source receipt mismatch")
    data=_read_pin(root,ZIP,ZIP_SHA256,1024*1024)
    if len(data)!=receipt["bytes"]:
        raise ValueError("source archive length mismatch")
    return parse_csv(_unzip(data))


def _pp(ticks:int|float)->float:
    return ticks/10000


def _bp(ticks:int|float)->float:
    return ticks/100


def coverage(s:Series,axis:tuple[date,...])->dict:
    obs=s.observations
    first,last=min(obs),max(obs)
    before=sum(d<first for d in axis)
    after=sum(d>last for d in axis)
    interior=len(axis)-len(obs)-before-after
    longest=run=0
    for d in axis:
        if first<=d<=last and d not in obs:
            run+=1
            longest=max(longest,run)
        else:
            run=0
    return {"observed":len(obs),"missing_total":len(axis)-len(obs),"explicit_nan":len(s.explicit_nan),
            "blank":len(axis)-len(obs)-len(s.explicit_nan),"missing_before_first":before,
            "missing_after_last":after,"missing_interior":interior,"longest_interior_missing_axis_slots":longest,
            "first_observed":first.isoformat(),"last_observed":last.isoformat(),
            "minimum_annual_percent":_pp(min(obs.values())),"maximum_annual_percent":_pp(max(obs.values())),
            "negative_observations":sum(v<0 for v in obs.values()),"zero_observations":sum(v==0 for v in obs.values()),
            "metadata_sha256":s.metadata_hash,"compilation_present":True,"source_break_notes_present":bool(s.breaks.strip()),
            "historical_national_discontinuation":NATIONAL_DISCONTINUED[s.code].isoformat() if s.code in NATIONAL_DISCONTINUED else None,
            "euro_area_aggregate":s.code=="XM"}


def _adjacent(a:date,b:date,freq:str)->bool:
    return a+timedelta(days=1)==b if freq=="D" else _next_month(a)==b


def changes(values:dict[date,int],freq:str)->dict:
    dates=sorted(values)
    changed_up=changed_down=flat=gaps=0
    deltas=[]
    for a,b in zip(dates,dates[1:]):
        if not _adjacent(a,b,freq):
            gaps+=1
            continue
        delta=values[b]-values[a]
        changed_up+=int(delta>0)
        changed_down+=int(delta<0)
        flat+=int(delta==0)
        deltas.append(abs(delta))
    return {"adjacent_observed_pairs":changed_up+changed_down+flat,
            "up":changed_up,"down":changed_down,"equal":flat,"nonadjacent_observed_pairs_excluded":gaps,
            "max_absolute_adjacent_change_bp":_bp(max(deltas)) if deltas else None,
            "spliced_instrument_change_not_necessarily_policy_decision":True}


def last_daily_by_month(daily:dict[date,int])->dict[date,tuple[date,int]]:
    out={}
    for day,v in daily.items():
        month=day.replace(day=1)
        if month not in out or day>out[month][0]:
            out[month]=(day,v)
    return out


def compare_monthly(daily:dict[date,int],monthly:dict[date,int],monthly_axis:tuple[date,...])->dict:
    last=last_daily_by_month(daily)
    shared=set(last)&set(monthly)
    exact=diff_up=diff_down=long_gap=exact_long_gap=0
    gaps,deltas=[],[]
    for month in sorted(shared):
        day,value=last[month]
        # Calendar gap to end-of-month, not a trading-calendar validation.
        gap=calendar.monthrange(day.year,day.month)[1]-day.day
        delta=value-monthly[month]
        exact+=int(delta==0)
        diff_up+=int(delta>0)
        diff_down+=int(delta<0)
        long_gap+=int(gap>7)
        exact_long_gap+=int(gap>7 and delta==0)
        gaps.append(gap)
        deltas.append(abs(delta))
    return {"shared_month_labels":len(shared),"exact_last_observed_matches":exact,
            "mechanical_differences":diff_up+diff_down,"last_daily_above_monthly":diff_up,"last_daily_below_monthly":diff_down,
            "max_abs_mechanical_difference_bp":_bp(max(deltas))if deltas else None,
            "max_last_observed_calendar_gap_to_month_end_days":max(gaps,default=None),
            "matched_last_daily_more_than_7_calendar_days_before_month_end":long_gap,
            "exact_match_even_when_last_daily_more_than_7_days_old":exact_long_gap,
            "monthly_labels_without_daily_value":len(set(monthly)-set(last)),
            "daily_months_without_monthly_value_inside_axis":len((set(last)-set(monthly))&set(monthly_axis)),
            "daily_months_outside_monthly_axis":len(set(last)-set(monthly_axis)),
            "calendar_note":"last nonmissing row is not independently certified last business day; equality is mechanical, not source authentication"}


def matched_differential(a:dict[date,int],b:dict[date,int])->dict[date,int]:
    return {d:a[d]-b[d] for d in sorted(set(a)&set(b))}


def differential_stats(a:dict[date,int],b:dict[date,int],freq:str)->dict:
    v=matched_differential(a,b)
    return {"joint_observed_periods":len(v),"a_only":len(set(a)-set(b)),"b_only":len(set(b)-set(a)),
            "first_joint":min(v).isoformat()if v else None,"last_joint":max(v).isoformat()if v else None,
            "minimum_bp":_bp(min(v.values()))if v else None,"maximum_bp":_bp(max(v.values()))if v else None,
            "mean_bp":_bp(statistics.fmean(v.values()))if v else None,
            "changes":changes(v,freq)}


def _utc(d:datetime)->datetime:
    if not isinstance(d,datetime) or d.tzinfo is None or d.utcoffset() is None:
        raise ValueError("aware decision/capture required")
    return d.astimezone(UTC)


def available_at(period:date,freq:str,capture:datetime,mode:str,lag_days:int|None=None)->datetime:
    if freq not in {"D","M"}:
        raise ValueError("unknown period frequency")
    boundary=period+timedelta(days=1)if freq=="D"else _next_month(period)
    end=datetime.combine(boundary,time.min,UTC)
    if mode=="capture_only" and lag_days is None:
        instant=_utc(capture)
    elif mode=="release_lag_proxy"and type(lag_days)is int and lag_days in LAGS:
        # BIS weekly schedule does not establish exact historical timestamp/timezone;
        # completed UTC-labeled period + fixed 7/14/28 calendar days, hypothetical.
        instant=end+timedelta(days=lag_days)
    else:
        raise ValueError("unknown mode/lag")
    if instant<end:
        raise ValueError("availability before completed period")
    return instant


class PeriodIndex:
    def __init__(self,values:dict[date,int],freq:str,mode:str,lag_days:int|None=None,capture:datetime=CAPTURE):
        self.dates=tuple(sorted(values))
        self.values=values
        self.freq=freq
        self.available=tuple(available_at(d,freq,capture,mode,lag_days)for d in self.dates)

    def lookup(self,decision:datetime)->tuple[str,date|None,int|None]:
        when=_utc(decision)
        i=bisect_right(self.available,when)-1
        if i<0:
            return "clock_unavailable",None,None
        d=self.dates[i]
        age=(when.date()-d).days if self.freq=="D"else 12*(when.year-d.year)+when.month-d.month
        if age<1:
            raise ValueError("same/future period lookup")
        if age>(35 if self.freq=="D"else 2):
            return "stale",None,None
        return "supported",d,self.values[d]


def _clock_audit(values:dict[date,int],freq:str)->dict:
    months=_month_axis(date(2016,1,1),date(2024,12,1))
    schedule=[datetime.combine(m.replace(day=d),time.min,UTC)for m in months for d in(1,15)]
    out={}
    for mode,lag in (("capture_only",None),*(("release_lag_proxy",x)for x in LAGS)):
        index=PeriodIndex(values,freq,mode,lag)
        counts={"decisions":len(schedule),"clock_unavailable":0,"supported":0,"stale":0,"max_supported_age":None}
        ages=[]
        for when in schedule:
            state,d,_=index.lookup(when)
            counts[state]+=1
            if d is not None:
                ages.append((when.date()-d).days if freq=="D"else 12*(when.year-d.year)+when.month-d.month)
        if ages:
            counts["max_supported_age"]=max(ages)
        out["capture_only"if lag is None else f"proxy_{lag}_days"]=counts
    index=PeriodIndex(values,freq,"capture_only")
    out["strict_just_before_capture"]=index.lookup(CAPTURE-timedelta(microseconds=1))[0]
    out["strict_exact_capture"]=index.lookup(CAPTURE)[0]
    return out


def _special_cases(p:Pilot)->dict:
    # Metadata-pinned cases only; not an exhaustive taxonomy of policy instrument breaks.
    us,xm,jp,ar=(p.series["M",k] for k in("US","XM","JP","AR"))
    if ("mid-point"not in us.compilation or "18 Sep 2024"not in xm.compilation
            or "4 Apr 2013 to 20 Sep 2016: no policy rate"not in jp.compilation
            or "10 July 2025 onwards: no policy rate"not in ar.compilation):
        raise ValueError("selected methodology note missing")
    jpm=p.series["M","JP"].observations
    jpd=p.series["D","JP"].observations
    arm=p.series["M","AR"].observations
    ard=p.series["D","AR"].observations
    xmd=p.series["D","XM"].observations
    no_jp=[d for d in p.daily_axis if date(2013,4,4)<=d<=date(2016,9,20)]
    jp_gap_months=[d for d in p.monthly_axis if date(2013,5,1)<=d<=date(2016,8,1)]
    no_ar=[d for d in p.daily_axis if date(2025,7,10)<=d]
    return {"us_metadata":"target-range midpoint since 1985; prior effective rate",
            "euro_area_metadata":"2024-09-18 instrument switch main refinancing to deposit facility; no pure policy-change interpretation",
            "euro_area_sep2024_monthly_boundary_change_bp":_bp(xm.observations[date(2024,9,1)]-xm.observations[date(2024,8,1)]),
            "euro_area_switch_dates_both_observed":all(d in xmd for d in(date(2024,9,17),date(2024,9,18))),
            "japan_metadata_no_policy_rate_window_daily_axis_days":len(no_jp),
            "japan_observed_daily_during_metadata_no_rate_window":sum(d in jpd for d in no_jp),
            "japan_no_rate_full_month_axis_count":len(jp_gap_months),
            "japan_observed_full_months_during_gap":sum(d in jpm for d in jp_gap_months),
            "japan_apr2013_monthly_last_observed_calendar_gap_days":30-last_daily_by_month(jpd)[date(2013,4,1)][0].day,
            "argentina_metadata_no_policy_rate_from":"2025-07-10",
            "argentina_observed_daily_at_or_after_metadata_no_rate_start":sum(d in ard for d in no_ar),
            "argentina_last_observed_month":max(arm).isoformat(),
            "no_rate_boundary_values_retained_for_descriptive_audit_not_imputed":True,
            "historical_euro_nation_series_separate":{
                code:{"metadata_discontinuation":end.isoformat(),
                      "daily_observed_on_or_after":sum(d>=end for d in p.series["D",code].observations),
                      "monthly_observed_on_or_after":sum(d>=end for d in p.series["M",code].observations),
                      "monthly_overlap_with_euro_area":len(set(p.series["M",code].observations)&set(xm.observations))}
                for code,end in NATIONAL_DISCONTINUED.items()}}


def audit_bis_policy_rates(root:Path)->dict:
    p=load_pilot(root)
    coverage_all={}
    change_all={}
    for (freq,code),s in sorted(p.series.items()):
        key=f"{freq}:{code}"
        coverage_all[key]=coverage(s,p.daily_axis if freq=="D" else p.monthly_axis)
        change_all[key]=changes(s.observations,freq)
    cross_freq={code:compare_monthly(p.series["D",code].observations,p.series["M",code].observations,p.monthly_axis)
                for code in AREAS}
    differentials={}
    clock={}
    for freq in("D","M"):
        for a,b in PAIR_AREAS:
            left,right=p.series[freq,a].observations,p.series[freq,b].observations
            pair=f"{freq}:{a}-{b}"
            differentials[pair]=differential_stats(left,right,freq)
            clock[pair]=_clock_audit(matched_differential(left,right),freq)
    result={"schema":1,"scope":"pinned BIS historical source audit; local aggregate-only",
            "source":{"attribution":"Bank for International Settlements (2026), Central bank policy rates, BIS WS_CBPOL 1.0",
                      "source_url":SOURCE_URL,"metadata_url":METADATA_URL,"terms_url":TERMS_URL,
                      "zip_bytes":284869,"csv_bytes":5550505,"sha256":ZIP_SHA256,"receipt_sha256":RECEIPT_SHA256,
                      "captured_utc":CAPTURE.isoformat(),"frequency_areas":len(p.series),"areas":len(AREAS),
                      "rights":"BIS permitted use conditional: cite BIS, avoid implying affiliation, mark unofficial translations, no additional charge for inclusion in commercial product",
                      "commercial_redistribution_clearance":False},
            "units":{"level":"percent per year, end-of-period policy/reference rate; spliced instruments and corridor midpoints possible",
                     "changes_and_differentials":"basis points; 100 bp = 1 annual percentage point; not annual holding-period cash return",
                     "missing":"blank and explicit NaN are separate source states; neither is zero",
                     "high_and_negative_rates_preserved_without_clipping":True},
            "axes":{"daily_calendar_dates":len(p.daily_axis),"monthly_period_labels":len(p.monthly_axis),
                    "daily_first":FIRST_DAY.isoformat(),"daily_last":LAST_DAY.isoformat(),
                    "monthly_first":FIRST_DAY.isoformat(),"monthly_last":LAST_MONTH.isoformat(),
                    "provider_labels_not_exchange_calendar":True},
            "coverage":coverage_all,"adjacent_calendar_period_changes":change_all,
            "provider_metadata_cases":_special_cases(p),"last_daily_vs_monthly":cross_freq,
            "cross_frequency_totals":{field:sum(x[field]for x in cross_freq.values())for field in
                ("shared_month_labels","exact_last_observed_matches","mechanical_differences",
                 "monthly_labels_without_daily_value","daily_months_without_monthly_value_inside_axis","daily_months_outside_monthly_axis",
                 "matched_last_daily_more_than_7_calendar_days_before_month_end","exact_match_even_when_last_daily_more_than_7_days_old")},
            "same_frequency_country_differentials":differentials,
            "availability":{"mode_note":"captured local bytes separate from retrospective release proxy; BIS weekly update not original historical timestamp",
                            "lag_days_after_period_completion_utc":list(LAGS),"daily_max_age_days":35,"monthly_max_age_months":2,
                            "hypothetical_schedule":"UTC days 1 and 15 each month 2016–2024; same-frequency jointly observed differential, no market labels",
                            "pair_clock_checks":clock},
            "limits":{"national_euro_area_never_spliced_by_quantai":True,"selected_metadata_cases_not_exhaustive":True,
                      "provider_date_clock_unknown":True,"latest_capture_not_first_issued_vintage":True,
                      "no_market_labels_or_registered_holdout":True,"no_forecast_or_live_trading":True,"raw_rows_exported":False}}
    canonical=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    result["aggregate_sha256"]=hashlib.sha256(canonical.encode()).hexdigest()
    return result
