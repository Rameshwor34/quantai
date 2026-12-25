"""Bounded conditional mining cash-flow stress study, not a price forecast.

Price and difficulty are dimensionless hypothetical multipliers, not fitted
BTC processes. No market calibration, actual mining, or investment advice.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace
from datetime import date, timedelta

import numpy as np

from quantai.mine.economic import (
    MAX_CELLS,
    MAX_DAYS,
    MAX_PATHS,
    EconomicLedger,
    EconomicScenario,
    Maintenance,
    TariffChange,
    daily_ledger,
)
from quantai.mine.rigs import get_rig

MINE_RISK_PROTOCOL={
    "start":"2027-01-01","days":90,"paths":256,"seed":42,
    "initial_reward_usd_ths_day":.12,"price_log_sigma":.018,"difficulty_log_sigma":.006,
    "innovation_correlation":.25,"price_daily_log_drift":0.,"difficulty_daily_log_drift":.001,
    "regimes":[
        {"id":"reference","shock_day":30,"price_factor":1.,"difficulty_factor":1.,"reward_factor":1.,"tariff_factor":1.},
        {"id":"price_difficulty_stress","shock_day":30,"price_factor":.65,"difficulty_factor":1.4,"reward_factor":1.,"tariff_factor":1.},
        {"id":"joint_reward_tariff_stress","shock_day":30,"price_factor":.75,"difficulty_factor":1.25,"reward_factor":.5,"tariff_factor":1.5},
    ],
    "policies":["reference_operation","derated_maintenance","higher_reserve"],
    "tariff_change_day":30,"tail_loss_alpha":.95,
}


def common_innovations(*,days:int,paths:int,seed:int) -> tuple[np.ndarray,np.ndarray]:
    """Independent path columns, paired across every regime and policy."""
    if (type(days) is not int or type(paths) is not int or type(seed) is not int
            or not 1<=days<=MAX_DAYS or not 1<=paths<=MAX_PATHS
            or days*paths>MAX_CELLS or not 0<=seed<2**32):
        raise ValueError("bounded innovation matrix required")
    rng=np.random.default_rng(seed)
    return rng.standard_normal((days,paths)),rng.standard_normal((days,paths))


def reward_regime(
    price_z:np.ndarray,difficulty_z:np.ndarray,*,regime:dict,protocol:dict=MINE_RISK_PROTOCOL,
) -> np.ndarray:
    """Explicit hypothetical reward = base * price multiplier / difficulty * reward shock.

    Day zero has no stochastic innovation. Stress changes are persistent step
    factors beginning at the declared zero-based day. Common innovations make
    all paths exactly aligned and regime ratios analytically identifiable.
    """
    a=np.asarray(price_z,dtype=float)
    b=np.asarray(difficulty_z,dtype=float)
    if (a.ndim!=2 or a.shape!=b.shape or not a.size or a.size>MAX_CELLS
            or not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("aligned finite bounded day-by-path innovation matrices required")
    n=len(a)
    s=regime["shock_day"]
    rho=protocol["innovation_correlation"]
    factors=[regime["price_factor"],regime["difficulty_factor"],regime["reward_factor"]]
    params=[protocol["initial_reward_usd_ths_day"],protocol["price_log_sigma"],
            protocol["difficulty_log_sigma"],rho,protocol["price_daily_log_drift"],
            protocol["difficulty_daily_log_drift"],*factors]
    if (type(s) is not int or not 0<=s<n or not np.isfinite(params).all()
            or not -1<=rho<=1 or min(factors)<=0 or min(params[:3])<0):
        raise ValueError("invalid hypothetical reward factors")
    pi=protocol["price_daily_log_drift"]+protocol["price_log_sigma"]*a
    di=protocol["difficulty_daily_log_drift"]+protocol["difficulty_log_sigma"]*(rho*a+np.sqrt(1-rho*rho)*b)
    pi[0]=0.
    di[0]=0.
    ratio=np.exp(np.cumsum(pi-di,axis=0))
    ratio[s:]*=factors[0]/factors[1]*factors[2]
    out=protocol["initial_reward_usd_ths_day"]*ratio
    if not np.isfinite(out).all() or (out>1e6).any():
        raise ValueError("hypothetical reward outside economic ledger range")
    return out


def economic_policy(start:date,policy:str,regime:dict) -> EconomicScenario:
    """Frozen dated operational assumptions; reserve is funding, not project income."""
    if policy not in MINE_RISK_PROTOCOL["policies"]:
        raise ValueError("unknown fixed economic policy")
    multiplier=regime["tariff_factor"]
    if not np.isfinite(multiplier) or multiplier<=0:
        raise ValueError("tariff factor must be finite and positive")
    change=start+timedelta(days=MINE_RISK_PROTOCOL["tariff_change_day"])
    # Capex and tariff values are deliberately hypothetical, not actual quotes.
    base=EconomicScenario(
        rig="s21_pro",uptime=.95,auxiliary_active_fraction=.08,standby_fraction=.07,
        fixed_usd_day=.7,tariff=(TariffChange(start,.065),TariffChange(change,.075*multiplier)),
        maintenance=(Maintenance(start+timedelta(days=20),.5,35.),Maintenance(start+timedelta(days=60),.5,35.)),
        daily_hashrate_retention=.9995,daily_efficiency_multiplier=1.0005,
        capex_usd=1500.,opening_cash_usd=1550.,annual_discount_rate=.10,
    )
    if policy=="higher_reserve":
        return replace(base,opening_cash_usd=1900.)
    if policy=="derated_maintenance":
        return replace(base,uptime=.87,auxiliary_active_fraction=.04,standby_fraction=.04,
                       maintenance=(Maintenance(start+timedelta(days=15),.75,50.),
                                    Maintenance(start+timedelta(days=45),.75,50.)),
                       daily_hashrate_retention=.9998,daily_efficiency_multiplier=1.0002)
    return base


def reconcile_economic_ledger(ledger:EconomicLedger,rewards:np.ndarray) -> dict:
    """Independent scalar physical/calendar cash flow oracle, then vector comparison."""
    scenario=ledger.scenario
    rig=get_rig(scenario.rig)
    n,k=ledger.revenue.shape
    if np.asarray(rewards).shape!=(n,k):
        raise ValueError("reconciliation requires precisely the ledger reward matrix")
    price_lookup={t.effective:t.usd_kwh for t in scenario.tariff}
    maintenance={m.day:m for m in scenario.maintenance}
    tariff=0.
    cash=np.full(k,scenario.opening_cash_usd-scenario.capex_usd)
    npv=np.full(k,-scenario.capex_usd)
    cumulative=np.zeros(k)
    first_payback=[None]*k
    first_shortfall=[None]*k
    maximum={key:0. for key in ("hashrate","efficiency","energy","tariff","electricity","revenue",
                                "operating_cost","daily_net","opening_after_cost","closing_cash","npv")}
    def check(name,a,b):
        maximum[name]=max(maximum[name],float(np.max(np.abs(np.asarray(a)-np.asarray(b)))))
    for i,day in enumerate(ledger.days):
        tariff=price_lookup.get(day,tariff)
        event=maintenance.get(day)
        active=scenario.uptime*(1-(event.unavailable_fraction if event else 0.))
        aged_hash=rig["hashrate_ths"]*scenario.daily_hashrate_retention**i
        efficiency=rig["efficiency_j_th"]*scenario.daily_efficiency_multiplier**i
        kwh=(aged_hash*efficiency/1000.)*(24.*active*(1+scenario.auxiliary_active_fraction)
                                               +24.*(1-active)*scenario.standby_fraction)
        electricity=kwh*tariff
        costs=electricity+scenario.fixed_usd_day+(event.cost_usd if event else 0.)
        revenue=aged_hash*active*rewards[i]
        net=revenue-costs
        cash-=costs
        check("opening_after_cost",ledger.opening_balance_after_costs[i],cash)
        for j,val in enumerate(cash):
            if val<0 and first_shortfall[j] is None:
                first_shortfall[j]=day
        cash+=revenue
        cumulative+=net
        for j,val in enumerate(cumulative):
            if scenario.capex_usd>0 and val>=scenario.capex_usd and first_payback[j] is None:
                first_payback[j]=day
        factor_open=(1+scenario.annual_discount_rate)**(i/365.)
        factor_close=(1+scenario.annual_discount_rate)**((i+1)/365.)
        npv+=revenue/factor_close-costs/factor_open
        for name,observed,expected in (
            ("hashrate",ledger.active_hashrate_ths[i],aged_hash*active),
            ("efficiency",ledger.effective_efficiency_j_th[i],efficiency),
            ("energy",ledger.energy_kwh[i],kwh),("tariff",ledger.tariff_usd_kwh[i],tariff),
            ("electricity",ledger.electricity_cost[i],electricity),
            ("revenue",ledger.revenue[i],revenue),("operating_cost",ledger.operating_cost[i],costs),
            ("daily_net",ledger.daily_net[i],net),("closing_cash",ledger.closing_balance[i],cash)):
            check(name,observed,expected)
    check("npv",ledger.discounted_npv,npv)
    dates_match=tuple(first_payback)==ledger.first_payback_day and tuple(first_shortfall)==ledger.first_liquidity_shortfall
    return {"max_absolute_residuals":maximum,"event_dates_match":dates_match,
            "passes":dates_match and max(maximum.values())<=1e-7}


def _distribution(values:np.ndarray) -> dict:
    return {"mean":float(values.mean()),"mc_se":float(values.std(ddof=1)/np.sqrt(len(values))) if len(values)>1 else None,
            "p05":float(np.quantile(values,.05)),"median":float(np.median(values)),
            "p95":float(np.quantile(values,.95))}


def _loss_tail(npv:np.ndarray,alpha:float) -> dict:
    if not 0<alpha<1:
        raise ValueError("tail alpha must be in (0,1)")
    loss=np.sort(-npv)
    n=len(loss)
    mass=(1-alpha)*n
    full=min(int(np.floor(mass)),n-1)
    residual=mass-full
    es=(loss[n-full:].sum()+residual*loss[n-full-1])/mass
    return {"alpha":alpha,"signed_loss_var_usd":float(loss[int(np.ceil(alpha*n))-1]),
            "signed_loss_es_usd":float(es)}


def conditional_economic_risk(ledger:EconomicLedger,*,alpha:float=.95) -> dict:
    """Conditional NPV loss, liquidity shortfalls and right-censored first payback."""
    npv=ledger.discounted_npv
    n=len(npv)
    hit=np.array([d is not None for d in ledger.first_liquidity_shortfall])
    paid=np.array([d is not None for d in ledger.first_payback_day])
    paydays=np.array([(d-ledger.days[0]).days+1 for d in ledger.first_payback_day if d is not None],dtype=float)
    shortdays=np.array([(d-ledger.days[0]).days+1 for d in ledger.first_liquidity_shortfall if d is not None],dtype=float)
    deficit=np.maximum(0.,-ledger.opening_balance_after_costs)
    pay_defined=ledger.scenario.capex_usd>0
    return {"n_paths":n,"npv_usd":_distribution(npv),"signed_npv_loss_tail":_loss_tail(npv,alpha),
            "negative_npv_fraction":float((npv<0).mean()),
            "shortfall":{"ever_fraction":float(hit.mean()),"count":int(hit.sum()),
                         "first_day_given_shortfall":_distribution(shortdays) if len(shortdays) else None,
                         "max_opening_cash_deficit_usd":_distribution(deficit.max(axis=0)),
                         "days_in_opening_cash_deficit":_distribution((deficit>0).sum(axis=0)),
                         "terminal_negative_cash_fraction":float((ledger.closing_balance[-1]<0).mean())},
            "payback":{"defined":pay_defined,"recovered_count":int(paid.sum()) if pay_defined else None,
                       "right_censored_count":int((~paid).sum()) if pay_defined else None,
                       "first_day_given_recovered":_distribution(paydays) if len(paydays) else None},
            "energy_kwh_total":float(ledger.energy_kwh.sum()),"operating_cost_usd_total":float(ledger.operating_cost.sum())}


def paired_economic_risk(a:EconomicLedger,b:EconomicLedger) -> dict:
    """Variant minus reference by same path column; do not average regimes."""
    if a.days!=b.days or a.discounted_npv.shape!=b.discounted_npv.shape:
        raise ValueError("paired economics requires aligned horizon and path count")
    hit_a=np.array([d is not None for d in a.first_liquidity_shortfall],dtype=float)
    hit_b=np.array([d is not None for d in b.first_liquidity_shortfall],dtype=float)
    paid_a=np.array([d is not None for d in a.first_payback_day],dtype=float)
    paid_b=np.array([d is not None for d in b.first_payback_day],dtype=float)
    delta=b.discounted_npv-a.discounted_npv
    return {"npv_delta_usd":_distribution(delta),"shortfall_indicator_delta":_distribution(hit_b-hit_a),
            "payback_by_horizon_indicator_delta":_distribution(paid_b-paid_a)
            if a.scenario.capex_usd>0 and b.scenario.capex_usd>0 else None,
            "negative_npv_indicator_delta":_distribution((b.discounted_npv<0).astype(float)-(a.discounted_npv<0).astype(float)),
            "pathwise_npv_delta_negative_fraction":float((delta<0).mean())}


def run_mine_risk_study() -> dict:
    """Three stipulated regimes x three fixed policies, aggregate JSON only."""
    p=MINE_RISK_PROTOCOL
    start=date.fromisoformat(p["start"])
    a,b=common_innovations(days=p["days"],paths=p["paths"],seed=p["seed"])
    ledgers={}
    rows=[]
    for regime in p["regimes"]:
        reward=reward_regime(a,b,regime=regime)
        for label in p["policies"]:
            policy=economic_policy(start,label,regime)
            ledger=daily_ledger(start,reward,policy)
            witness=reconcile_economic_ledger(ledger,reward)
            if not witness["passes"]:
                raise ArithmeticError("independent economic ledger reconciliation failed")
            ledgers[regime["id"],label]=ledger
            rows.append({"regime":regime["id"],"policy":label,"dated_assumptions":asdict(policy),
                         "risk":conditional_economic_risk(ledger,alpha=p["tail_loss_alpha"]),"reconciliation":witness})
    comparisons=[]
    for regime in p["regimes"]:
        for variant in p["policies"][1:]:
            key=regime["id"]
            comparisons.append({"contrast":"policy_within_regime","regime":key,"variant":variant,
                                **paired_economic_risk(ledgers[key,p["policies"][0]],ledgers[key,variant])})
    for regime in p["regimes"][1:]:
        for label in p["policies"]:
            key=regime["id"]
            comparisons.append({"contrast":"stress_vs_reference_regime","regime":key,"policy":label,
                                **paired_economic_risk(ledgers["reference",label],ledgers[key,label])})
    report={"version":"1.0.0","protocol":p,"scope":"hypothetical conditional educational scenarios; no real BTC prices/difficulty forecasts, actual mining or financial advice",
            "limitations":"regimes not assigned probabilities; independent paths conditional on stipulated synthetic law, MC SE only; no policy selected, taxes financing resale market quotes omitted; shortfall does not stop accounting; recovered-only payback times exclude censored paths",
            "common_innovations_sha256":hashlib.sha256(a.astype("<f8").tobytes()+b.astype("<f8").tobytes()).hexdigest(),
            "rows":rows,"paired_comparisons":comparisons}
    # Dates are explicit ISO strings; round-trip JSON ensures strict serialization.
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False,default=lambda d:d.isoformat())
    return {**json.loads(wire),"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
