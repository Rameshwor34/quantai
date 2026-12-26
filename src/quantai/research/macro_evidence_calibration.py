"""Exact finite-cohort effect calibration of fixed, already examined CFTC OI models."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from fractions import Fraction
from itertools import combinations
from pathlib import Path

from quantai.data import cftc_current_bridge as ccurrent
from quantai.data import cftc_oi_ridge as ridge
from quantai.data import cftc_position_panel as history
from quantai.data import cftc_position_source as base
from quantai.data import treasury_macro as tsy
from quantai.research import cftc_macro_ridge_exploratory as macro
from quantai.research import treasury_current_coverage as current

BASELINE_PIN="3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075"
MACRO_PIN="b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52"
MARGIN=100  # 0.01 target percentage point; descriptive fixed margin only
RESOLUTION=1 # displayed target tick
MILLI=1000
WINDOWS=(("2023_untuned_validation",(2023,)),("2024",(2024,)),("2025",(2025,)),("2026_partial",(2026,)),
         ("2024_26_already_examined",(2024,2025,2026)))


@dataclass(frozen=True)
class Error:
    day: date
    code: str
    rounded_baseline: int
    rounded_macro: int
    rounded_zero: int
    unrounded_delta: Fraction


def frac(v: Fraction) -> list[int]:
    return [v.numerator,v.denominator]


def ceil(v: Fraction) -> int:
    return -((-v.numerator)//v.denominator)


def interval(v: Fraction) -> list[int]:
    """Outward exact milli-tick bounds; keep long denominators private."""
    n=v*MILLI
    return [n.numerator//n.denominator,ceil(n)]


def raw_prediction(x: tuple, beta: tuple) -> Fraction:
    if len(x)!=len(beta):
        raise ValueError("feature/model arity")
    return sum((b*v for b,v in zip(beta,x,strict=True)),Fraction())*10*ridge.SCALE/ridge.X_SCALE


def error_row(e: macro.Extended, previous: base.Row, target: base.Row, b: tuple,m: tuple) -> Error:
    p=e.original
    if p.day!=target.day or p.code!=target.code or (target.day-previous.day).days!=7 or not history.same(previous,target):
        raise ValueError("target pair identity")
    y=Fraction((target.oi-previous.oi)*100*ridge.SCALE,previous.oi)
    a=raw_prediction((ridge.X_SCALE,*p.x),b)
    c=raw_prediction(macro.vector(e),m)
    if round(y)!=p.y or round(a)!=ridge.predict(p,b) or round(c)!=macro.predict_macro(e,m):
        raise ValueError("exact rounding reconciliation")
    rb,rm,rz=abs(p.y-round(a)),abs(p.y-round(c)),abs(p.y)
    delta=abs(y-c)-abs(y-a)
    if abs(delta-Fraction(rm-rb))>2:
        raise ValueError("paired prediction/target rounding bound violated")
    return Error(p.day,p.code,rb,rm,rz,delta)


def quarter(d:date)->tuple[int,int]:
    return d.year,(d.month-1)//3+1


def calibrate(errors:list[Error],expected:dict)->dict:
    n=len(errors)
    if expected["targets"]!=n:
        raise ValueError("prior model support differs")
    if n<ridge.MIN_EVAL:
        if not expected["suppressed"]:
            raise ValueError("prior sparse cell mismatch")
        return {"targets":n,"suppressed":True}
    if expected["suppressed"] or len({e.day for e in errors})!=n or len({e.code for e in errors})!=1:
        raise ValueError("paired cohort mismatch")
    delta=[e.rounded_macro-e.rounded_baseline for e in errors]
    base_sum=sum(e.rounded_baseline for e in errors)
    macro_sum=sum(e.rounded_macro for e in errors)
    zero_sum=sum(e.rounded_zero for e in errors)
    if (sum(delta)!=expected["macro_minus_comparator_error_total_ticks"]["no_macro_ridge"]
            or round(Fraction(base_sum,n))!=expected["mae_ticks"]["no_macro_ridge"]
            or round(Fraction(macro_sum,n))!=expected["mae_ticks"]["macro_ridge"]
            or round(Fraction(zero_sum,n))!=expected["mae_ticks"]["zero"]):
        raise ValueError("prior fixed error receipt does not reconcile")
    exact=Fraction(sum(delta),n)
    displayed=round(Fraction(macro_sum,n))-round(Fraction(base_sum,n))
    if abs(Fraction(displayed)-exact)>1:
        raise ValueError("MAE display rounding bound violated")
    raw=sum((e.unrounded_delta for e in errors),Fraction())/n
    max_round=max(abs(e.unrounded_delta-d) for e,d in zip(errors,delta,strict=True))
    if max_round>2:
        raise ValueError("row rounding bound")
    groups=defaultdict(list)
    for e,d in zip(errors,delta,strict=True):
        groups[quarter(e.day)].append(d)
    equal_q=sum((Fraction(sum(v),len(v)) for v in groups.values()),Fraction())/len(groups)
    variants=[]
    invalid=0
    for pair in combinations(sorted(groups),2):
        remain=[d for key,values in groups.items() if key not in pair for d in values]
        if len(remain)<ridge.MIN_EVAL:
            invalid+=1
        else:
            variants.append(Fraction(sum(remain),len(remain)))
    bound=max([abs(exact),abs(equal_q),*(abs(v) for v in variants)])
    result={"targets":n,"suppressed":False,"quoted_error_sums_ticks":{"no_macro":base_sum,"macro":macro_sum,"zero":zero_sum},
            "macro_minus_no_macro_exact_mean_ticks":frac(exact),
            "separate_displayed_MAE_difference_ticks":displayed,
            "display_minus_exact_ticks":frac(Fraction(displayed)-exact),
            "fixed_model_unrounded_mean_delta_millitick_bounds":interval(raw),
            "unrounded_minus_rounded_mean_delta_millitick_bounds":interval(raw-exact),
            "max_per_row_quantization_effect_millitick_bounds":interval(max_round),
            "generic_row_quantization_bound_ticks":2,"generic_display_difference_bound_ticks":1,
            "relative_delta_vs_original_MAE_exact_fraction":frac(Fraction(sum(delta),base_sum)) if base_sum else None,
            "macro_minus_zero_exact_mean_ticks":frac(Fraction(macro_sum-zero_sum,n)),
            "no_macro_minus_zero_exact_mean_ticks":frac(Fraction(base_sum-zero_sum,n)),
            "calendar_quarters":len(groups),"equal_quarter_weight_mean_delta_ticks":frac(equal_q),
            "drop_two_quarters_valid":len(variants),"drop_two_quarters_insufficient":invalid,
            "drop_two_quarters_exact_min_max_mean_delta_ticks":[frac(min(variants)),frac(max(variants))] if variants else None,
            "worst_abs_displayed_support_mean_delta_ticks":frac(bound),
            "finite_support_within_practical_margin":bound<=MARGIN,
            "conservative_unrounded_support_abs_bound_ticks":frac(bound+2),
            "finite_support_within_margin_even_generic_quantization_bound":bound+2<=MARGIN,
            "finite_support_within_one_tick":bound<=RESOLUTION,
            "drop_two_support_available":bool(variants),
            "interpretation":"descriptive finite tested support only; not statistical equivalence or uncertainty interval"}
    return result


def decompose(rows:list[base.Row],axes:dict,ctx:macro.SlopeContext,expected:dict,prior_baseline:dict)->dict:
    panels=defaultdict(dict)
    for r in rows:
        if r.code in ridge.CODES:
            if r.day in panels[r.code]:
                raise ValueError("duplicate contract/date")
            panels[r.code][r.day]=r
    errors={}
    broad,guarded,matched={},{},{}
    for code in ridge.CODES:
        panel=panels[code]
        identities={(r.identity,r.units) for d,r in panel.items() if d.year<=2022 and not any(r.errors)}
        if len(identities)!=1:
            raise ValueError("training identity ambiguity")
        identity=next(iter(identities))
        broad[code],guarded[code],matched[code]=set(),set(),set()
        examples={}
        for y in ridge.YEARS:
            for d in axes[y]:
                _,e=ridge.example(panel,d)
                if e is None:
                    continue
                broad[code].add(d)
                item=panel[d]
                if (item.identity,item.units)!=identity:
                    continue
                guarded[code].add(d)
                _,slope=ctx.lookup(datetime.combine(d,time.min,UTC))
                if slope is not None:
                    matched[code].add(d)
                    examples[d]=macro.Extended(e,slope)
        train=[e for d,e in sorted(examples.items()) if d.year<=2022]
        if len(train)!=expected["matched_training"][code]["targets"]:
            raise ValueError("matched training changed")
        b=ridge.fit([e.original for e in train])
        m=macro.fit_macro(train)
        if b is None or m is None:
            raise ValueError("prior fitted model absent")
        errors[code]={d:error_row(e,panel[d-timedelta(days=7)],panel[d],b,m)
                      for d,e in examples.items() if d.year>=2023}
    output={}
    for label,years in WINDOWS:
        sets={name:{c:{d for d in cohort[c] if d.year in years} for c in ridge.CODES}
              for name,cohort in (("original_unrestricted",broad),("revised_identity_guard",guarded),("macro_matched",matched))}
        eligibility={k:{"per_code":{c:len(v[c]) for c in ridge.CODES},
                        "four_common":len(set.intersection(*v.values())),
                        "core_common":len(set.intersection(*(v[c] for c in history.CORE)))} for k,v in sets.items()}
        native=(prior_baseline["validation_2023_no_tuning"] if label=="2023_untuned_validation" else
                prior_baseline["frozen_holdout"]["2024-2026_holdout" if label=="2024_26_already_examined" else label])
        revised=eligibility["revised_identity_guard"]
        if (revised["four_common"]!=native["all_four_common_targets"] or revised["core_common"]!=native["core_three_common_targets"]
                or any(revised["per_code"][c]!=native["contracts"][c]["per_code"]["targets"] for c in ridge.CODES)):
            raise ValueError("prior native revised support differs")
        mset=sets["macro_matched"]
        four=set.intersection(*mset.values())
        core=set.intersection(*(mset[c] for c in history.CORE))
        old=expected["evaluation"][label]
        if len(four)!=old["four_common_targets"] or len(core)!=old["core_common_targets"]:
            raise ValueError("prior common support differs")
        comparisons={}
        for code in ridge.CODES:
            modes={"per_contract":mset[code],"four_common":four}
            if code in history.CORE:
                modes["core_common"]=core
            comparisons[code]={key:calibrate([errors[code][d] for d in sorted(v)],old["contracts"][code][key])
                               for key,v in modes.items()}
        output[label]={"eligibility":eligibility,"calibration":comparisons}
    return output


def receipt_bytes(historical:Path,cftc:Path,archive:Path,treasury:Path)->bytes:
    baseline=ridge.receipt_bytes(historical,cftc)
    old_macro=macro.receipt_bytes(historical,cftc,archive,treasury)
    if hashlib.sha256(baseline).hexdigest()!=BASELINE_PIN or hashlib.sha256(old_macro).hexdigest()!=MACRO_PIN:
        raise ValueError("prior fixed receipts differ")
    expected=json.loads(old_macro)["results"]
    rows,axes=[],{}
    for y in ridge.YEARS:
        if y<=2024:
            s=history.spec(y)
            rows.extend(history.parse_year(base.pinned(historical/s.file,s.sha,4_000_000),y))
            axes[y]=history.axis(y)
        else:
            s=ccurrent.spec(y)
            rows.extend(ccurrent.parse_archive(base.pinned(cftc/s.file,s.sha,4_000_000),y))
            axes[y]=ccurrent.axis(y)
    old=tsy.load_pinned_sources(archive)
    counts,_=current.load(treasury)
    nominal,_,_=current.combine(old,counts)
    result={"schema":"quantai-macro-evidence-calibration-v1",
            "classification":"actual prior fixed model precision and finite descriptive effect audit; already examined data",
            "sources":{"original_revised_baseline_sha256":BASELINE_PIN,"prior_macro_extension_sha256":MACRO_PIN,
                       "CFTC_bridge_sha256":ridge.CURRENT_REFERENCE_PIN,"Treasury_archive_sha256":tsy.RECEIPT_SHA256,
                       "Treasury_current_sha256":current.RECEIPT_SHA},
            "protocol":{"practical_margin_ticks":MARGIN,"numerical_resolution_ticks":RESOLUTION,
                        "target_ticks_per_percentage_point":ridge.SCALE,"raw_precision":"same frozen fitted rational coefficients; exact raw OI target ratio and unrounded predictions; no refit for precision",
                        "block_test":"equal weight calendar-quarter means, remove any two distinct whole calendar quarters, retain >=20 observations; no model changes",
                        "prior_rounding_reconciliation":"verify prior native receipt, exact integer error totals, separate rounded MAE vs exact paired mean",
                        "effect_bound":"max abs original event-weighted/equal-quarter/drop-two means; alternative supports not iid; not inference or equivalence test",
                        "eligibility":"original unrestricted vs prior revised training-identity guard vs macro supported; no new tuning"},
            "results":decompose(rows,axes,macro.SlopeContext(nominal),expected,json.loads(baseline)["results"]),
            "claims":{"historical_as_issued_verified":False,"pristine_holdout":False,"inferential_equivalence":False,
                      "causal_effect":False,"forecast_edge_verified":False,"investment_return_prediction":False,
                      "actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False},
            "limitations":["fixed descriptive threshold not economically calibrated and not statistical equivalence",
                           "source revision measurement unknown; exact arithmetic only on latest captured values",
                           "quarter deletion tests finite sensitivity, not random resampling or confidence intervals",
                           "multiple overlapping contract/common/year cells not independent and no pooled units",
                           "the previous sample and identity guard were examined; no new model or candidate tuning"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
