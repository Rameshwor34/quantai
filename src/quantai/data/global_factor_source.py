"""Pinned regional Fama–French source audit, local historical descriptive scope.

No training, no trading, no live feed, no raw rows or redistribution. Provider
date labels are not verified market calendars or original publication clocks.
"""
from __future__ import annotations

import calendar
import hashlib
import io
import json
import math
import re
import stat
import statistics
import zipfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, localcontext
from itertools import combinations
from pathlib import Path

CATALOG_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html"
DEVELOPED_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5developed.html"
EMERGING_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5emerging.html"
RECEIPT_NAME = "fama-french-global-source-receipt.json"
RECEIPT_SHA256 = "aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b"
HEADER = ",Mkt-RF,SMB,HML,RMW,CMA,RF"
PREAMBLE = ("This file was created using the 202610 Bloomberg database.", "",
            "Missing data are indicated by -99.99.", "", "", "", HEADER)
FACTORS = ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF")
DAILY_REGIONS = ("developed", "europe", "japan")
LAGS = (30, 45, 60)
DAILY_FIRST, DAILY_LAST = date(1990, 7, 2), date(2026, 10, 30)
MONTHLY_FIRST, MONTHLY_LAST = date(1989, 7, 1), date(2026, 10, 1)
Row = dict[str, Decimal | None]


@dataclass(frozen=True)
class Spec:
    key: str
    zip_name: str
    member: str
    sha256: str
    size: int
    member_size: int
    compressed: int
    capture: str

    @property
    def receipt(self) -> dict:
        return {"source": "https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/ftp/" + self.zip_name,
                "bytes": self.size, "sha256": self.sha256, "retrieved_utc": self.capture,
                "members": [{"name": self.member, "bytes": self.member_size, "compressed": self.compressed}],
                "use": "local research only; commercial rights unverified"}


SPECS = (
    Spec("developed", "Developed_5_Factors_Daily_CSV.zip", "Developed_5_Factors_Daily.csv",
         "b0ebd928ebd72f8f9b054dd87ad171c6998eb799d18e8ca5db657c5c2ef33959",
         87215, 606855, 87023, "2026-12-26T04:45:12.083315+00:00"),
    Spec("europe", "Europe_5_Factors_Daily_CSV.zip", "Europe_5_Factors_Daily.csv",
         "4bde3af1d9868af6970d20f3a416ea757d0b68728095fad192d3d7041ca00b70",
         89182, 606855, 88996, "2026-12-26T04:45:14.813154+00:00"),
    Spec("japan", "Japan_5_Factors_Daily_CSV.zip", "Japan_5_Factors_Daily.csv",
         "30eb239aef8ad61510f9385a77fc0514179e5645ded21e945e29fd16cd4e03b6",
         91722, 606855, 91538, "2026-12-26T04:45:18.373873+00:00"),
    Spec("emerging", "Emerging_5_Factors_CSV.zip", "Emerging_5_Factors.csv",
         "9cbfeab0e26c077d43521224d51bac760d012306f880cac5a394fe4ca37d2321",
         7004, 30140, 6826, "2026-12-26T04:45:20.590685+00:00"),
)


@dataclass(frozen=True)
class Source:
    region: str
    captured_at: datetime
    daily: dict[date, Row]
    monthly: dict[date, Row]
    annual: dict[date, Row]


def _read_pin(root: Path, filename: str, pin: str, cap: int) -> bytes:
    root = Path(root)
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("explicit regular source directory required")
    p = root / filename
    if not p.is_file() or p.is_symlink() or p.is_junction():
        raise ValueError("regular pinned input required")
    before = p.stat()
    if before.st_size > cap:
        raise ValueError("source exceeds byte cap")
    with p.open("rb") as f:
        data = f.read(cap+1)
    after = p.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)  # noqa: E731
    if len(data) > cap or identity(before) != identity(after) or hashlib.sha256(data).hexdigest() != pin:
        raise ValueError("source identity mismatch")
    return data


def _member(data: bytes, expected_name: str, size: int, compressed: int) -> bytes:
    if not data or len(data) > 2 * 1024 * 1024 or not 0 < size <= 2 * 1024 * 1024:
        raise ValueError("archive cap")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members = z.infolist()
        if len(members) != 1:
            raise ValueError("exactly one CSV member required")
        item = members[0]
        if (item.filename != expected_name or item.orig_filename != expected_name or item.is_dir()
                or item.file_size != size or item.compress_size != compressed or item.flag_bits & 1
                or stat.S_ISLNK(item.external_attr >> 16) or item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}):
            raise ValueError("unsafe or unexpected ZIP member")
        with z.open(item) as handle:
            out = handle.read(size+1)
        if len(out) != size:
            raise ValueError("decompressed byte mismatch")
    return out


def _label(text: str, width: int) -> date:
    if not re.fullmatch(r"[0-9]{" + str(width) + r"}", text):
        raise ValueError("period label width")
    y = int(text[:4])
    m = int(text[4:6]) if width >= 6 else 1
    d = int(text[6:8]) if width == 8 else 1
    v = date(y,m,d)
    if not date(1989,1,1) <= v <= date(2026,12,31):
        raise ValueError("date outside pinned period")
    return v


def _value(text: str) -> Decimal | None:
    if text == "-99.99":
        return None
    if not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,2})\.[0-9]{2}", text):
        raise ValueError("noncanonical or nonfinite factor percentage")
    v = Decimal(text)
    if abs(v) > 200:
        raise ValueError("factor percentage outside bound")
    return v


def _block(lines: list[str], width: int) -> dict[date, Row]:
    out = {}
    previous = date.min
    for line in lines:
        tokens = [t.strip() for t in line.split(",")]
        if len(tokens) != 7:
            raise ValueError("factor row arity")
        d = _label(tokens[0], width)
        if d <= previous:
            raise ValueError("duplicate or unordered period")
        values = {f: _value(t) for f, t in zip(FACTORS, tokens[1:])}
        out[d] = values
        previous = d
    if not out:
        raise ValueError("empty factor block")
    return out


def _next_month(d: date) -> date:
    if d.day != 1:
        raise ValueError("month must begin on day one")
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def _month_sequence(first: date, last: date) -> list[date]:
    out = []
    d = first
    while d <= last:
        out.append(d)
        d = _next_month(d)
    return out


def parse_csv(data: bytes, key: str, captured_at: datetime) -> Source:
    if not data or len(data)>2*1024*1024 or not data.isascii() or key not in (*DAILY_REGIONS, "emerging"):
        raise ValueError("bounded ASCII factor CSV required")
    if captured_at.tzinfo is None or captured_at.utcoffset() is None:
        raise ValueError("aware capture required")
    lines = data.decode("ascii").splitlines()
    if tuple(lines[:7]) != PREAMBLE:
        raise ValueError("unexpected edition/header/missing declaration")
    body = lines[7:]
    if key in DAILY_REGIONS:
        daily = _block(body,8)
        if len(daily) != 9480 or min(daily) != DAILY_FIRST or max(daily) != DAILY_LAST:
            raise ValueError("unexpected daily source coverage")
        if any(d.weekday()>=5 for d in daily):
            raise ValueError("unexpected weekend source label")
        return Source(key,captured_at,daily,{}, {})
    markers = [i for i,x in enumerate(body) if x == " Annual Factors: January-December"]
    if len(markers) != 1:
        raise ValueError("annual/monthly block boundary missing or duplicate")
    i = markers[0]
    if i < 4 or i+2 >= len(body) or body[i-3:i] != ["","",""] or body[i+1] != HEADER:
        raise ValueError("unexpected annual block separator")
    monthly = _block(body[:i-3],6)
    annual = _block(body[i+2:],4)
    if list(monthly) != _month_sequence(MONTHLY_FIRST,MONTHLY_LAST) or list(annual) != [date(y,1,1) for y in range(1990,2026)]:
        raise ValueError("unexpected monthly/annual period coverage")
    return Source(key,captured_at,{},monthly,annual)


def load_sources(root: Path) -> dict[str, Source]:
    receipt = json.loads(_read_pin(root,RECEIPT_NAME,RECEIPT_SHA256,8192))
    if receipt != [s.receipt for s in SPECS]:
        raise ValueError("source receipt mismatch")
    sources = {}
    for spec in SPECS:
        data = _read_pin(root,spec.zip_name,spec.sha256,2*1024*1024)
        if len(data) != spec.size:
            raise ValueError("archive byte count")
        sources[spec.key] = parse_csv(_member(data,spec.member,spec.member_size,spec.compressed),
                                      spec.key,datetime.fromisoformat(spec.capture))
    return sources


def coverage(rows: dict[date, Row]) -> dict:
    periods = sorted(rows)
    result = {}
    for factor in FACTORS:
        valid = [d for d in periods if rows[d][factor] is not None]
        before = sum(d < valid[0] for d in periods) if valid else len(periods)
        after = sum(d > valid[-1] for d in periods) if valid else 0
        result[factor] = {"observed":len(valid), "missing":len(periods)-len(valid),
                          "missing_leading":before, "missing_trailing":after, "missing_interior":len(periods)-len(valid)-before-after,
                          "first_observed":valid[0].isoformat() if valid else None,
                          "last_observed":valid[-1].isoformat() if valid else None,
                          "mean_percent":statistics.fmean(float(rows[d][factor]) for d in valid) if valid else None}
    return {"count":len(periods), "first_label":periods[0].isoformat(), "last_label":periods[-1].isoformat(),
            "factor_support":result}


def _calendar_weekdays(start: date,end:date) -> set[date]:
    return {start+timedelta(days=i) for i in range((end-start).days+1) if (start+timedelta(days=i)).weekday()<5}


def _stat(a: list[Decimal], b: list[Decimal]) -> dict:
    if len(a)!=len(b):
        raise ValueError("paired support mismatch")
    xs,ys=[float(x) for x in a],[float(y) for y in b]
    corr = None
    if len(a)>1 and len(set(xs))>1 and len(set(ys))>1:
        corr = statistics.correlation(xs,ys)
        if not math.isfinite(corr):
            raise ValueError("nonfinite correlation")
    return {"pairs":len(a),"mean_a_percent":statistics.fmean(xs) if xs else None,
            "mean_b_percent":statistics.fmean(ys) if ys else None,
            "mean_a_minus_b_percent":statistics.fmean(x-y for x,y in zip(xs,ys)) if xs else None,
            "correlation":corr, "equal_printed_value_pairs":sum(x==y for x,y in zip(a,b))}


def paired(a: dict[date,Row],b:dict[date,Row]) -> dict:
    dates=sorted(set(a)&set(b))
    out={}
    for f in FACTORS:
        good=[d for d in dates if a[d][f] is not None and b[d][f] is not None]
        out[f]=_stat([a[d][f] for d in good],[b[d][f] for d in good])
    out["all_six_joint_periods"]=sum(all(a[d][f] is not None and b[d][f] is not None for f in FACTORS) for d in dates)
    out["common_date_labels"]=len(dates)
    return out


def _growth(values: list[Decimal]) -> Decimal:
    result=Decimal(1)
    for value in values:
        multiplier=1+value/100
        if multiplier<=0:
            raise ValueError("nonpositive gross total-return factor")
        result*=multiplier
    return result


def aggregate_daily(rows: dict[date,Row]) -> tuple[dict[date,Row],dict]:
    """Complete provider weekday-label month only; no holiday/session assertion.

    Mkt-RF daily percent plus RF recovers rounded total-market percent. Compound
    market and RF separately, subtract cumulative RF. Other four long-short
    factor spreads are arithmetic sums, not an investable compounding strategy.
    """
    months=sorted({d.replace(day=1) for d in rows})
    out={}
    missing_days=missing_value_months=0
    direct_compound_errors=[]
    with localcontext() as ctx:
        ctx.prec=34
        for month in months:
            last=month.replace(day=calendar.monthrange(month.year,month.month)[1])
            expected=sorted(_calendar_weekdays(month,last))
            if any(d not in rows for d in expected):
                missing_days+=1
                continue
            vals=[rows[d] for d in expected]
            if any(v[f] is None for v in vals for f in FACTORS):
                missing_value_months+=1
                continue
            rf=[v["RF"] for v in vals]
            excess=[v["Mkt-RF"] for v in vals]
            market=[x+y for x,y in zip(excess,rf)]
            rf_growth=_growth(rf)
            gross_market=_growth(market)
            monthly_excess=(gross_market-rf_growth)*100
            out[month]={"RF":(rf_growth-1)*100,"Mkt-RF":monthly_excess,
                        **{f:sum((v[f] for v in vals),Decimal(0)) for f in ("SMB","HML","RMW","CMA")}}
            # A diagnostic of the tempting but incorrect use of exponentiated excess
            # returns as market arithmetic; no economic portfolio interpretation.
            direct_compound_errors.append(abs(monthly_excess-(_growth(excess)-1)*100))
    return out,{"candidate_months":len(months),"complete_weekday_label_and_factor_months":len(out),
                "missing_weekday_label_months":missing_days,"missing_factor_months":missing_value_months,
                "max_abs_wrong_direct_excess_compound_gap_percentage_points":float(max(direct_compound_errors,default=Decimal(0))),
                "market_method":"compound rounded daily market total (Mkt-RF + RF) and RF separately, subtract cumulative RF",
                "long_short_method":"sum daily percentage spreads, not compounding investable long-short returns"}


def _utc(when:datetime)->datetime:
    if not isinstance(when,datetime) or when.tzinfo is None or when.utcoffset() is None:
        raise ValueError("aware decision/capture required")
    return when.astimezone(UTC)


def month_clock(month:date,capture:datetime,mode:str,lag_days:int|None=None)->datetime:
    boundary=datetime.combine(_next_month(month),time.min,UTC)
    if mode=="capture_only" and lag_days is None:
        instant=_utc(capture)
    elif mode=="publication_lag_proxy" and type(lag_days) is int and lag_days in LAGS:
        instant=boundary+timedelta(days=lag_days)
    else:
        raise ValueError("unknown mode or lag")
    if instant<boundary:
        raise ValueError("availability before completed source month")
    return instant


def month_lookup(periods:dict[date,Row],decision:datetime,capture:datetime,mode:str,lag_days:int|None=None)->tuple[str,int|None]:
    when=_utc(decision)
    # All six factor values required to represent a complete factor-vector observation.
    candidates=[d for d,r in periods.items() if all(r[f] is not None for f in FACTORS)
                and month_clock(d,capture,mode,lag_days)<=when]
    if not candidates:
        return "clock_unavailable",None
    d=max(candidates)
    age=12*(when.year-d.year)+when.month-d.month
    if age<1:
        raise ValueError("same/future source month")
    if age>3:
        return "stale",None
    return "supported",age


def _clock_audit(monthly:dict[date,Row],capture:datetime)->dict:
    schedule=[datetime.combine(m,time.min,UTC) for m in _month_sequence(date(2016,1,1),date(2024,12,1))]
    modes=[("capture_only",None),*(("publication_lag_proxy",lag) for lag in LAGS)]
    result={}
    for mode,lag in modes:
        counts={"decisions":len(schedule),"clock_unavailable":0,"stale":0,"supported":0,
                "age_1":0,"age_2":0,"age_3":0}
        for when in schedule:
            state,age=month_lookup(monthly,when,capture,mode,lag)
            counts[state]+=1
            if age is not None:
                counts[f"age_{age}"]+=1
        result["capture_only" if lag is None else f"proxy_{lag}_days"]=counts
    result["strict_just_before_capture"]=month_lookup(monthly,capture-timedelta(microseconds=1),capture,"capture_only")[0]
    result["strict_exact_capture"]=month_lookup(monthly,capture,capture,"capture_only")[0]
    return result


def audit_global_factors(root:Path)->dict:
    sources=load_sources(root)
    daily={k:sources[k].daily for k in DAILY_REGIONS}
    calendar_union=set.union(*(set(x) for x in daily.values()))
    calendar_intersection=set.intersection(*(set(x) for x in daily.values()))
    weekdays=_calendar_weekdays(DAILY_FIRST,DAILY_LAST)
    monthly={}
    month_audits={}
    for k,v in daily.items():
        monthly[k],month_audits[k]=aggregate_daily(v)
    monthly["emerging"]=sources["emerging"].monthly
    annual=sources["emerging"].annual
    common_months=set.intersection(*(set(x) for x in monthly.values()))
    all_six_months=sum(all(monthly[k][d][f] is not None for k in monthly for f in FACTORS) for d in common_months)
    daily_rf=sum(len({daily[k][d]["RF"] for k in daily})==1 for d in calendar_intersection)
    result={
        "schema":1,"scope":"historical descriptive local source audit; no trading or prediction",
        "sources":{"catalog_url":CATALOG_URL,"developed_method_url":DEVELOPED_URL,
                   "emerging_method_url":EMERGING_URL,"receipt_sha256":RECEIPT_SHA256,
                   "edition":"202610 Bloomberg database","zip_bytes_total":sum(s.size for s in SPECS),
                   "source_receipts":{s.key:s.receipt for s in SPECS},
                   "copyright":"Kenneth R. French data library; provider rights and commercial permission unverified",
                   "redistribution_cleared":False},
        "units":{"raw":"percentage-point simple returns in USD including dividends and capital gains",
                 "Mkt-RF":"regional value-weight market return minus US one-month Treasury bill rate",
                 "RF":"US one-month Treasury bill return by source frequency; daily printed rounding",
                 "SMB":"small minus big; HML high minus low book-to-market; RMW robust minus weak profitability; CMA conservative minus aggressive investment",
                 "missing":"-99.99 sentinel excluded, never zero"},
        "coverage":{**{k+"_daily":coverage(v) for k,v in daily.items()},
                    "emerging_monthly":coverage(monthly["emerging"]),
                    "emerging_annual":coverage(annual)},
        "daily_labels":{"union":len(calendar_union),"intersection":len(calendar_intersection),
                        "expected_weekday_labels":len(weekdays),"weekday_labels_absent_union":len(weekdays-calendar_union),
                        "weekday_labels_absent_intersection":len(weekdays-calendar_intersection),
                        "all_three_rf_equal_printed":daily_rf,
                        "all_three_factor_complete_common_dates":sum(all(daily[k][d][f] is not None for k in daily for f in FACTORS)for d in calendar_intersection),
                        "calendar_warning":"provider Monday-Friday labels, not independently validated exchange sessions/close times"},
        "daily_pair_descriptive":{f"{a}_vs_{b}":paired(daily[a],daily[b]) for a,b in combinations(DAILY_REGIONS,2)},
        "monthly_alignment":{"common_month_labels_all_four":len(common_months),
                             "all_four_all_six_complete_months":all_six_months,
                             "daily_to_monthly":month_audits,
                             "different_frequency_construction":True,
                             "paired_descriptive":{f"{a}_vs_{b}":paired(monthly[a],monthly[b]) for a,b in combinations(monthly,2)},
                             "annual_block_separate_not_in_monthly_comparisons":True,
                             "warning":"derived daily month returns/spread sums differ from independently formed monthly factors, differences not errors"},
        "clocks":{"fixed_lag_days_after_month_completion_utc":list(LAGS),"max_age_calendar_months":3,
                  "mode_warning":"lag assumptions unverified publication/revision times; strict capture is actual local 2026 retrieval only",
                  "hypothetical_month_start_decisions_2016_2024_no_labels":{k:_clock_audit(v,sources[k].captured_at) for k,v in monthly.items()}},
        "limits":{"developed_contains_regional_series_universes_no_independence_claim":True,
                  "shared_us_rf_no_independence_claim":True, "daily_rf_printed_rounding":True,
                  "monthly_and_annual_not_reconstructed_into_each_other":True,
                  "no_external_label_or_holdout":True,"no_historical_first_publication":True,
                  "no_market_forecast":True,"no_live_trading":True,"raw_rows_exported":False},
    }
    canonical=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=True)
    result["aggregate_sha256"]=hashlib.sha256(canonical.encode()).hexdigest()
    return result
