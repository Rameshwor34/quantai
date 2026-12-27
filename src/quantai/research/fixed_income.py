"""Conditional dated fixed-coupon bond valuation from a stipulated par grid.

No Treasury quote is automatically treated as a zero yield, a market bond
price or a realized return. This idealized regular-coupon model supports
explicit calendar-month grids (no business-day or ex-coupon adjustments),
ACT/ACT regular coupon accrual and ACT/365F continuous discount times.
"""
from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date

from quantai.multicurrency.model import code


def _day(x):
    if type(x) is not str:
        raise ValueError("canonical ISO calendar date required")
    v=date.fromisoformat(x)
    if v.isoformat()!=x:
        raise ValueError("canonical ISO calendar date required")
    return v


def _num(x,name):
    if type(x) not in {int,float} or not math.isfinite(x):
        raise ValueError(f"finite {name} required")
    return float(x)


def _frequency(x):
    if type(x) is not int or x not in {1,2}:
        raise ValueError("regular annual or semiannual coupon frequency required")
    return x


def _roll(anchor: date, months: int) -> date:
    y,m=divmod(anchor.year*12+anchor.month-1+months,12)
    m+=1
    last=calendar.monthrange(y,m)[1]
    eom=anchor.day==calendar.monthrange(anchor.year,anchor.month)[1]
    return date(y,m,last if eom else min(anchor.day,last))


def _regular(anchor, dates, frequency):
    if not 1<=len(dates)<=120:
        raise ValueError("bounded complete regular coupon grid required")
    if any(d!=_roll(anchor,i*(12//frequency)) for i,d in enumerate(dates,1)):
        raise ValueError("complete regular coupon grid required: no missing tenor or stub")


def _years(a,b):
    return (b-a).days/365.0


@dataclass(frozen=True)
class DiscountCurve:
    as_of: date
    currency: str
    knots: tuple[date,...]
    factors: tuple[float,...]
    frequency: int
    par_bp: tuple[float,...]

    def __post_init__(self):
        code(self.currency)
        _regular(self.as_of,self.knots,_frequency(self.frequency))
        if len(self.factors)!=len(self.knots) or len(self.par_bp)!=len(self.knots):
            raise ValueError("curve factors and par quotes must match tenor grid")
        if any(not math.isfinite(x) or x<=0 for x in self.factors):
            raise ValueError("positive finite discount factors required")

    @property
    def times(self):
        return tuple(_years(self.as_of,d) for d in self.knots)

    def discount(self,t:float,*,parallel_bp:float=0.,key_index:int|None=None)->float:
        """Log-linear DF interpolation from D(0)=1; no extrapolation.

        Shocks apply to continuous zero-rate nodes, not par quotes.
        No future curve is needed for a frozen opening-curve roll scenario.
        """
        t=_num(t,"discount horizon")
        bp=_num(parallel_bp,"zero-rate shock")
        if abs(bp)>10000:
            raise ValueError("zero-rate shock exceeds bounded scenario range")
        grid=(0.,*self.times)
        if t<0 or t>grid[-1]+1e-12:
            raise ValueError("cash flow outside curve support: no extrapolation")
        if key_index is not None and (type(key_index) is not int or not 0<=key_index<len(self.knots)):
            raise ValueError("invalid key-rate node")
        logs=[0.,*map(math.log,self.factors)]
        for i,v in enumerate(grid[1:]):
            if key_index is None or i==key_index:
                logs[i+1]-=bp/10000*v
        for i in range(1,len(grid)):
            if t<=grid[i]+1e-12:
                f=max(0.,min(1.,(t-grid[i-1])/(grid[i]-grid[i-1])))
                return math.exp(logs[i-1]+f*(logs[i]-logs[i-1]))
        raise ArithmeticError("curve bracket not found")

    def document(self):
        return {"valuation_date":self.as_of.isoformat(),"currency":self.currency,"coupon_frequency":self.frequency,
                "curve_convention":"model par coupon recursion; log-linear discount factors; ACT/365F continuous zero rates",
                "nodes":[{"date":d.isoformat(),"par_yield_bp_stipulated":p,"discount_factor":df,
                          "zero_rate_continuous_bp":-10000*math.log(df)/t}
                         for d,p,df,t in zip(self.knots,self.par_bp,self.factors,self.times,strict=True)]}


def bootstrap_par_curve(*,as_of:str,currency:str,frequency:int,par_grid:list[dict])->DiscountCurve:
    """Bootstrap complete regular annual/semiannual par grid, no missing quote fill."""
    start=_day(as_of)
    freq=_frequency(frequency)
    if type(par_grid) is not list or not par_grid or len(par_grid)>120:
        raise ValueError("complete explicit par grid required")
    dates=[]
    yields=[]
    for row in par_grid:
        if type(row) is not dict or set(row)!={"date","annual_par_bp"}:
            raise ValueError("explicit par maturity and annual basis points required")
        dates.append(_day(row["date"]))
        yields.append(_num(row["annual_par_bp"],"annual par basis points"))
    _regular(start,dates,freq)
    dfs=[]
    for y in yields:
        c=y/10000/freq
        if 1+c<=0:
            raise ValueError("invalid modeled coupon-period par rate")
        df=(1-c*math.fsum(dfs))/(1+c)
        if not math.isfinite(df) or df<=0:
            raise ValueError("par grid implies invalid nonpositive discount factor")
        dfs.append(df)
        if not math.isclose(c*math.fsum(dfs)+df,1.,rel_tol=1e-10,abs_tol=1e-10):
            raise ArithmeticError("par repricing failed")
    return DiscountCurve(start,currency,tuple(dates),tuple(dfs),freq,tuple(yields))


@dataclass(frozen=True)
class FixedCouponBond:
    currency: str
    face: float
    annual_coupon_bp: float
    frequency: int
    boundaries: tuple[date,...]

    def __post_init__(self):
        code(self.currency)
        freq=_frequency(self.frequency)
        if _num(self.face,"face")<=0 or _num(self.annual_coupon_bp,"coupon")<0:
            raise ValueError("positive face and nonnegative fixed coupon required")
        if len(self.boundaries)<2:
            raise ValueError("previous accrual boundary plus payment dates required")
        _regular(self.boundaries[0],self.boundaries[1:],freq)

    @classmethod
    def parse(cls,value):
        if type(value) is not dict or set(value)!={"currency","face","annual_coupon_bp","frequency","coupon_boundaries"}:
            raise ValueError("exact bond coupon schedule fields required")
        if type(value["coupon_boundaries"]) is not list:
            raise ValueError("explicit coupon boundaries required")
        return cls(value["currency"],_num(value["face"],"face"),_num(value["annual_coupon_bp"],"coupon"),
                   value["frequency"],tuple(_day(d) for d in value["coupon_boundaries"]))

    @property
    def coupon(self):
        return self.face*self.annual_coupon_bp/10000/self.frequency

    @property
    def maturity(self):
        return self.boundaries[-1]

    def flows(self):
        return [(d,self.coupon,self.face if d==self.maturity else 0.) for d in self.boundaries[1:]]

    def accrued(self,d):
        if not self.boundaries[0]<=d<=self.maturity:
            raise ValueError("settlement outside coupon schedule")
        if d in self.boundaries:
            return 0.
        for a,b in zip(self.boundaries[:-1],self.boundaries[1:],strict=True):
            if a<d<b:
                return self.coupon*(d-a).days/(b-a).days
        raise ArithmeticError("accrual bracket not found")


def _valuation(bond,curve,settlement,*,parallel_bp=0.,key_index=None):
    if bond.currency!=curve.currency or settlement<curve.as_of:
        raise ValueError("bond/curve currency and valuation date must be compatible")
    accrued=bond.accrued(settlement)
    rows=[]
    for d,c,p in bond.flows():
        if d>settlement:
            t=_years(settlement,d)
            pv=(c+p)*curve.discount(t,parallel_bp=parallel_bp,key_index=key_index)
            rows.append((t,pv))
    dirty=math.fsum(pv for _,pv in rows)
    if not math.isfinite(dirty):
        raise ValueError("nonfinite model valuation")
    return {"dirty":dirty,"accrued":accrued,"clean":dirty-accrued},rows


def price_bond(bond:FixedCouponBond,curve:DiscountCurve)->dict:
    """After-payment settlement convention: same-day coupon not in price."""
    price,_=_valuation(bond,curve,curve.as_of)
    return {**price,"date":curve.as_of.isoformat(),"currency":bond.currency,
            "accrued_convention":"ACT/ACT regular coupon fraction; payments through settlement excluded",
            "clean_dirty_residual":price["dirty"]-price["clean"]-price["accrued"]}


def rate_risk(bond:FixedCouponBond,curve:DiscountCurve,*,bump_bp:float=1.,scenario_bp=())->dict:
    shock=_num(bump_bp,"zero-rate bump")
    if not .01<=shock<=100:
        raise ValueError("node bump must be between 0.01 and 100 bp")
    if type(scenario_bp) not in {list,tuple} or len(scenario_bp)>30:
        raise ValueError("bounded explicit parallel scenario grid required")
    scenarios=[_num(x,"parallel scenario shock") for x in scenario_bp]
    if any(abs(x)>1000 for x in scenarios) or len(set(scenarios))!=len(scenarios):
        raise ValueError("unique parallel scenarios within +/-1000 bp required")
    base,rows=_valuation(bond,curve,curve.as_of)
    pv=base["dirty"]
    if pv<=0:
        raise ValueError("rate sensitivity requires positive remaining model PV")
    up=_valuation(bond,curve,curve.as_of,parallel_bp=shock)[0]["dirty"]
    down=_valuation(bond,curve,curve.as_of,parallel_bp=-shock)[0]["dirty"]
    h=shock/10000
    parallel=(down-up)/(2*shock)
    keys=[]
    for i,d in enumerate(curve.knots):
        u=_valuation(bond,curve,curve.as_of,parallel_bp=shock,key_index=i)[0]["dirty"]
        low_pv=_valuation(bond,curve,curve.as_of,parallel_bp=-shock,key_index=i)[0]["dirty"]
        keys.append({"node":d.isoformat(),"dv01":(low_pv-u)/(2*shock)})
    duration=math.fsum(t*v for t,v in rows)/pv
    convexity=math.fsum(t*t*v for t,v in rows)/pv
    stress=[]
    for bp in scenarios:
        delta=bp/10000
        first=-pv*duration*delta
        second=.5*pv*convexity*delta*delta
        exact=_valuation(bond,curve,curve.as_of,parallel_bp=bp)[0]["dirty"]-pv
        stress.append({"shock_bp":bp,"exact_model_price_change":exact,"duration_component":first,
                       "convexity_component":second,"higher_order_residual":exact-first-second})
    return {"parallel_zero_rate_bump_bp":shock,"parallel_dv01":parallel,
            "duration_continuous_zero_shift":duration,
            "convexity_continuous_zero_shift":convexity,
            "parallel_stress_decomposition":stress,
            "finite_difference_duration":(down-up)/(2*pv*h),
            "finite_difference_convexity":(up+down-2*pv)/(pv*h*h),
            "key_rate_dv01":keys,"sum_key_dv01_minus_parallel":math.fsum(x["dv01"] for x in keys)-parallel,
            "scope":"conditional centered continuous zero-node shocks; not par-yield DV01, tradeable positions or hedging recommendations"}


def holding_period(bond:FixedCouponBond,opening:DiscountCurve,*,end:str,
                   annual_effective_reinvestment_bp:float,closing:DiscountCurve|None=None)->dict:
    """Decompose model P&L with fixed opening term-structure roll, not future foresight."""
    start=opening.as_of
    stop=_day(end)
    if not start<stop<=bond.maturity:
        raise ValueError("holding horizon must end after start and no later than maturity")
    reinvest=_num(annual_effective_reinvestment_bp,"reinvestment rate")/10000
    if reinvest<=-1:
        raise ValueError("annual effective reinvestment rate must exceed -100%")
    initial=price_bond(bond,opening)
    if initial["dirty"]<=0:
        raise ValueError("positive opening model dirty price required")
    frozen,_=_valuation(bond,opening,stop)
    coupons=principal=interest=0.
    for d,c,p in bond.flows():
        if start<d<=stop:
            coupons+=c
            principal+=p
            interest+=(c+p)*math.expm1(math.log1p(reinvest)*_years(d,stop))
    carry=coupons+frozen["accrued"]-initial["accrued"]
    roll=frozen["clean"]-initial["clean"]
    frozen_pnl=frozen["dirty"]+coupons+principal+interest-initial["dirty"]
    result={"opening_dirty":initial["dirty"],"closing_frozen_curve_dirty":frozen["dirty"],"coupon_cash":coupons,
            "principal_cash":principal,"stipulated_reinvestment_interest":interest,"coupon_carry_including_accrual_change":carry,
            "clean_price_roll_on_frozen_opening_curve":roll,"frozen_curve_model_pnl":frozen_pnl,
            "frozen_curve_model_return":frozen_pnl/initial["dirty"],
            "frozen_identity_residual":frozen_pnl-carry-roll-principal-interest,
            "realized_return_verified":False,"closing_curve_model_return":None,"closing_curve_model_pnl":None,
            "rate_move_pnl":None,"closing_identity_residual":None}
    if closing is not None:
        if closing.as_of!=stop:
            raise ValueError("closing modeled curve must match holding horizon")
        current=price_bond(bond,closing)
        pnl=current["dirty"]+coupons+principal+interest-initial["dirty"]
        move=current["dirty"]-frozen["dirty"]
        result.update(closing_dirty=current["dirty"],closing_curve_model_pnl=pnl,
                      closing_curve_model_return=pnl/initial["dirty"],rate_move_pnl=move,
                      closing_identity_residual=pnl-carry-roll-principal-interest-move)
    if not all(math.isfinite(v) for v in result.values() if type(v) is float):
        raise ValueError("nonfinite model decomposition")
    scale=max(initial["dirty"],abs(frozen_pnl),coupons+principal,abs(interest),1.)
    for key in ("frozen_identity_residual","closing_identity_residual"):
        if result[key] is not None and abs(result[key])>1e-10*scale:
            raise ArithmeticError("model holding period P&L failed reconciliation")
    return result


def short_treasury_par_grid_support(nominal_archive) -> dict:
    """Local quote-support witness on the native archive, not bond market prices.

    Complete 6m/1y nominal par labels admit a conditional two-node coupon
    recursion only. The archive has no 18-month node; do not interpolate
    or extend to a 2-year model by silently dropping that coupon period.
    This routine returns support and repricing residual, not rate rows.
    """
    from decimal import Decimal

    if nominal_archive.key!="nominal":
        raise ValueError("native Treasury nominal par quote archive required")
    counts={"source_date_labels":len(nominal_archive.rows),"missing_required_quotes":0,
            "conditional_one_year_grid_supported":0,"model_invalid":0}
    residuals=[]
    for day,row in nominal_archive.rows.items():
        rates=[row.get("6 Mo"),row.get("1 Yr")]
        if any(v is None for v in rates):
            counts["missing_required_quotes"]+=1
            continue
        if any(type(v) is not Decimal or not v.is_finite() for v in rates):
            raise ValueError("native annual percentage quotes required")
        grid=[{"date":_roll(day,6*i).isoformat(),"annual_par_bp":float(v*100)}
              for i,v in enumerate(rates,1)]
        try:
            c=bootstrap_par_curve(as_of=day.isoformat(),currency="USD",frequency=2,par_grid=grid)
        except ValueError:
            counts["model_invalid"]+=1
            continue
        counts["conditional_one_year_grid_supported"]+=1
        for i,p in enumerate(c.par_bp,1):
            residuals.append(abs(p/20000*math.fsum(c.factors[:i])+c.factors[i-1]-1))
    if sum(counts[k] for k in ("missing_required_quotes","conditional_one_year_grid_supported","model_invalid"))!=counts["source_date_labels"]:
        raise ArithmeticError("native support partition failed")
    return {**counts,"native_18_month_label_present":"1.5 Yr" in nominal_archive.columns,
            "two_year_no_interpolation_supported":None if all(label in nominal_archive.columns for label in ("6 Mo","1 Yr","1.5 Yr","2 Yr")) else False,
            "max_conditional_par_repricing_residual":max(residuals) if residuals else None,
            "scope":"Retrospective native quote support for a hypothetical regular coupon curve only; no as-issued clock, market bond prices, actual securities or realized returns."}
