"""Deterministic hypothetical mining break-even partial identification, no market forecast."""

from __future__ import annotations

import itertools
import math
from numbers import Real

VERSION="mine-breakeven-identification-v1"
CONSTANT=86400.*1e12/(2.**32)
MARKET_LIMITS={"price":(1e-6,1e9),"difficulty":(1.,1e25),"subsidy":(0.,100.),
               "fee_share":(0.,10.),"pool_fee":(0.,1.)}
HARDWARE_LIMITS={"hashrate_ths":(.001,1e6),"efficiency_j_th":(.001,1e4),"uptime":(0.,1.),
                 "auxiliary_active_fraction":(0.,4.),"standby_fraction":(0.,1.),"fixed_cost_usd_day":(0.,1e9)}
RIG_LIMITS={k:HARDWARE_LIMITS[k] for k in ("hashrate_ths","efficiency_j_th","fixed_cost_usd_day")}
COMMON_LIMITS={k:HARDWARE_LIMITS[k] for k in ("uptime","auxiliary_active_fraction","standby_fraction")}|{"tariff":(0.,10.)}


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _number(v,limits,name):
    _require(isinstance(v,Real) and not isinstance(v,bool),f"{name} must be a real number")
    try:
        z=float(v)
    except OverflowError as exc:
        raise ValueError(f"{name} outside bounded physical domain") from exc
    _require(math.isfinite(z) and limits[0]<=z<=limits[1],f"{name} outside bounded physical domain")
    return z


def _box(obj,limits):
    _require(isinstance(obj,dict) and set(obj)==set(limits),"parameter box keys mismatch")
    result={}
    for name,domain in limits.items():
        bounds=obj[name]
        _require(isinstance(bounds,(tuple,list)) and len(bounds)==2,f"{name} requires two endpoints")
        lo,hi=(_number(v,domain,name) for v in bounds)
        _require(lo<=hi,f"{name} reversed bounds")
        result[name]=(lo,hi)
    return result


def _point(obj,limits):
    _require(isinstance(obj,dict) and set(obj)==set(limits),"parameter point keys mismatch")
    return {name:_number(obj[name],domain,name) for name,domain in limits.items()}


def _vertices(box):
    keys=list(box)
    for point in itertools.product(*(tuple(dict.fromkeys(box[k])) for k in keys)):
        yield dict(zip(keys,point))


def _reward(market):
    return CONSTANT*market["price"]*market["subsidy"]*(1+market["fee_share"])*(1-market["pool_fee"])/market["difficulty"]


def market_reward_bounds(market_box):
    """Monotone market endpoints, USD per TH/s per day; independent rectangular scenario."""
    box=_box(market_box,MARKET_LIMITS)
    low={k:box[k][1 if k in ("difficulty","pool_fee") else 0] for k in box}
    high={k:box[k][0 if k in ("difficulty","pool_fee") else 1] for k in box}
    return [_reward(low),_reward(high)]


def _daily(reward,h,tariff):
    active=h["uptime"]
    energy=h["hashrate_ths"]*h["efficiency_j_th"]*.024*(
        active*(1+h["auxiliary_active_fraction"])+(1-active)*h["standby_fraction"])
    revenue=h["hashrate_ths"]*active*reward
    pre_electric=revenue-h["fixed_cost_usd_day"]
    margin=pre_electric-tariff*energy
    return {"revenue_usd_day":revenue,"energy_kwh_day":energy,"pre_electric_margin_usd_day":pre_electric,
            "electricity_cost_usd_day":tariff*energy,"margin_usd_day":margin}


def _interval(values):
    v=list(values)
    _require(bool(v) and all(math.isfinite(x) for x in v),"non-finite or empty scenario results")
    return [min(v),max(v)]


def _sign(bounds):
    lo,hi=bounds
    if lo>0:
        return "all_strictly_positive"
    if hi<0:
        return "all_strictly_negative"
    if lo==hi==0:
        return "all_zero"
    if lo==0:
        return "all_nonnegative_including_zero"
    if hi==0:
        return "all_nonpositive_including_zero"
    return "mixed_sign"


def daily_point(market,hardware,*,tariff):
    m=_point(market,MARKET_LIMITS)
    h=_point(hardware,HARDWARE_LIMITS)
    t=_number(tariff,(0.,10.),"tariff")
    row=_daily(_reward(m),h,t)
    e,net=row["energy_kwh_day"],row["pre_electric_margin_usd_day"]
    if e==0:
        status="tariff_independent_"+("positive" if net>0 else "negative" if net<0 else "zero")
        threshold=None
    else:
        threshold=net/e
        status="negative_signed_threshold_no_nonnegative_break_even" if threshold<0 else "nonnegative_signed_threshold"
    return row|{"reward_usd_ths_day":_reward(m),"signed_break_even_tariff_usd_kwh":threshold,
                "break_even_status":status,"note":"Hypothetical point only, no recommendation."}


def daily_box(market_box,hardware_box,*,tariff):
    """Exact extrema for separately affine daily quantities on a rectangular box."""
    r=market_reward_bounds(market_box)
    h=_box(hardware_box,HARDWARE_LIMITS)
    t=_number(tariff,(0.,10.),"tariff")
    rows=[_daily(reward,point,t) for reward in dict.fromkeys(r) for point in _vertices(h)]
    bounds={k:_interval(row[k] for row in rows) for k in rows[0]}
    return {"version":VERSION,"reward_usd_ths_day_bounds":r,"tariff_usd_kwh":t,
            "evaluated_vertices":len(rows),"daily_bounds":bounds,
            "margin_sign_status":_sign(bounds["margin_usd_day"]),
            "decision_valid":False,
            "note":"Exact rectangular scenario extrema after monotone market reward reduction; no probability, forecasting or operating recommendation."}


def break_even_box(market_box,hardware_box):
    """Exact signed tariff extrema when energy is strictly positive everywhere.

    The numerator and denominator are separately affine in every independent
    coordinate; fixing all other coordinates makes their ratio linear-
    fractional with positive denominator, hence extrema occur at vertices.
    """
    r=market_reward_bounds(market_box)
    h=_box(hardware_box,HARDWARE_LIMITS)
    rows=[_daily(reward,point,0.) for reward in dict.fromkeys(r) for point in _vertices(h)]
    e=_interval(row["energy_kwh_day"] for row in rows)
    _require(e[0]>0,"signed tariff box requires strictly positive energy at every vertex; zero/mixed-zero energy undefined")
    signed=_interval(row["pre_electric_margin_usd_day"]/row["energy_kwh_day"] for row in rows)
    nonnegative="none" if signed[1]<0 else "all" if signed[0]>=0 else "some"
    return {"version":"signed-break-even-box-v1","signed_break_even_tariff_usd_kwh_bounds":signed,
            "energy_kwh_day_bounds":e,"evaluated_vertices":len(rows),
            "nonnegative_break_even_status":nonnegative,
            "note":"Signed threshold may be negative; positive denominator required. Exact rectangular partial identification, not a payable tariff forecast."}


def compare_correlated_scenarios(scenarios,*,tariff):
    """Finite joint scenario set versus enclosing Cartesian box; no scenario probabilities."""
    _require(isinstance(scenarios,list) and 1<=len(scenarios)<=32,"provide 1–32 joint scenarios")
    t=_number(tariff,(0.,10.),"tariff")
    ms=[]
    hs=[]
    rows=[]
    for item in scenarios:
        _require(isinstance(item,dict) and set(item)=={"market","hardware"},"joint scenario schema mismatch")
        m=_point(item["market"],MARKET_LIMITS)
        h=_point(item["hardware"],HARDWARE_LIMITS)
        ms.append(m)
        hs.append(h)
        rows.append(daily_point(m,h,tariff=t))
    def hull(points):
        return {k:_interval(p[k] for p in points) for k in points[0]}
    mb,hb=hull(ms),hull(hs)
    box=daily_box(mb,hb,tariff=t)
    finite_margin=_interval(r["margin_usd_day"] for r in rows)
    bm=box["daily_bounds"]["margin_usd_day"]
    exact=[r["signed_break_even_tariff_usd_kwh"] for r in rows]
    threshold_hull=None
    if all(v is not None for v in exact) and box["daily_bounds"]["energy_kwh_day"][0]>0:
        threshold_hull=break_even_box(mb,hb)["signed_break_even_tariff_usd_kwh_bounds"]
    return {"version":"joint-scenario-box-comparison-v1","joint_scenario_count":len(rows),
            "finite_margin_bounds":finite_margin,"box_margin_bounds":bm,
            "additional_cartesian_margin_width":(bm[1]-bm[0])-(finite_margin[1]-finite_margin[0]),
            "finite_margin_sign":_sign(finite_margin),"box_margin_sign":_sign(bm),
            "finite_signed_threshold_bounds":_interval(exact) if all(v is not None for v in exact) else None,
            "box_signed_threshold_bounds":threshold_hull,
            "note":"Joint scenarios are a declared finite set, not samples from market distribution. Box may include impossible combinations within those declarations."}


def paired_rig_box(market_box,common_box,rig_a,rig_b):
    """B−A contrast under identical hypothetical market/operating/tariff coordinates."""
    r=market_reward_bounds(market_box)
    common=_box(common_box,COMMON_LIMITS)
    a=_point(rig_a,RIG_LIMITS)
    b=_point(rig_b,RIG_LIMITS)
    paired=[]
    margins_a=[]
    margins_b=[]
    net_diff=[]
    energy_diff=[]
    crossover=[]
    for reward in dict.fromkeys(r):
        for point in _vertices(common):
            tariff=point["tariff"]
            shared={k:point[k] for k in common if k!="tariff"}
            aa=_daily(reward,a|shared,tariff)
            bb=_daily(reward,b|shared,tariff)
            ma,mb=aa["margin_usd_day"],bb["margin_usd_day"]
            # Direct paired affine formula removes avoidable cancellation:
            # ΔE depends only on difference in rated power, shared activity factor.
            active=shared["uptime"]
            factor=active*(1+shared["auxiliary_active_fraction"])+(1-active)*shared["standby_fraction"]
            de=(b["hashrate_ths"]*b["efficiency_j_th"]-a["hashrate_ths"]*a["efficiency_j_th"])*.024*factor
            dn=(b["hashrate_ths"]-a["hashrate_ths"])*active*reward-(b["fixed_cost_usd_day"]-a["fixed_cost_usd_day"])
            margins_a.append(ma)
            margins_b.append(mb)
            energy_diff.append(de)
            net_diff.append(dn)
            paired.append(dn-tariff*de)
            if de:
                crossover.append(dn/de)
    d=_interval(paired)
    aa,bb=_interval(margins_a),_interval(margins_b)
    de=_interval(energy_diff)
    if de==[0.,0.]:
        status="equal_energy_tariff_independent"
        crossing=None
    elif de[0]>0 or de[1]<0:
        status="signed_crossover_identified_with_nonzero_energy_difference"
        crossing=_interval(crossover)
    else:
        status="mixed_zero_energy_difference_crossover_not_bounded"
        crossing=None
    return {"version":"shared-rig-contrast-v1","evaluated_vertices":len(paired),
            "rig_a_margin_bounds":aa,"rig_b_margin_bounds":bb,"paired_b_minus_a_margin_bounds":d,
            "naive_independent_margin_difference_interval":[bb[0]-aa[1],bb[1]-aa[0]],
            "paired_margin_sign":_sign(d),"energy_difference_b_minus_a_bounds":de,
            "pre_electric_difference_b_minus_a_bounds":_interval(net_diff),
            "signed_crossover_tariff_bounds":crossing,"crossover_status":status,
            "decision_valid":False,"note":"Shared hypothetical coordinate comparison; no equipment, electricity or investment recommendation."}


def synthetic_inputs():
    market={"price":[.1,.2],"difficulty":[CONSTANT,CONSTANT],"subsidy":[1.,1.],
            "fee_share":[0.,0.],"pool_fee":[0.,0.]}
    hardware={"hashrate_ths":[100.,120.],"efficiency_j_th":[15.,20.],"uptime":[.75,1.],
              "auxiliary_active_fraction":[0.,.1],"standby_fraction":[.2,.4],"fixed_cost_usd_day":[1.,3.]}
    return market,hardware


def synthetic_witness():
    """Fixed synthetic market/hardware box, exhaustive 3-point interior grid."""
    market,hardware=synthetic_inputs()
    tariff=.2
    daily=daily_box(market,hardware,tariff=tariff)
    be=break_even_box(market,hardware)
    r=daily["reward_usd_ths_day_bounds"]
    box={"reward":r}|hardware
    keys=list(box)
    checks=0
    for vals in itertools.product(*(tuple(dict.fromkeys([box[k][0],sum(box[k])/2,box[k][1]])) for k in keys)):
        point=dict(zip(keys,vals))
        reward=point.pop("reward")
        row=_daily(reward,point,tariff)
        for name,value in row.items():
            lo,hi=daily["daily_bounds"][name]
            _require(lo-1e-10<=value<=hi+1e-10,"synthetic daily quantity envelope violation")
            checks+=1
        signed=row["pre_electric_margin_usd_day"]/row["energy_kwh_day"]
        lo,hi=be["signed_break_even_tariff_usd_kwh_bounds"]
        _require(lo-1e-10<=signed<=hi+1e-10,"synthetic signed tariff envelope violation")
        checks+=1
    p0={k:v[0] for k,v in market.items()}
    p1=p0|{"price":.2}
    h0={k:v[0] for k,v in hardware.items()}|{"uptime":1.,"fixed_cost_usd_day":2.}
    h1=h0|{"efficiency_j_th":20.}
    correlated=compare_correlated_scenarios([{"market":p0,"hardware":h0},{"market":p1,"hardware":h1}],tariff=tariff)
    common={k:hardware[k] for k in ("uptime","auxiliary_active_fraction","standby_fraction")}|{"tariff":[.1,.3]}
    contrast=paired_rig_box(market,common,{"hashrate_ths":100.,"efficiency_j_th":20.,"fixed_cost_usd_day":2.},
                            {"hashrate_ths":120.,"efficiency_j_th":15.,"fixed_cost_usd_day":3.})
    return {"version":"generated-mine-breakeven-witness-v1","daily":daily,"break_even":be,
            "interior_grid_quantity_checks":checks,"violations":0,"correlated":correlated,
            "paired_rig":contrast,"decision_valid":False}
