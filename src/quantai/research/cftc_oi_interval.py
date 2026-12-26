"""Fixed retrospective CFTC OI interval baselines, no forecast or coverage guarantee."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_current_bridge as current
from quantai.data import cftc_oi_ridge as ridge
from quantai.data import cftc_position_panel as history
from quantai.data import cftc_position_source as base

BASELINE_PIN="3fa6e17405453abd9e6868a8f8fe8303cbf461d326b9d5267ff76157142e5075"
MACRO_DECLINED_PIN="b380ef354e901e2bb46214f0d24a8545c39f191764054b9ae2ca673cafd7ba52"
NAMES=("zero","persistence","ridge")
MIN_QUARTER=5
ALPHA=Fraction(1,10)
WINDOWS=(("2024",(2024,)),("2025",(2025,)),("2026_partial",(2026,)),("2024-2026_holdout",(2024,2025,2026)))


def pair(v:Fraction)->list[int]:
    return [v.numerator,v.denominator]


@dataclass(frozen=True)
class Calibrated:
    radius:int
    n:int
    rank:int


def calibration(residuals:list[int])->Calibrated|None:
    if any(type(v) is not int or v<0 for v in residuals):
        raise ValueError("absolute integer calibration residuals required")
    n=len(residuals)
    rank=(9*(n+1)+9)//10
    if n<ridge.MIN_EVAL or rank>n:
        return None
    return Calibrated(sorted(residuals)[rank-1],n,rank)


def centers(e:ridge.Example,beta:tuple)->dict:
    return {"zero":0,"persistence":e.persistence,"ridge":ridge.predict(e,beta)}


def calibrate(examples:list[ridge.Example],beta:tuple)->dict[str,Calibrated|None]:
    if (any(e.day.year!=2023 for e in examples) or len({e.day for e in examples})!=len(examples)
            or len({e.code for e in examples})>1):
        raise ValueError("strict calibration year, one contract and unique day")
    residuals=defaultdict(list)
    for e in examples:
        for key,v in centers(e,beta).items():
            residuals[key].append(abs(e.y-v))
    return {key:calibration(residuals[key]) for key in NAMES}


def score(y:int,center:int,radius:int)->tuple[int,str,bool]:
    if any(type(v) is not int for v in (y,center,radius)) or radius<0:
        raise ValueError("integer interval inputs")
    low,high=center-radius,center+radius
    if y<low:
        status,penalty="below",20*(low-y)
    elif y>high:
        status,penalty="above",20*(y-high)
    else:
        status,penalty="covered",0
    # Negative 100 percent is the limiting possible OI change, not a realized
    # price return. This unconstrained benchmark is intentionally not clipped.
    return high-low+penalty,status,low<=-100*ridge.SCALE


def quarter(d:date)->tuple[int,int]:
    return d.year,(d.month-1)//3+1


def evaluate(examples:list[ridge.Example],beta:tuple,radii:dict,prior:dict)->dict:
    n=len(examples)
    if prior["targets"]!=n:
        raise ValueError("prior comparison support differs")
    if n<ridge.MIN_EVAL or any(radii[k] is None for k in NAMES):
        return {"targets":n,"suppressed":True,"reason":"insufficient calibration or evaluation support"}
    if (prior["suppressed"] or any(e.day.year<2024 for e in examples)
            or len({e.day for e in examples})!=n or len({e.code for e in examples})!=1):
        raise ValueError("invalid paired later evaluation")
    if set(radii)!=set(NAMES):
        raise ValueError("unexpected interval policy")
    stats={}
    for key in NAMES:
        radius=radii[key].radius
        totals=Counter()
        by_q=defaultdict(Counter)
        for e in examples:
            center=centers(e,beta)[key]
            loss,status,domain=score(e.y,center,radius)
            totals[status]+=1
            totals["score"]+=loss
            totals["point_error"]+=abs(e.y-center)
            totals["lower_domain_or_below"]+=domain
            bucket=by_q[quarter(e.day)]
            bucket["n"]+=1
            bucket["covered"]+=status=="covered"
        if round(Fraction(totals["point_error"],n))!=prior["mae_ticks"][key]:
            raise ValueError("prior point errors mismatch")
        support=[Fraction(v["covered"],v["n"]) for v in by_q.values() if v["n"]>=MIN_QUARTER]
        stats[key]={"targets":n,"radius_ticks":radius,"width_ticks":2*radius,
                    "covered":totals["covered"],"below":totals["below"],"above":totals["above"],
                    "coverage_fraction":pair(Fraction(totals["covered"],n)),
                    "observed_minus_nominal_coverage_fraction":pair(Fraction(totals["covered"],n)-(1-ALPHA)),
                    "interval_score_sum_ticks":totals["score"],"mean_interval_score_ticks":pair(Fraction(totals["score"],n)),
                    "point_MAE_ticks_exact":pair(Fraction(totals["point_error"],n)),
                    "lower_endpoint_at_or_below_minus100pp":totals["lower_domain_or_below"],
                    "quarters_at_least5":len(support),"sparse_quarters_omitted_from_range":len(by_q)-len(support),
                    "quarter_coverage_min_max_fraction":[pair(min(support)),pair(max(support))] if support else None}
    ref=stats["zero"]["interval_score_sum_ticks"]
    for v in stats.values():
        v["score_sum_minus_zero_policy_ticks"]=v["interval_score_sum_ticks"]-ref
    return {"targets":n,"suppressed":False,"intervals":stats}


def study(rows:list[base.Row],axes:dict,prior:dict)->dict:
    if set(axes)!=set(ridge.YEARS):
        raise ValueError("unexpected report years")
    panels=defaultdict(dict)
    for r in rows:
        if r.code in ridge.CODES:
            if r.day in panels[r.code]:
                raise ValueError("duplicate contract/date")
            panels[r.code][r.day]=r
    if set(panels)!=set(ridge.CODES):
        raise ValueError("missing selected contract")
    data,models,radii,coverage,cal_summary={},{},{},{},{}
    for code in ridge.CODES:
        p=panels[code]
        identities={(r.identity,r.units) for d,r in p.items() if d.year<=2022 and not any(r.errors)}
        if len(identities)!=1:
            raise ValueError("ambiguous trained identity")
        identity=next(iter(identities))
        good={}
        coverage[code]={}
        for y in ridge.YEARS:
            counts=Counter()
            for d in axes[y]:
                row=p.get(d)
                if row is not None and (row.identity,row.units)!=identity:
                    status,e="unseen_training_identity",None
                else:
                    status,e=ridge.example(p,d)
                counts[status]+=1
                if e is not None:
                    good[d]=e
            coverage[code][str(y)]=dict(counts)
        train=[e for d,e in sorted(good.items()) if d.year<=2022]
        if len(train)!=prior["training_contracts"][code]["targets"]:
            raise ValueError("prior training count differs")
        model=ridge.fit(train)
        if model is None or not prior["training_contracts"][code]["fitted"]:
            raise ValueError("fixed original model absent")
        cal=[e for d,e in sorted(good.items()) if d.year==2023]
        if len(cal)!=prior["validation_2023_no_tuning"]["contracts"][code]["per_code"]["targets"]:
            raise ValueError("prior calibration cohort differs")
        rr=calibrate(cal,model)
        data[code],models[code],radii[code]=good,model,rr
        cal_summary[code]={"targets":len(cal),"training_targets":len(train),"radii":{}}
        for key in NAMES:
            r=rr[key]
            cal_summary[code]["radii"][key]=({"radius_ticks":r.radius,"rank_one_indexed":r.rank,
              "calibration_in_sample_covered":sum(abs(e.y-centers(e,model)[key])<=r.radius for e in cal)}
              if r else {"suppressed":True})
    output={}
    for label,years in WINDOWS:
        present={c:{d for d in data[c] if d.year in years} for c in ridge.CODES}
        common=set.intersection(*present.values())
        core=set.intersection(*(present[c] for c in history.CORE))
        prev=prior["frozen_holdout"][label]
        if len(common)!=prev["all_four_common_targets"] or len(core)!=prev["core_three_common_targets"]:
            raise ValueError("prior common cohorts differ")
        item={"all_four_common_targets":len(common),"core_three_common_targets":len(core),"contracts":{}}
        for c in ridge.CODES:
            modes={"per_code":present[c],"four_code_common":common}
            if c in history.CORE:
                modes["three_core_common"]=core
            item["contracts"][c]={k:evaluate([data[c][d] for d in sorted(v)],models[c],radii[c],prev["contracts"][c][k])
                                  for k,v in modes.items()}
        output[label]=item
    return {"coverage":coverage,"calibration_2023_only":cal_summary,"already_examined_evaluation":output}


def receipt_bytes(historical:Path,cftc:Path)->bytes:
    prior=ridge.receipt_bytes(historical,cftc)
    if hashlib.sha256(prior).hexdigest()!=BASELINE_PIN:
        raise ValueError("prior fixed original baseline changed")
    rows,axes=[],{}
    for y in ridge.YEARS:
        if y<=2024:
            s=history.spec(y)
            rows.extend(history.parse_year(base.pinned(historical/s.file,s.sha,4_000_000),y))
            axes[y]=history.axis(y)
        else:
            s=current.spec(y)
            rows.extend(current.parse_archive(base.pinned(cftc/s.file,s.sha,4_000_000),y))
            axes[y]=current.axis(y)
    result={"schema":"quantai-cftc-oi-retrospective-interval-v1",
            "classification":"actual source retrospective fixed interval comparison on already-examined data",
            "sources":{"fixed_original_OI_baseline_sha256":BASELINE_PIN,"CFTC_source_bridge_sha256":ridge.CURRENT_REFERENCE_PIN,
                       "declined_macro_extension_development_reference_sha256":MACRO_DECLINED_PIN,
                       "rights":"conditional local research only"},
            "protocol":{"fixed_centers":list(NAMES),"original_ridge_training_years":[2019,2020,2021,2022],
                        "calibration_year":2023,"recalibration":False,"evaluation_years":[2024,2025,2026],
                        "already_examined":True,"historical_preregistration":False,
                        "radius":"sorted calibration absolute residual at finite rank ceil(0.9*(n+1)); fixed per code and policy",
                        "nominal_coverage":"9/10, descriptive target not guaranteed; inclusive endpoints",
                        "interval_score":"width+20*(distance outside interval) in OI ticks",
                        "tick_scale_per_percentage_point":ridge.SCALE,"minimum_calibration_evaluation_n":ridge.MIN_EVAL,
                        "conditional_quarter_minimum":MIN_QUARTER,"same_per_code_and_common_cohort":True,
                        "no_clipping":"report lower endpoints at/below -100 OI pp, no clipping or implied domain model",
                        "fixed_identity_guard":"original posthoc revised training identity exclusion, exact lag8 and six-Tuesday chain",
                        "no_model_selection":True,"macro_reference_not_used":True},
            "results":study(rows,axes,json.loads(prior)["results"]),
            "limitations":["serial dependence and regime shifts invalidate exchangeability assumptions; no conformal coverage guarantee",
                           "all later windows were previously examined, calibration year was earlier diagnostic",
                           "score and coverage are descriptive; overlapping cohorts and no formal testing",
                           "OI percentage changes are not price returns; no financial performance or investment advice",
                           "latest captured archive; actual historical first release not verified; no raw predictions or fitted coefficients emitted"],
            "claims":{"actual_data":True,"historical_as_issued_verified":False,"pristine_holdout":False,
                      "coverage_guarantee":False,"forecast_edge_verified":False,"price_return_prediction":False,
                      "trade_signal":False,"actual_orders":False,"commercial_clearance":False,"raw_rows_exported":False}}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
