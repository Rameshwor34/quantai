"""Pinned Treasury bill convention and CFTC weekly-context coverage research."""
from __future__ import annotations

import hashlib
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_current_bridge as cot
from quantai.data import cftc_position_panel as panel
from quantai.data import cftc_position_source as cbase
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path

BRIDGE_SHA="6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d"
CODES=panel.SELECTED
CORE=panel.CORE
YEARS=tuple(range(2019,2027))
WINDOWS=((2019,2021),(2022,2024),(2025,2026))
LAGS=(1,2,7)
CAPS=(7,10)
SCENARIOS=tuple((lag,cap) for lag in LAGS for cap in CAPS)
MIN_N=20
SCALE=10_000  # ticks per percentage point of OI change
LAST_WEEKLY=date(2026,12,8)
REGIMES=("below_1pct","1_to_below_3pct","at_least_3pct")


def bp(value:Decimal|None)->int|None:
    if value is None:
        return None
    if not isinstance(value,Decimal) or not value.is_finite():
        raise ValueError("finite Treasury quote required")
    v=Fraction(value)*100
    if v.denominator!=1:
        raise ValueError("unexpected basis point precision")
    return int(v)


def regime(value:int)->str:
    if type(value) is not int:
        raise ValueError("integer annual quote bp required")
    return REGIMES[0] if value<100 else REGIMES[1] if value<300 else REGIMES[2]


class TreasuryContext:
    """Choose latest nominal label first; no older complete-leg fallback."""
    def __init__(self,nominal:dict,bill:dict):
        if not nominal or not bill:
            raise ValueError("nonempty source tables required")
        self.nominal=nominal
        self.bill=bill
        self.labels=tuple(sorted(nominal))
        self.clocks={lag:tuple(datetime.combine(d+timedelta(days=lag),time.min,tsy.NY).astimezone(UTC)
                               for d in self.labels) for lag in LAGS}

    def lookup(self,issue:datetime,lag:int,max_age:int)->tuple[str,dict|None]:
        if issue.tzinfo is None or issue.utcoffset()!=timedelta(0) or (lag,max_age) not in SCENARIOS:
            raise ValueError("unregistered UTC scenario")
        pos=bisect_left(self.clocks[lag],issue)-1  # strict earlier
        if pos<0:
            return "no_prior_source_label",None
        d=self.labels[pos]
        if not self.clocks[lag][pos]<issue:
            raise ValueError("lookahead")
        local=issue.astimezone(tsy.NY).date()
        age=(local-d).days
        if age<0:
            raise ValueError("future source date")
        if local>self.labels[-1]:
            return "outside_archive_as_of_local_date",None
        if age>max_age:
            return "latest_label_stale",None
        n=self.nominal[d]
        bills=self.bill.get(d)
        if bills is None:
            return "no_same_label_bill_row",None
        v=[bp(n.get("10 Yr")),bp(n.get("2 Yr")),
           bp(bills.get("13 WEEKS COUPON EQUIVALENT")),bp(bills.get("13 WEEKS BANK DISCOUNT"))]
        if any(x is None for x in v):
            return "missing_exact_leg",None
        ten,two,coupon,discount=v
        return "supported",{"label":d,"age":age,"coupon_regime":regime(coupon),"discount_regime":regime(discount),
                              "curve_inverted":ten-two<0,"coupon_minus_discount_bp":coupon-discount}


def weekly_record(rows:dict[date,cbase.Row],day:date)->tuple[str,int|None]:
    # Historical issue at target Tuesday midnight UTC. Latest CFTC proxy
    # report label d-14 at fixed +8 UTC calendar days, strict before issue.
    if day.weekday()!=1 or day>LAST_WEEKLY:
        return "not_registered_weekly_target",None
    dates=[day-timedelta(days=7*i) for i in range(4)]
    # d and d-7 are future-label outcome endpoints, never predictors.
    # d-14 and d-21 are the prior completed weekly-context endpoints.
    if any(d not in rows for d in dates):
        return "missing_exact_week_chain",None
    rr=[rows[d] for d in dates]
    if any(r.day!=d for r,d in zip(rr,dates,strict=True)):
        raise ValueError("key/report label mismatch")
    if not all(panel.same(a,b) for a,b in zip(rr[1:],rr[:-1],strict=True)):
        return "noncomparable_or_unreconciled_chain",None
    if not dates[2]+timedelta(days=8)<day or dates[1]+timedelta(days=8)<day:
        raise ValueError("CFTC lookahead")
    if rr[0].oi<=0 or rr[1].oi<=0:
        raise ValueError("nonpositive reported OI")
    return "supported",round(Fraction((rr[0].oi-rr[1].oi)*100*SCALE,rr[1].oi))


def descriptive(values:list[int])->dict:
    if len(values)<MIN_N:
        return {"targets":len(values),"suppressed":True}
    return {"targets":len(values),"suppressed":False,
            "negative_target_count":sum(v<0 for v in values),
            "mean_absolute_oi_change_ticks":round(Fraction(sum(abs(v) for v in values),len(values)))}


def regime_cells(records:dict[date,int],contexts:dict[date,dict])->dict:
    if set(records)!=set(contexts):
        raise ValueError("unpaired context/outcome support")
    return {"targets":len(records),
            "coupon_regime_cells":{g:descriptive([v for d,v in records.items() if contexts[d]["coupon_regime"]==g]) for g in REGIMES},
            "inversion_cells":{str(flag).lower():descriptive([v for d,v in records.items() if contexts[d]["curve_inverted"]==flag])
                               for flag in (False,True)},
            "bill_convention_regime_disagreement":sum(x["coupon_regime"]!=x["discount_regime"] for x in contexts.values()),
            "age_days_range":[min(x["age"] for x in contexts.values()),max(x["age"] for x in contexts.values())] if contexts else None}


def study(cftc_rows:list[cbase.Row],axes:dict,ctx:TreasuryContext)->dict:
    if set(axes)!=set(YEARS):
        raise ValueError("unregistered CFTC years")
    panels=defaultdict(dict)
    for r in cftc_rows:
        if r.code in CODES:
            if r.day in panels[r.code]:
                raise ValueError("duplicate code/report date")
            panels[r.code][r.day]=r
    if set(panels)!=set(CODES):
        raise ValueError("missing selected code")
    result={}
    for a,b in WINDOWS:
        labels=sorted(d for y in range(a,b+1) for d in axes[y])
        if len(labels)!=len(set(labels)):
            raise ValueError("duplicate cross-year report label")
        weekly={}
        status={}
        for code in CODES:
            good={}
            counts=Counter()
            for d in labels:
                state,value=weekly_record(panels[code],d)
                counts[state]+=1
                if value is not None:
                    good[d]=value
            weekly[code]=good
            status[code]=dict(counts)
        eligible=set.intersection(*(set(weekly[c]) for c in CODES))
        core=set.intersection(*(set(weekly[c]) for c in CORE))
        # Treasury issue eligibility audited on the same registered CFTC issue
        # dates, independent of availability of ex-post target outcome.
        contexts={}
        coverage={}
        for lag,cap in SCENARIOS:
            key=f"lag{lag}_age{cap}"
            known={}
            reasons=Counter()
            for d in labels:
                if d.weekday()!=1 or d>LAST_WEEKLY:
                    reasons["not_registered_weekly_target"]+=1
                    continue
                issue=datetime.combine(d,time.min,UTC)
                reason,x=ctx.lookup(issue,lag,cap)
                reasons[reason]+=1
                if x is not None:
                    known[d]=x
            contexts[key]=known
            coverage[key]=dict(reasons)
        joint_all=set.intersection(*(set(x) for x in contexts.values()))
        core_all=core&joint_all
        all_four=eligible&joint_all
        scenario_results={}
        for k,known in contexts.items():
            dates=set(known)
            per={}
            for code in CODES:
                # Separately show scenario-specific and invariant
                # common support; never pool OI across instruments.
                one=dates&set(weekly[code])
                stable=joint_all&set(weekly[code])
                per[code]={
                    "scenario_specific":regime_cells({d:weekly[code][d] for d in one},{d:known[d] for d in one}),
                    "all_scenarios_per_code":regime_cells({d:weekly[code][d] for d in stable},{d:known[d] for d in stable}),
                    "all_scenarios_four_codes":regime_cells({d:weekly[code][d] for d in all_four},{d:known[d] for d in all_four})}
                if code in CORE:
                    per[code]["all_scenarios_core_three"]=regime_cells({d:weekly[code][d] for d in core_all},
                                                                      {d:known[d] for d in core_all})
            scenario_results[k]={"treasury_coverage":coverage[k],"scenario_specific_four_code_targets":len(dates&eligible),
                                 "scenario_specific_core_targets":len(dates&core),"per_code":per}
        result[f"{a}-{b}"]={"registered_report_labels":len(labels),"cftc_weekly_coverage_by_code":status,
            "core_three_cftc_only_targets":len(core),"all_four_cftc_only_targets":len(eligible),
            "treasury_all_scenarios_common_labels":len(joint_all),"all_scenarios_core_targets":len(core_all),
            "all_scenarios_four_code_targets":len(all_four),"scenarios":scenario_results,
            "capture_only_possible_historical_issue_labels":0,
            "lag_agreement_on_all_six_scenario_labels":{
                "coupon_regime_all_equal":sum(len({v[d]["coupon_regime"] for v in contexts.values()})==1 for d in joint_all),
                "curve_inversion_all_equal":sum(len({v[d]["curve_inverted"] for v in contexts.values()})==1 for d in joint_all),
                "selected_source_label_all_equal":sum(len({v[d]["label"] for v in contexts.values()})==1 for d in joint_all)}}
    return result


def receipt_bytes(treasury_root:Path,historical_root:Path,current_root:Path)->bytes:
    treasury_root=Path(treasury_root)
    historical_root=Path(historical_root)
    current_root=Path(current_root)
    for name in ("source_receipt.json",*(s.filename for s in tsy.SOURCES)):
        _checked_local_path(treasury_root/name,exists=True)
    treasury=tsy.load_pinned_sources(treasury_root)
    bridge=hashlib.sha256(cot.receipt_bytes(current_root,historical_root)).hexdigest()
    if bridge!=BRIDGE_SHA:
        raise ValueError("existing CFTC capture bridge changed")
    rows=[]
    axes={}
    for y in YEARS:
        if y<=2024:
            s=panel.spec(y)
            rows.extend(panel.parse_year(cbase.pinned(historical_root/s.file,s.sha,4_000_000),y))
            axes[y]=panel.axis(y)
        else:
            s=cot.spec(y)
            rows.extend(cot.parse_archive(cbase.pinned(current_root/s.file,s.sha,4_000_000),y))
            axes[y]=cot.axis(y)
    result={"schema":"quantai-treasury-cftc-regime-coverage-v1",
        "status":"actual existing-source retrospective context coverage, not a strategy/model",
        "sources":{"Treasury":{"receipt_sha256":tsy.RECEIPT_SHA256,"archive_pins":{s.key:s.sha256 for s in tsy.SOURCES},
                               "metadata":tsy.METHODOLOGY_URL,"bill_method":tsy.BILL_URL,
                               "rights":"conditional-review","last_archive_label":"2024-12-31"},
                   "CFTC":{"bridge_sha256":bridge,"historical_panel_sha256":cot.HISTORICAL_AGGREGATE_SHA,
                           "metadata":cbase.INDEX,"rights":"conditional-review"}},
        "protocol":{"windows":[list(w) for w in WINDOWS],"selected_codes":list(CODES),
            "issue_clock":"CFTC Tuesday target d at 00 UTC, exact source label; no verified session/release time",
            "cftc_prior_context":"fixed 8 calendar-day UTC lag; d-14,d-21 preceding exact chain; d,d-7 used only as retrospective outcome",
            "treasury_availability_proxy":"report label + 1,2,7 local calendar days midnight America/New_York; strictly before issue",
            "treasury_max_local_calendar_age_days":list(CAPS),"no_source_label_fallback":True,
            "treasury_regime":"13wk annual coupon-equivalent quote <1%, 1 to <3%, >=3%; separate bank-discount convention disagreement and 10y-2y nominal quote inversion; not risk-free realized returns",
            "same_date_legs":"choose latest eligible nominal source label before checking exact bill and two nominal tenor quotes; no older fallback",
            "target":"retrospective exact weekly OI contract count percent change; not prediction, price or return",
            "units_ticks_per_percent":SCALE,"minimum_descriptive_targets":MIN_N,
            "joint_support":"scenario-specific, all-scenario per-code, all-scenario core-three and all-four fixed shared targets; no cross-instrument pooled errors",
            "capture_only":"all actual source captures occurred after these historical issues, no actual historical admissibility"},
        "actual_results":study(rows,axes,TreasuryContext(treasury["nominal"].rows,treasury["bill"].rows)),
        "claims":{"historical_as_issued_verified":False,"actual_availability_verified":False,"risk_free_return_estimated":False,
                  "investment_signal":False,"forecast_or_edge":False,"causal_effect":False,"actual_orders":False,
                  "commercial_clearance":False,"raw_rows_exported":False},
        "limitations":["annual quote convention differs from holding-period realized risk-free return",
                       "latest-capture archive revised, fixed release-lag proxies do not prove actual data availability",
                       "2025–26 CFTC observed archive beyond 2024 Treasury history; do not fill old Treasury quote into these years",
                       "threshold cells depend on sample coverage and time period; no causal inference, trade or market price prediction",
                       "no actual trading calendar, expected performance, portfolio valuation, customer or commercial claim"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
