"""Hypothetical MineAI liquidity runway, not funding or mining recommendations.

Cash need is evaluated under the existing day-open-cost/day-close-reward
ledger. A reserve threshold is a retrospective diagnostic on stipulated
paths, not a deployable rule or guarantee about future liquidity.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import date

import numpy as np
from scipy.stats import beta

from quantai.mine.economic import EconomicLedger, daily_ledger
from quantai.mine.economic_risk import (
    MINE_RISK_PROTOCOL,
    common_innovations,
    economic_policy,
    reconcile_economic_ledger,
    reward_regime,
)

LIQUIDITY_PROTOCOL={
    "start":MINE_RISK_PROTOCOL["start"],"days":MINE_RISK_PROTOCOL["days"],
    "paths":MINE_RISK_PROTOCOL["paths"],"seed":MINE_RISK_PROTOCOL["seed"],
    "regimes":[r["id"] for r in MINE_RISK_PROTOCOL["regimes"]],
    "policies":["reference_operation","derated_maintenance"],
    "reserve_above_capex_usd":[0.,10.,25.,50.,100.,350.],
    "runway_days":[1,15,30,60,90],"conditional_binomial_level":.95,
}


def required_opening_cash(ledger:EconomicLedger) -> np.ndarray:
    """Exact minimum cash required for no negative day-open balance on each path.

    C_req = capex + max(0,max_t(cost_t - sum_{s<t} net_s)).
    This is conditional on the entire specific hypothetical path, *not* a
    decision based on future information. Costs precede revenue even on day 1.
    """
    net=np.asarray(ledger.daily_net,dtype=float)
    costs=np.asarray(ledger.operating_cost,dtype=float)
    if (net.ndim!=2 or costs.shape!=(len(net),) or not net.size
            or not np.isfinite(net).all() or not np.isfinite(costs).all() or (costs<0).any()):
        raise ValueError("finite day-by-path net cash and nonnegative daily costs required")
    prior=np.vstack([np.zeros((1,net.shape[1])),np.cumsum(net[:-1],axis=0)])
    requirement=ledger.scenario.capex_usd+np.maximum(0.,(costs[:,None]-prior).max(axis=0))
    if not np.isfinite(requirement).all():
        raise ValueError("cash requirement overflow")
    return requirement


def conditional_binomial(count:int,n:int,*,level:float=.95) -> dict:
    """Clopper-Pearson interval conditional on independent simulated path columns."""
    if (type(count) is not int or type(n) is not int or not 0<=count<=n or n<1
            or not np.isfinite(level) or not 0<level<1):
        raise ValueError("invalid conditional binomial counts")
    tail=(1-level)/2
    fraction=count/n
    return {"count":count,"n":n,"fraction":fraction,
            "conditional_mc_se":float(np.sqrt(fraction*(1-fraction)/n)),
            "conditional_exact_interval":[float(beta.ppf(tail,count,n-count+1)) if count else 0.,
                                          float(beta.ppf(1-tail,count+1,n-count)) if count<n else 1.],
            "level":level,"assumption":"independent stipulated path columns; not real-world confidence"}


def _summary(v:np.ndarray) -> dict:
    return {"mean":float(v.mean()),"conditional_mc_se":float(v.std(ddof=1)/np.sqrt(len(v))) if len(v)>1 else None,
            "min":float(v.min()),"p05":float(np.quantile(v,.05)),"p50":float(np.median(v)),
            "p95":float(np.quantile(v,.95)),"max":float(v.max())}


def runway_summary(ledger:EconomicLedger,*,days=(1,15,30,60,90),level:float=.95) -> dict:
    """First-opening-shortfall survival and deficit depth/duration.

    Right-censored paths are not assigned a fictitious event date. Accounting
    continues after breach, so survival is the first-breach indicator, not
    a statement that operations actually continue.
    """
    horizon=len(ledger.days)
    if (not days or any(type(d) is not int or not 1<=d<=horizon for d in days)
            or list(days)!=sorted(set(days))):
        raise ValueError("runway days must be distinct, ordered, and in horizon")
    first=np.array([(d-ledger.days[0]).days+1 if d is not None else horizon+1
                    for d in ledger.first_liquidity_shortfall])
    events=first<=horizon
    deficit=np.maximum(0.,-ledger.opening_balance_after_costs)
    curve=[]
    for d in days:
        count=int((first>d).sum())
        curve.append({"day":d,"no_first_shortfall":conditional_binomial(count,len(first),level=level)})
    return {"first_shortfall_count":int(events.sum()),"right_censored_count":int((~events).sum()),
            "first_shortfall_day_given_event":_summary(first[events].astype(float)) if events.any() else None,
            "no_first_shortfall_curve":curve,"maximum_opening_deficit_usd":_summary(deficit.max(axis=0)),
            "days_in_opening_deficit":_summary((deficit>0).sum(axis=0).astype(float))}


def reserve_witness(base:EconomicLedger,variant:EconomicLedger,*,tolerance:float=1e-8) -> dict:
    """Independent threshold, reserve shift, and project-return invariance checks."""
    if base.days!=variant.days or base.daily_net.shape!=variant.daily_net.shape:
        raise ValueError("reserve comparison requires matched horizon and paths")
    # The scenarios must differ only in supplied opening cash.
    if replace(base.scenario,opening_cash_usd=variant.scenario.opening_cash_usd)!=variant.scenario:
        raise ValueError("only opening cash may differ in reserve witness")
    delta=variant.scenario.opening_cash_usd-base.scenario.opening_cash_usd
    requirement=required_opening_cash(base)
    cash=variant.scenario.opening_cash_usd
    observed=np.array([d is not None for d in variant.first_liquidity_shortfall])
    predicted=requirement>cash
    ambiguous=np.abs(requirement-cash)<=tolerance
    mismatch=int((observed!=predicted).sum())
    nonboundary_mismatch=int(((observed!=predicted)&~ambiguous).sum())
    errors={
        "npv_max_abs_error":float(np.max(np.abs(variant.discounted_npv-base.discounted_npv))),
        "net_cashflow_max_abs_error":float(np.max(np.abs(variant.daily_net-base.daily_net))),
        "opening_balance_shift_max_abs_error":float(np.max(np.abs(variant.opening_balance_after_costs-base.opening_balance_after_costs-delta))),
        "closing_balance_shift_max_abs_error":float(np.max(np.abs(variant.closing_balance-base.closing_balance-delta))),
        "requirement_invariance_error":float(np.max(np.abs(required_opening_cash(variant)-requirement))),
    }
    payback_same=variant.first_payback_day==base.first_payback_day
    return {"max_absolute_residuals":errors,"payback_dates_same":payback_same,
            "threshold_prediction_mismatches":mismatch,"near_boundary_paths":int(ambiguous.sum()),
            "nonboundary_mismatches":nonboundary_mismatch,
            "passes":nonboundary_mismatch==0 and payback_same and max(errors.values())<=tolerance}


def paired_requirement_comparison(a:np.ndarray,b:np.ndarray,*,opening_cash_grid:list[float]) -> dict:
    """Variant minus reference pathwise cash need and fixed cash-level breach contrasts."""
    a=np.asarray(a,dtype=float)
    b=np.asarray(b,dtype=float)
    if (a.ndim!=1 or a.shape!=b.shape or not len(a) or not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("aligned finite path cash requirements needed")
    if not opening_cash_grid or not np.isfinite(opening_cash_grid).all():
        raise ValueError("fixed finite cash grid required")
    return {"cash_requirement_delta_usd":_summary(b-a),
            "variant_higher_requirement_fraction":float((b>a).mean()),
            "fixed_cash_breach_indicator_deltas":[{"opening_cash_usd":cash,
                "variant_minus_reference":_summary((b>cash).astype(float)-(a>cash).astype(float))}
                for cash in opening_cash_grid]}


def run_liquidity_runway_study() -> dict:
    """Read-only fixed 3 regimes × 2 operations × 6 reserves, aggregate only."""
    p=LIQUIDITY_PROTOCOL
    start=date.fromisoformat(p["start"])
    a,b=common_innovations(days=p["days"],paths=p["paths"],seed=p["seed"])
    rows=[]
    required={}
    for regime in MINE_RISK_PROTOCOL["regimes"]:
        reward=reward_regime(a,b,regime=regime)
        for name in p["policies"]:
            policy=economic_policy(start,name,regime)
            base=daily_ledger(start,reward,policy)
            if not reconcile_economic_ledger(base,reward)["passes"]:
                raise ArithmeticError("baseline physical/cash ledger did not reconcile")
            req=required_opening_cash(base)
            required[regime["id"],name]=req
            previous=np.ones(len(req),dtype=bool)
            previous_first=np.zeros(len(req),dtype=int)
            grid=[]
            for reserve in p["reserve_above_capex_usd"]:
                cash=policy.capex_usd+reserve
                ledger=daily_ledger(start,reward,replace(policy,opening_cash_usd=cash))
                w=reserve_witness(base,ledger)
                if not w["passes"]:
                    raise ArithmeticError("reserve threshold or accounting invariance failed")
                independent=reconcile_economic_ledger(ledger,reward)
                if not independent["passes"]:
                    raise ArithmeticError("reserve ledger independent reconciliation failed")
                observed=np.array([d is not None for d in ledger.first_liquidity_shortfall])
                first=np.array([(d-start).days+1 if d is not None else len(ledger.days)+1
                                for d in ledger.first_liquidity_shortfall])
                if (observed&~previous).any() or (first<previous_first).any():
                    raise ArithmeticError("larger reserve worsened first-shortfall path")
                previous=observed
                previous_first=first
                grid.append({"reserve_above_capex_usd":reserve,"opening_cash_usd":cash,
                             "threshold_breach":conditional_binomial(int((req>cash).sum()),len(req),level=p["conditional_binomial_level"]),
                             "runway":runway_summary(ledger,days=p["runway_days"],level=p["conditional_binomial_level"]),
                             "reserve_witness":w,"independent_ledger_reconciliation":independent})
            rows.append({"regime":regime["id"],"policy":name,"capex_usd":policy.capex_usd,
                         "required_opening_cash_usd":_summary(req),
                         "required_reserve_above_capex_usd":_summary(req-policy.capex_usd),
                         "project_npv_usd":_summary(base.discounted_npv),
                         "reserve_scenarios":grid,"monotonic_breach_and_runway_paths":True})
    comparisons=[]
    # All frozen operations have identical hypothetical capex; check before
    # translating the predeclared reserve grid into total opening cash.
    capex_values={r["capex_usd"] for r in rows}
    if len(capex_values)!=1:
        raise ValueError("paired absolute cash grid needs common hypothetical capex")
    cash_grid=[next(iter(capex_values))+v for v in p["reserve_above_capex_usd"]]
    for r in p["regimes"]:
        comparisons.append({"contrast":"operation_within_regime","regime":r,
                            **paired_requirement_comparison(required[r,p["policies"][0]],required[r,p["policies"][1]],
                                                            opening_cash_grid=cash_grid)})
    for r in p["regimes"][1:]:
        for policy in p["policies"]:
            comparisons.append({"contrast":"stress_vs_reference_regime","regime":r,"policy":policy,
                                **paired_requirement_comparison(required["reference",policy],required[r,policy],
                                                                opening_cash_grid=cash_grid)})
    report={"version":"1.0.0","protocol":p,"common_innovations_sha256":hashlib.sha256(a.astype("<f8").tobytes()+b.astype("<f8").tobytes()).hexdigest(),
            "scope":"hypothetical educational liquidity accounting; no actual mining, BTC forecast, funding recommendation, or reserve selection",
            "limitations":"Exact pathwise cash requirement uses complete hypothetical future cash-flow path; not an admissible live policy. Frozen reserve grid is compared, never chosen from outcomes. Conditional intervals and MC SE assume independent simulated columns, not real-world liquidity risk. Stress regimes have no assigned probabilities. Shortfall is marked at day open before reward; accounting continues after breach; censored means no event within horizon only.",
            "rows":rows,"paired_comparisons":comparisons}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
