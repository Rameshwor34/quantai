"""Actual ECB/BIS Asia-Pacific source-quality diagnostic; RBA request blocked."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import bis_policy_rate as bis
from quantai.data import ecb_reference_fx as ecb
from quantai.paper.journal import _checked_local_path, read_bounded

RBA_FAILED_SHA="c06c09bec209370db3cca78cf3a9f3572f5e34f528ce6fba39af028d4370ffb3"
RBA_URL="https://www.rba.gov.au/statistics/tables/csv/f11.1-data.csv"
AREAS={"AU":("Australia","AUD"),"NZ":("New Zealand","NZD"),"JP":("Japan","JPY"),
       "CN":("China","CNY"),"KR":("Korea","KRW"),"IN":("India","INR")}
FOREIGN=tuple(a for a in AREAS if a!="AU")
WINDOWS=((2019,2021),(2022,2024),(2025,2026))
FIRST=date(2019,1,1)
LAST_DAY=date(2026,12,24)
LAST_COMPLETE=date(2026,11,1)
MAX_GAP=4


def shift(m:date)->date:
    if m.day!=1:
        raise ValueError("monthly label required")
    return date(m.year+(m.month==12),m.month%12+1,1)


def month_axis(a:int,b:int)->tuple[date,...]:
    out=[]
    m=date(a,1,1)
    while m<=min(date(b,12,1),LAST_COMPLETE):
        out.append(m)
        m=shift(m)
    return tuple(out)


def pinned_failure(path:Path)->dict:
    blob=read_bounded(path,4096)
    if hashlib.sha256(blob).hexdigest()!=RBA_FAILED_SHA:
        raise ValueError("RBA failed receipt mismatch")
    result=json.loads(blob)
    if result!={"source":RBA_URL,"method":"GET","request_start_utc":"2026-12-26T07:20:30.575353+00:00",
               "status":403,"reason":"HTTPError"}:
        raise ValueError("unexpected RBA failure")
    return result


def quote(row:ecb.ReferenceRow,area:str)->Fraction|None:
    if area not in FOREIGN:
        raise ValueError("foreign area required")
    currency=AREAS[area][1]
    q=ecb.cross_rate(row,"AUD",currency)
    rev=ecb.cross_rate(row,currency,"AUD")
    usd_aud=ecb.cross_rate(row,"AUD","USD")
    usd_other=ecb.cross_rate(row,"USD",currency)
    if q is None:
        if rev is not None:
            raise ValueError("cross availability inconsistent")
        return None
    if q<=0 or rev is None or q*rev!=1:
        raise ValueError("reciprocal identity mismatch")
    if usd_aud is not None and usd_other is not None and q!=usd_aud*usd_other:
        raise ValueError("triangle identity mismatch")
    return q


def status(s:bis.Series,d:date,first:date,last:date)->str:
    if d in s.observations:
        if d in s.explicit_nan:
            raise ValueError("present and explicit missing")
        return "observed"
    if d in s.explicit_nan:
        return "explicit_missing"
    if d<first:
        return "before_first_valid"
    if d>last:
        return "after_last_valid"
    return "internal_blank"


def native_inputs(root:Path)->tuple[bis.Pilot,ecb.Archive]:
    for n in (bis.ZIP,bis.RECEIPT,"eurofxref-hist.zip","ecb-source-receipt.json"):
        _checked_local_path(root/n,exists=True)
    rates=bis.load_pilot(root)
    fx=ecb.load_archive(root/"eurofxref-hist.zip",root/"ecb-source-receipt.json",ecb.ARCHIVE_SHA,ecb.RECEIPT_SHA)
    if fx.rows[-1].day!=LAST_DAY or len(fx.rows)!=7165:
        raise ValueError("expected ECB capture coverage mismatch")
    for area,(name,currency) in AREAS.items():
        if any(rates.series[f,area].area!=name for f in ("D","M")) or currency not in fx.rows[-1].rates:
            raise ValueError("regional source identity mismatch")
    return rates,fx


def validate_series(daily:dict,monthly:dict)->None:
    if set(daily)!=set(AREAS) or set(monthly)!=set(AREAS):
        raise ValueError("exact regional area mappings required")
    for area in AREAS:
        for freq,s in (("D",daily[area]),("M",monthly[area])):
            if s.freq!=freq or s.code!=area or s.area!=AREAS[area][0] or not s.observations:
                raise ValueError("unexpected regional series identity")
            if set(s.observations)&s.explicit_nan or any(type(v) is not int for v in s.observations.values()):
                raise ValueError("invalid rate state")


def month_checks(rows:dict[date,list],daily:dict,monthly:dict,months:tuple[date,...],allowed:tuple[str,...])->dict:
    counts={"completed_month_labels":len(months),"no_reference_month":0,"no_common_daily_label":0,
            "common_daily_label_too_early":0,"missing_direct_monthly_any_area":0,
            "eligible_same_month_comparisons":0,"last_joint_equals_reference_terminal":0,
            "earlier_than_reference_terminal":0}
    per={a:{"same_month_compares":0,"equal_differential":0,"different_differential":0,
            "max_abs_differential_delta_ticks":0} for a in allowed if a!="AU"}
    for m in months:
        rr=rows.get(m,[])
        if not rr:
            counts["no_reference_month"]+=1
            continue
        terminal=rr[-1][0]
        direct=[monthly[a].observations.get(m) for a in allowed]
        # Explicit common cohort on original ECB labels, all allowed FX quotes
        # and observed BIS daily policy rates. Terminal gap to calendar month-end.
        good=[d for d,q in rr if all(a=="AU" or q[a] is not None for a in allowed)
              and all(d in daily[a].observations for a in allowed)]
        if not good:
            counts["no_common_daily_label"]+=1
        if any(x is None for x in direct):
            counts["missing_direct_monthly_any_area"]+=1
        if not good:
            continue
        last=good[-1]
        if (shift(m)-timedelta(days=1)-last).days>MAX_GAP:
            counts["common_daily_label_too_early"]+=1
            continue
        if any(x is None for x in direct):
            continue
        counts["eligible_same_month_comparisons"]+=1
        counts["last_joint_equals_reference_terminal"]+=last==terminal
        counts["earlier_than_reference_terminal"]+=last!=terminal
        for area in per:
            daily_diff=daily["AU"].observations[last]-daily[area].observations[last]
            monthly_diff=monthly["AU"].observations[m]-monthly[area].observations[m]
            diff=daily_diff-monthly_diff
            x=per[area]
            x["same_month_compares"]+=1
            x["equal_differential"]+=diff==0
            x["different_differential"]+=diff!=0
            x["max_abs_differential_delta_ticks"]=max(x["max_abs_differential_delta_ticks"],abs(diff))
    # Unknown discrepancy magnitude if zero eligible pairs, not a zero residual.
    for x in per.values():
        if not x["same_month_compares"]:
            x["max_abs_differential_delta_ticks"]=None
    return {"counts":counts,"differential_mechanical_comparison":per}


def study(fx_rows:tuple[ecb.ReferenceRow,...],daily:dict,monthly:dict)->dict:
    validate_series(daily,monthly)
    ends={a:(min(daily[a].observations),max(daily[a].observations)) for a in AREAS}
    months_all=defaultdict(list)
    observations=[]
    previous=date.min
    for row in fx_rows:
        if row.day<=previous:
            raise ValueError("unordered or duplicate FX source label")
        previous=row.day
        if not FIRST<=row.day<=LAST_DAY:
            continue
        q={a:quote(row,a) for a in FOREIGN}
        s={a:status(daily[a],row.day,*ends[a]) for a in AREAS}
        observations.append((row.day,q,s))
        months_all[row.day.replace(day=1)].append((row.day,q))
    results={}
    for a,b in WINDOWS:
        obs=[x for x in observations if a<=x[0].year<=b]
        daily_counts={"reference_source_labels":len(obs),
                      "all_five_aud_cross_quotes":sum(all(v is not None for v in q.values()) for _,q,_ in obs),
                      "all_six_policy_daily_observed":sum(all(v=="observed" for v in s.values()) for _,_,s in obs),
                      "all_six_policy_and_five_cross_common":sum(all(v is not None for v in q.values()) and
                                                                  all(v=="observed" for v in s.values()) for _,q,s in obs)}
        per={}
        for area in FOREIGN:
            per[area]={"aud_cross_observed":sum(q[area] is not None for _,q,_ in obs),
                       "area_daily_state_counts":dict(Counter(s[area] for _,_,s in obs)),
                       "aud_daily_state_counts":dict(Counter(s["AU"] for _,_,s in obs)),
                       "pair_fx_and_both_policy_common":sum(q[area] is not None and s[area]==s["AU"]=="observed" for _,q,s in obs)}
        results[f"{a}-{b}"]={"daily_common":daily_counts,"per_pair_daily":per,
            "all_six_monthly_common":month_checks(months_all,daily,monthly,month_axis(a,b),tuple(AREAS)),
            "pair_specific_monthly":{c:month_checks(months_all,daily,monthly,month_axis(a,b),("AU",c)) for c in FOREIGN}}
    frontier={a:{"latest_daily_observed_label":max(daily[a].observations).isoformat(),
                 "latest_monthly_observed_label":max(monthly[a].observations).isoformat(),
                 "daily_label_gap_from_latest_reference":(LAST_DAY-max(daily[a].observations)).days,
                 "monthly_label_gap_from_latest_complete_month":12*(LAST_COMPLETE.year-max(monthly[a].observations).year)+LAST_COMPLETE.month-max(monthly[a].observations).month}
              for a in AREAS}
    return {"windows":results,"latest_source_label_frontier":frontier}


def receipt_bytes(root:Path,blocked_rba_receipt:Path)->bytes:
    blocked=pinned_failure(blocked_rba_receipt)
    rates,fx=native_inputs(Path(root))
    result={
        "schema":"quantai-asia-pacific-existing-source-quality-v1",
        "status":"RBA acquisition blocked; actual existing ECB and BIS captures analyzed separately",
        "new_source":{"RBA_failed_receipt_sha256":RBA_FAILED_SHA,"attempt":blocked,
                      "official_index":"https://www.rba.gov.au/statistics/historical-data.html",
                      "terms":"https://www.rba.gov.au/copyright/",
                      "metadata":"https://www.rba.gov.au/statistics/frequency/definitions-sources.html",
                      "rba_payload_admitted":False},
        "existing_sources":{"ECB":{"archive_sha256":fx.zip_digest,"receipt_sha256":fx.receipt_digest,
                                   "capture_utc":fx.capture.isoformat(),"metadata":ecb.ECB_REFERENCE,"terms":ecb.ECB_TERMS},
                            "BIS":{"archive_sha256":bis.ZIP_SHA256,"receipt_sha256":bis.RECEIPT_SHA256,
                                   "capture_utc":bis.CAPTURE.isoformat(),"metadata":bis.METADATA_URL,"terms":bis.TERMS_URL},
                            "rights":"conditional-review, research only; no raw redistribution"},
        "protocol":{"areas":{a:{"name":name,"currency":ccy} for a,(name,ccy) in AREAS.items()},
                    "quote":"ECB derived foreign currency units per AUD; reciprocal and USD-triangle exact arithmetic identities, not independent price validation",
                    "daily_axis":"actual ECB reported dates; no inferred market calendar or publication time",
                    "rate_state":"observed, explicit missing, before first valid, after last valid, internal blank; no forward fill",
                    "comparison":"same-month BIS direct monthly policy-rate differential vs last exact joint ECB+BIS daily label within 4 calendar days of month end; all-six vs pair-specific support",
                    "rate_units":"BIS integer ticks of 0.0001 percentage point = 0.01 bp; policy-rate instrument definitions may vary",
                    "windows":[list(w) for w in WINDOWS],"complete_month_cutoff":LAST_COMPLETE.isoformat(),
                    "2026_daily_cutoff":LAST_DAY.isoformat(),
                    "frontier":"source label gap not release latency, freshness breach, or actual late publication",
                    "actual_as_issued_verified":False},
        "actual_existing_source_results":study(fx.rows,{a:rates.series["D",a] for a in AREAS},
                                                {a:rates.series["M",a] for a in AREAS}),
        "claims":{"new_RBA_data_acquired":False,"new_source_coverage_measured":False,
                  "existing_ECB_BIS_actual_admitted":True,"as_issued_verified":False,"source_lateness_verified":False,
                  "independent_reference_validation":False,"forecast_or_edge":False,"causal_effect":False,
                  "orders_authorized":False,"commercial_clearance":False,"raw_rows_exported":False},
        "limitations":["RBA HTTP403, no retries or bypass; no RBA observations analyzed",
            "shared ECB source arithmetic is not a second quote or execution-quality test",
            "BIS policy instrument conventions and historical gaps differ; monthly vs daily label comparison not revision audit",
            "latest-capture history, no true release-time archive, no actual quote or portfolio valuation, trade or return prediction"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
