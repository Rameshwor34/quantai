"""Model-only fixed-coupon bond cashflow/discount-curve scenario."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.backtest.source_admission import content_sha256
from quantai.research.fixed_income import (
    FixedCouponBond,
    bootstrap_par_curve,
    holding_period,
    price_bond,
    rate_risk,
)


def audit(payload):
    fields={"schema","data_scope","opening_curve","bond","holding_end","closing_curve","annual_effective_reinvestment_bp","risk_bump_bp","parallel_scenario_bp","reinvestment_sensitivity_bp"}
    if type(payload) is not dict or set(payload)!=fields or payload["schema"]!="quantai-fixed-income-scenario-v1":
        raise ValueError("exact fixed-income scenario fields required")
    if payload["data_scope"]!="stipulated_model_scenario":
        raise ValueError("model-only stipulated scenario required; do not relabel historical Treasury quotations")
    def curve(d):
        if type(d) is not dict or set(d)!={"as_of","currency","frequency","par_grid"}:
            raise ValueError("exact explicit par curve model required")
        return bootstrap_par_curve(**d)
    opening=curve(payload["opening_curve"])
    closing=curve(payload["closing_curve"]) if payload["closing_curve"] is not None else None
    bond=FixedCouponBond.parse(payload["bond"])
    rates=payload["reinvestment_sensitivity_bp"]
    if type(rates) is not list or not 1<=len(rates)<=20 or any(type(x) not in {int,float} for x in rates) or len(set(rates))!=len(rates):
        raise ValueError("explicit bounded unique reinvestment sensitivity grid required")
    sensitivity=[]
    for rate in rates:
        r=holding_period(bond,opening,end=payload["holding_end"],annual_effective_reinvestment_bp=rate,closing=closing)
        sensitivity.append({"stipulated_annual_effective_reinvestment_bp":rate,
                            "coupon_and_principal_reinvestment_interest":r["stipulated_reinvestment_interest"],
                            "frozen_curve_model_return":r["frozen_curve_model_return"],
                            "closing_curve_model_return":r["closing_curve_model_return"]})
    return {"schema":"quantai-fixed-income-scenario-report-v1","input_canonical_sha256":content_sha256(payload),
            "scope":"stipulated model scenario only; no actual bond trade, verified yield curve, realized return or rights claim",
            "opening_curve_model":opening.document(),"closing_curve_model":closing.document() if closing else None,
            "opening_price":price_bond(bond,opening),"opening_rate_risk":rate_risk(bond,opening,bump_bp=payload["risk_bump_bp"],scenario_bp=payload["parallel_scenario_bp"]),
            "reinvestment_sensitivity":sensitivity,
            "holding_period_model":holding_period(bond,opening,end=payload["holding_end"],
                                                  annual_effective_reinvestment_bp=payload["annual_effective_reinvestment_bp"],closing=closing)}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    args=p.parse_args(argv)
    def unique(pairs):
        out={}
        for key,value in pairs:
            if key in out:
                raise ValueError("duplicate JSON field")
            out[key]=value
        return out
    def bad(_):
        raise ValueError("nonfinite input")
    try:
        if not args.input.is_file() or args.input.is_symlink() or args.input.stat().st_size>1024**2:
            raise ValueError("bounded local scenario file required")
        payload=json.loads(args.input.read_text(encoding="utf-8"),object_pairs_hook=unique,parse_constant=bad)
        print(json.dumps(audit(payload),indent=2,allow_nan=False))
    except (ValueError,TypeError,KeyError,ArithmeticError,OSError) as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
