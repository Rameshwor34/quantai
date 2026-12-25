"""Hypothetical interval-availability alignment, exact partial identification not scheduling."""

from __future__ import annotations

import itertools
import math
from numbers import Real

import numpy as np
from scipy.optimize import linprog

VERSION="mine-availability-alignment-v1"
MAX_INTERVALS=96
MAX_GROUPS=12
TOL=1e-9
KEYS={"name","group","duration_hours","hashrate_ths","efficiency_j_th","reward_usd_ths_day",
      "tariff_usd_kwh","auxiliary_active_fraction","standby_fraction","fixed_cost_usd","active_hours_range"}
QUANTITIES=("revenue_usd","energy_kwh","electricity_cost_usd","margin_usd")


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _number(v,lo,hi,name):
    _require(isinstance(v,Real) and not isinstance(v,(bool,np.bool_)),f"{name} must be real")
    try:
        x=float(v)
    except OverflowError as exc:
        raise ValueError(f"{name} outside bounded domain") from exc
    _require(math.isfinite(x) and lo<=x<=hi,f"{name} outside bounded domain")
    return x


def _range(v,max_value,name):
    _require(isinstance(v,(tuple,list)) and len(v)==2,f"{name} needs two endpoints")
    lo,hi=(_number(x,0,max_value,name) for x in v)
    _require(lo<=hi,f"{name} reversed endpoints")
    return lo,hi


def validate_scenario(intervals,group_bounds,total_active_hours):
    """Disjoint quota groups; intersect individual hours with declared group quotas."""
    _require(isinstance(intervals,list) and 1<=len(intervals)<=MAX_INTERVALS,"interval count outside bounds")
    names=set()
    normalized=[]
    grouped={}
    for row in intervals:
        _require(isinstance(row,dict) and set(row)==KEYS,"interval schema mismatch")
        name,group=row["name"],row["group"]
        _require(isinstance(name,str) and 0<len(name)<=80 and name.strip()==name and name not in names,"invalid/duplicate interval name")
        _require(isinstance(group,str) and 0<len(group)<=80 and group.strip()==group,"invalid group name")
        names.add(name)
        duration=_number(row["duration_hours"],1e-3,168.,"duration hours")
        scale={"hashrate_ths":(.001,1e6),"efficiency_j_th":(.001,1e4),
               "reward_usd_ths_day":(0.,1e6),"tariff_usd_kwh":(0.,10.),
               "auxiliary_active_fraction":(0.,4.),"standby_fraction":(0.,1.),"fixed_cost_usd":(0.,1e9)}
        data={k:_number(row[k],*bounds,k) for k,bounds in scale.items()}
        active=_range(row["active_hours_range"],duration,"active hours")
        data.update(name=name,group=group,duration_hours=duration,active_hours_range=active)
        grouped.setdefault(group,[]).append(len(normalized))
        normalized.append(data)
    _require(len(grouped)<=MAX_GROUPS and isinstance(group_bounds,dict) and set(group_bounds)==set(grouped),
             "group quota keys mismatch or exceed bound")
    total_duration=sum(r["duration_hours"] for r in normalized)
    _require(total_duration<=24*366,"total duration exceeds bounded hypothetical horizon")
    total=_number(total_active_hours,0,total_duration,"total active hours")
    lo=np.array([r["active_hours_range"][0] for r in normalized])
    hi=np.array([r["active_hours_range"][1] for r in normalized])
    effective={}
    for group,idx in grouped.items():
        cap=sum(normalized[i]["duration_hours"] for i in idx)
        a,b=_range(group_bounds[group],cap,"group quota")
        lower=max(a,float(lo[idx].sum()))
        upper=min(b,float(hi[idx].sum()))
        _require(lower<=upper+TOL,"group quota incompatible with individual hours")
        effective[group]=(min(lower,upper),upper)
    _require(sum(x[0] for x in effective.values())-TOL<=total<=sum(x[1] for x in effective.values())+TOL,
             "total active hours incompatible with group quotas")
    return {"intervals":normalized,"groups":grouped,"group_quotas":effective,
            "individual_lower":lo,"individual_upper":hi,"total_active_hours":total,"total_duration_hours":total_duration}


def affine_accounting(rows,*,tariffs=None):
    """Each quantity = baseline + coefficient × hours active in that interval.

    Full power kW=TH/s*J/TH/1000. Stipulated full-active reward is USD/TH/s/day,
    so each active hour earns 1/24 of that daily rate, times TH/s.
    """
    if tariffs is not None:
        _require(isinstance(tariffs,(list,tuple)) and len(tariffs)==len(rows),"candidate tariffs must align")
        tariffs=[_number(x,0.,10.,"candidate tariff") for x in tariffs]
    base={k:[] for k in QUANTITIES}
    coef={k:[] for k in QUANTITIES}
    for i,row in enumerate(rows):
        power=row["hashrate_ths"]*row["efficiency_j_th"]/1000
        active=power*(1+row["auxiliary_active_fraction"])
        standby=power*row["standby_fraction"]
        duration=row["duration_hours"]
        tariff=row["tariff_usd_kwh"] if tariffs is None else tariffs[i]
        marginal_energy=active-standby
        baseline_energy=standby*duration
        marginal_revenue=row["hashrate_ths"]*row["reward_usd_ths_day"]/24
        baseline_cost=baseline_energy*tariff
        marginal_cost=marginal_energy*tariff
        for k,b,c in (("revenue_usd",0.,marginal_revenue),("energy_kwh",baseline_energy,marginal_energy),
                      ("electricity_cost_usd",baseline_cost,marginal_cost),
                      ("margin_usd",-baseline_cost-row["fixed_cost_usd"],marginal_revenue-marginal_cost)):
            base[k].append(b)
            coef[k].append(c)
    return {k:(float(sum(base[k])),np.array(coef[k],dtype=float)) for k in QUANTITIES}


def _extreme(coef,meta,*,maximize):
    """Continuous extrema for box + disjoint group quotas + total equality.

    Begin at all individual lower bounds. Fill each mandatory group minimum
    in optimal marginal order. Then merge remaining group segments globally,
    respecting group upper quotas. Exchange argument: each filled segment is
    the best available marginal after the compulsory per-group prefix, hence
    exact for this partition constraint. Internal allocations are never emitted.
    """
    c=np.asarray(coef,dtype=float)
    x=meta["individual_lower"].copy()
    hi=meta["individual_upper"]
    groups=meta["groups"]
    quotas=meta["group_quotas"]
    _require(c.shape==x.shape and np.isfinite(c).all(),"coefficient shape/finite mismatch")
    def order(idx):
        return sorted(idx,key=lambda i:((-c[i] if maximize else c[i]),i))
    by_index={i:g for g,idx in groups.items() for i in idx}
    used={}
    for g,idx in groups.items():
        left=max(0.,quotas[g][0]-float(x[idx].sum()))
        for i in order(idx):
            add=min(left,max(0.,hi[i]-x[i]))
            x[i]+=add
            left-=add
        _require(left<=TOL,"mandatory quota allocation infeasible")
        used[g]=float(x[idx].sum())
    left=max(0.,meta["total_active_hours"]-float(x.sum()))
    for i in order(range(len(x))):
        g=by_index[i]
        add=min(left,max(0.,hi[i]-x[i]),max(0.,quotas[g][1]-used[g]))
        x[i]+=add
        used[g]+=add
        left-=add
    _require(left<=TOL and abs(float(x.sum())-meta["total_active_hours"])<=TOL,"total allocation infeasible")
    return float(np.dot(c,x))


def _bounds(base,coef,meta):
    return [base+_extreme(coef,meta,maximize=False),base+_extreme(coef,meta,maximize=True)]


def availability_bounds(intervals,group_bounds,total_active_hours):
    """Exact marginal total bounds under uncertain activity alignment."""
    meta=validate_scenario(intervals,group_bounds,total_active_hours)
    affine=affine_accounting(meta["intervals"])
    result={k:_bounds(base,c,meta) for k,(base,c) in affine.items()}
    return {"version":VERSION,"interval_count":len(intervals),"total_active_hours":meta["total_active_hours"],
            "total_duration_hours":meta["total_duration_hours"],"effective_group_hour_quotas":meta["group_quotas"],
            "quantity_bounds":result,"decision_valid":False,
            "note":"Exact bounds on stipulated aggregate availability, not a recommended activity schedule. Each quantity may attain its extrema at different feasible alignments."}


def shared_tariff_contrast(intervals,group_bounds,total_active_hours,candidate_tariffs):
    """Same activity alignment in both hypothetical tariff schedules; candidate minus reference."""
    meta=validate_scenario(intervals,group_bounds,total_active_hours)
    rows=meta["intervals"]
    a=affine_accounting(rows)
    b=affine_accounting(rows,tariffs=candidate_tariffs)
    base_a,coef_a=a["margin_usd"]
    base_b,coef_b=b["margin_usd"]
    aa=_bounds(base_a,coef_a,meta)
    bb=_bounds(base_b,coef_b,meta)
    delta=_bounds(base_b-base_a,coef_b-coef_a,meta)
    duration=np.array([r["duration_hours"] for r in rows])
    ref=np.array([r["tariff_usd_kwh"] for r in rows])
    cand=np.asarray(candidate_tariffs,dtype=float)
    mean_a=float(np.dot(duration,ref)/duration.sum())
    mean_b=float(np.dot(duration,cand)/duration.sum())
    return {"version":"shared-tariff-alignment-v1","reference_margin_bounds":aa,"candidate_margin_bounds":bb,
            "shared_candidate_minus_reference_margin_bounds":delta,
            "naive_independent_margin_difference_interval":[bb[0]-aa[1],bb[1]-aa[0]],
            "reference_duration_weighted_mean_tariff":mean_a,"candidate_duration_weighted_mean_tariff":mean_b,
            "both_delta_signs_possible":bool(delta[0]<0<delta[1]),"decision_valid":False,
            "note":"Same unknown activity timing in both hypothetical paths. Equal mean tariff need not imply equal cash margin; no operational recommendation."}


def _lp_extreme(coef,meta,*,maximize):
    """Independent scipy linear program for generated validation only."""
    n=len(coef)
    ub=[]
    rhs=[]
    for group,idx in meta["groups"].items():
        row=np.zeros(n)
        row[idx]=1
        lower,upper=meta["group_quotas"][group]
        ub.extend([row,-row])
        rhs.extend([upper,-lower])
    result=linprog(-coef if maximize else coef,A_ub=np.asarray(ub),b_ub=np.asarray(rhs),
                   A_eq=np.ones((1,n)),b_eq=[meta["total_active_hours"]],
                   bounds=list(zip(meta["individual_lower"],meta["individual_upper"])),method="highs")
    _require(result.success,"independent LP failed")
    return float(-result.fun if maximize else result.fun)


def synthetic_scenario():
    rewards=[.24,.12,.36,.24,.18,.3]
    tariffs=[.1,.3,.2,.4,.15,.25]
    rows=[]
    for i,(reward,tariff) in enumerate(zip(rewards,tariffs)):
        rows.append({"name":f"interval{i+1}","group":"early" if i<3 else "late","duration_hours":1.,
                     "hashrate_ths":100.,"efficiency_j_th":20.,"reward_usd_ths_day":reward,
                     "tariff_usd_kwh":tariff,"auxiliary_active_fraction":.1,"standby_fraction":.25,
                     "fixed_cost_usd":.1,"active_hours_range":[0.,1.]})
    return rows,{"early":[1.,2.],"late":[1.,2.]},3.,list(reversed(tariffs))


def exhaustive_synthetic_witness():
    rows,groups,total,candidate=synthetic_scenario()
    meta=validate_scenario(rows,groups,total)
    a=affine_accounting(meta["intervals"])
    b=affine_accounting(meta["intervals"],tariffs=candidate)
    objectives=a|{"shared_tariff_margin_delta":(b["margin_usd"][0]-a["margin_usd"][0],
                                                b["margin_usd"][1]-a["margin_usd"][1])}
    feasible=[]
    for bits in itertools.product((0,1),repeat=6):
        if sum(bits)==3 and 1<=sum(bits[:3])<=2 and 1<=sum(bits[3:])<=2:
            feasible.append(np.array(bits))
    checks=0
    for base,coef in objectives.values():
        analytic=_bounds(base,coef,meta)
        lp=[base+_lp_extreme(coef,meta,maximize=False),base+_lp_extreme(coef,meta,maximize=True)]
        exhaustive=[base+float(np.dot(coef,x)) for x in feasible]
        _require(np.allclose(analytic,lp,rtol=0,atol=1e-10),"synthetic LP parity violation")
        _require(np.allclose(analytic,[min(exhaustive),max(exhaustive)],rtol=0,atol=1e-10),"synthetic exhaustive parity violation")
        checks+=4
    return {"version":"generated-availability-alignment-witness-v1","feasible_binary_alignments":len(feasible),
            "analytic_lp_exhaustive_bound_checks":checks,"violations":0,
            "availability":availability_bounds(rows,groups,total),
            "shared_tariff_contrast":shared_tariff_contrast(rows,groups,total,candidate),
            "decision_valid":False,"note":"Generated mathematical alignment witness only. No actual market, mining or operational schedule."}
