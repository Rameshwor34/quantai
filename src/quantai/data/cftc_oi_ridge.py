"""Fixed chronological offline ridge benchmark for CFTC OI change, not returns."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_current_bridge as current
from quantai.data import cftc_position_panel as history
from quantai.data import cftc_position_source as base

CURRENT_REFERENCE_PIN="6d26279ad7e2857cc6f0fd1461423800294b8077d452c32669d8a26ae60bf81d"
CODES=history.SELECTED
YEARS=tuple(range(2019,2027))
LAST_WEEKLY=date(2026,12,8)
LAG_DAYS=8
SCALE=10_000  # ticks per percentage point for target/naive baselines
X_SCALE=10_000  # exact pre-fit feature quantization (dimensionless units)
LAMBDA=Fraction(1,1)  # fixed, no tuning, penalizes scaled coefficients not intercept
MIN_TRAIN=40
MIN_EVAL=20
FEATURES=("lag1_oi_change_div10","lag2_oi_change_div10","lag3_oi_change_div10",
          "leveraged_net_share","asset_manager_net_share")


@dataclass(frozen=True)
class Example:
    day:date
    code:str
    y:int
    x:tuple[int,...]
    persistence:int
    rolling:int


def ratio_ticks(a:int,b:int)->int:
    if type(a) is not int or type(b) is not int or a<=0 or b<=0:
        raise ValueError("nonpositive open interest")
    return round(Fraction((b-a)*100*SCALE,a))


def example(panel:dict[date,base.Row],day:date)->tuple[str,Example|None]:
    if day.weekday()!=1 or day>LAST_WEEKLY:
        return "not_registered_weekly_label",None
    # Target d-d7; latest permissible predictor row d14 (strict d-14+8 < d).
    # Require exact complete comparable d,d-7,...,d-35.
    labels=[day-timedelta(days=7*i) for i in range(6)]
    if any(d not in panel for d in labels):
        return "missing_exact_week_chain",None
    rows=[panel[d] for d in labels]
    if any(r.day!=d for r,d in zip(rows,labels,strict=True)):
        raise ValueError("panel key/report label mismatch")
    if not all(historical_same(a,b) for a,b in zip(rows[1:],rows[:-1],strict=True)):
        return "noncomparable_or_unreconciled_chain",None
    latest=labels[2]
    if not latest+timedelta(days=LAG_DAYS)<day or labels[1]+timedelta(days=LAG_DAYS)<day:
        raise ValueError("lag lookahead or stale predictor")
    prior=[ratio_ticks(rows[i+1].oi,rows[i].oi) for i in (2,3,4)]
    # OI changes expressed in units of ten percentage points. Category net
    # shares dimensionless. Both quantized once before exact regression.
    x=[round(Fraction(v*X_SCALE,10*SCALE)) for v in prior]
    p=rows[2]
    for c in ("leveraged_money","asset_manager"):
        if c not in p.parts:
            raise ValueError("missing TFF category")
        a,b,_=p.parts[c]
        x.append(round(Fraction((a-b)*X_SCALE,p.oi)))
    return "supported",Example(day,rows[0].code,ratio_ticks(rows[1].oi,rows[0].oi),
                               tuple(x),prior[0],round(Fraction(sum(prior),len(prior))))


def historical_same(a:base.Row,b:base.Row)->bool:
    return history.same(a,b)


def fit(examples:list[Example])->tuple[Fraction,...]|None:
    if len(examples)<MIN_TRAIN:
        return None
    if len({e.day for e in examples})!=len(examples) or len({e.code for e in examples})!=1:
        raise ValueError("repeated training day or mixed contract")
    if any(e.day.year>2022 or e.day.year<2019 for e in examples):
        raise ValueError("nontraining date in fit")
    n=len(examples)
    width=len(FEATURES)+1
    # integer feature scaling, intercept X_SCALE. Minimize mean squared
    # error in target ticks/10%-units + fixed ridge coefficient penalty.
    xs=[(X_SCALE,*e.x) for e in examples]
    if any(len(x)!=width for x in xs):
        raise ValueError("feature arity")
    ys=[Fraction(e.y*X_SCALE,10*SCALE) for e in examples]
    gram=[]
    for i in range(width):
        row=[Fraction(sum(x[i]*x[j] for x in xs))+
             (LAMBDA*n*X_SCALE**2 if i==j and i>0 else 0) for j in range(width)]
        row.append(sum((x[i]*y for x,y in zip(xs,ys,strict=True)),Fraction()))
        gram.append(row)
    # Exact Gaussian elimination, no platform dependent linear algebra.
    for i in range(width):
        pivot=next((j for j in range(i,width) if gram[j][i]!=0),None)
        if pivot is None:
            raise ValueError("singular ridge normal equation")
        gram[i],gram[pivot]=gram[pivot],gram[i]
        p=gram[i][i]
        gram[i]=[v/p for v in gram[i]]
        for j in range(width):
            if j!=i:
                scalar=gram[j][i]
                gram[j]=[a-scalar*b for a,b in zip(gram[j],gram[i],strict=True)]
    return tuple(g[-1] for g in gram)


def predict(e:Example,beta:tuple[Fraction,...])->int:
    if len(beta)!=len(FEATURES)+1 or len(e.x)!=len(FEATURES):
        raise ValueError("model/feature arity")
    pred=sum((b*x for b,x in zip(beta,(X_SCALE,*e.x),strict=True)),Fraction())
    return round(pred*10*SCALE/X_SCALE)


def evaluate(examples:list[Example],beta:tuple[Fraction,...]|None)->dict:
    if len(examples)<MIN_EVAL or beta is None:
        return {"targets":len(examples),"suppressed":True}
    if len({e.code for e in examples})!=1 or len({e.day for e in examples})!=len(examples):
        raise ValueError("nonpaired evaluation")
    records=[]
    for e in examples:
        p=predict(e,beta)
        records.append((e.day,{"zero":abs(e.y),"persistence":abs(e.y-e.persistence),
                               "rolling_mean":abs(e.y-e.rolling),"ridge":abs(e.y-p)}))
    names=("zero","persistence","rolling_mean","ridge")
    n=len(records)
    sums={k:sum(v[k] for _,v in records) for k in names}
    paired={k:sums["ridge"]-sums[k] for k in names[:-1]}
    # Leave-one-calendar-quarter-out paired MAE difference ranges (not CI).
    quarters=sorted({(d.year,(d.month-1)//3+1) for d,_ in records})
    ranges={}
    for k in names[:-1]:
        deltas=[]
        for q in quarters:
            part=[v["ridge"]-v[k] for d,v in records if (d.year,(d.month-1)//3+1)!=q]
            if len(part)>=MIN_EVAL:
                deltas.append(round(Fraction(sum(part),len(part))))
        ranges[k]=[min(deltas),max(deltas)] if len(deltas)==len(quarters) and len(quarters)>=2 else None
    return {"targets":n,"suppressed":False,"mae_ticks":{k:round(Fraction(v,n)) for k,v in sums.items()},
            "ridge_minus_baseline_absolute_error_total_ticks":paired,
            "leave_one_calendar_quarter_out_paired_mae_delta_ticks_range":ranges,
            "calendar_quarters":len(quarters)}


def study(rows:list[base.Row],axes:dict[int,tuple[date,...]])->dict:
    if set(axes)!=set(YEARS):
        raise ValueError("unregistered years")
    panels=defaultdict(dict)
    for r in rows:
        if r.code in CODES:
            if r.day in panels[r.code]:
                raise ValueError("duplicate report date")
            panels[r.code][r.day]=r
    if set(panels)!=set(CODES):
        raise ValueError("required contracts absent")
    features={}
    coverage={}
    models={}
    for code in CODES:
        # Freeze the metadata identity from training only. A later stable
        # segment with an unseen identity is not eligible for this fitted model.
        training_identities={(r.identity,r.units) for d,r in panels[code].items() if d.year<=2022 and not any(r.errors)}
        if len(training_identities)!=1:
            raise ValueError("ambiguous training contract identity")
        trained_identity=next(iter(training_identities))
        good={}
        coverage[code]={}
        for y in YEARS:
            reason=Counter()
            for d in axes[y]:
                item=panels[code].get(d)
                if item is not None and (item.identity,item.units)!=trained_identity:
                    status,e="unseen_training_identity",None
                else:
                    status,e=example(panels[code],d)
                reason[status]+=1
                if e is not None:
                    good[d]=e
            coverage[code][str(y)]=dict(reason)
        features[code]=good
        training=[e for d,e in sorted(good.items()) if d.year<=2022]
        models[code]=fit(training)
    # No coefficient, scaler, model file or per-target prediction exported.
    validation={}
    holdout={}
    years={"2023":(2023,),"2024":(2024,),"2025":(2025,),"2026_partial":(2026,),
           "2024-2026_holdout":(2024,2025,2026)}
    for key,ys in years.items():
        available={c:{d for d in features[c] if d.year in ys} for c in CODES}
        common=set.intersection(*available.values())
        core=set.intersection(*(available[c] for c in history.CORE))
        item={"all_four_common_targets":len(common),"core_three_common_targets":len(core),"contracts":{}}
        for c in CODES:
            beta=models[c]
            v=features[c]
            item["contracts"][c]={
                "per_code":evaluate([v[d] for d in sorted(available[c])],beta),
                "four_code_common":evaluate([v[d] for d in sorted(common)],beta)}
            if c in history.CORE:
                item["contracts"][c]["three_core_common"]=evaluate([v[d] for d in sorted(core)],beta)
        if key=="2023":
            validation=item
        else:
            holdout[key]=item
    return {"coverage":coverage,"training_contracts":{c:{
                "targets":sum(d.year<=2022 for d in features[c]),"fitted":models[c] is not None} for c in CODES},
            "validation_2023_no_tuning":validation,"frozen_holdout":holdout}


def receipt_bytes(historical_root:Path,current_root:Path)->bytes:
    historical_root=Path(historical_root)
    current_root=Path(current_root)
    actual=hashlib.sha256(current.receipt_bytes(current_root,historical_root)).hexdigest()
    if actual!=CURRENT_REFERENCE_PIN:
        raise ValueError("pinned underlying capture bridge changed")
    rows=[]
    axes={}
    for y in YEARS:
        if y<=2024:
            s=history.spec(y)
            rows.extend(history.parse_year(base.pinned(historical_root/s.file,s.sha,4_000_000),y))
            axes[y]=history.axis(y)
        else:
            s=current.spec(y)
            rows.extend(current.parse_archive(base.pinned(current_root/s.file,s.sha,4_000_000),y))
            axes[y]=current.axis(y)
    result={"schema":"quantai-cftc-oi-ridge-fixed-research-v1",
        "status":"latest-capture retrospective predictive baseline, not price returns",
        "sources":{"current_capture_bridge_sha256":actual,"historical_panel_sha256":current.HISTORICAL_AGGREGATE_SHA,
                   "official_index":base.INDEX,"rights":"conditional-review local research only"},
        "protocol":{"fixed_model_and_lag_before_initial_execution":True,"identity_guard_revision":"strengthened after initial diagnostic to exclude unseen training identity; no change to model, parameters or lag","historical_preregistration_claim":False,
            "train_years":[2019,2020,2021,2022],"validation_year":2023,"no_validation_tuning":True,
            "test_years":[2024,2025,2026],"last_weekly_label":LAST_WEEKLY.isoformat(),
            "fixed_contract_codes":list(CODES),"target":"exact consecutive weekly OI percent change, not price/return",
            "target_issue_proxy":"d 00:00 UTC; fixed lag 8 calendar days strict-before issue, latest d-14; no actual historical release proof",
            "chain":"exact Tuesday d,d-7,d-14,d-21,d-28,d-35 rows, same identity/unit and reconciled, no fill; unseen training identity excluded",
            "feature_names":list(FEATURES),"feature_quantization_dimensionless_ticks":X_SCALE,
            "target_ticks_per_percent":SCALE,"ridge_lambda":"1","intercept_penalized":False,
            "ridge_objective":"mean squared error of y in units of 10 percentage points + lambda*sum(nonintercept coeff squared)",
            "naive_baselines":"zero change, latest available completed week change, arithmetic mean of three latest available completed week changes",
            "minimum_train":MIN_TRAIN,"minimum_eval":MIN_EVAL,"exact_rational_fit":True,
            "uncertainty":"paired leave-one-calendar-quarter-out MAE difference range not confidence interval",
            "all_models_frozen_before_validation_or_test":True,"model_or_prediction_exported":False,
            "identical_per_code_and_common_cohort_comparison":True},
        "results":study(rows,axes),
        "claims":{"trade_or_signal":False,"return_or_price_prediction":False,"live_model":False,
                  "as_issued_verified":False,"forecast_edge_verified":False,"commercial_clearance":False,
                  "actual_orders":False,"raw_rows_exported":False},
        "limitations":["latest-capture revised historical snapshots, no true issue-time vintage",
                        "holdout chronology only, no independently preregistered prospective study",
                        "selected contracts have different contract units and OI magnitudes; no cross-code pooled loss",
                        "differences are descriptive paired errors with serial dependence; no statistical significance claim",
                        "December 2026 semiweekly regime excluded; current report source not a real-time feed"]}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
