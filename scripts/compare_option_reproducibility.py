"""Independently compare the fixed synthetic option-chain reports across runtimes."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import mpmath as mp

FIXTURE_SHA256="88dce56a5974888a3a02a4cc6c7fd8dab74d38bdd88a88d8528f833e8312d35c"
ALLOWED={"annual_implied_volatility","implied_total_variance"}
# Diagnostic numerical thresholds; no rounding of actual output or market claim.
IV_DELTA=1e-12
PRICE_TOL=1e-10


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_json(path,expected):
    raw=path.read_bytes()
    if sha(raw)!=expected:
        raise ValueError("input receipt pin mismatch")
    return json.loads(raw)


def verify_report(envelope):
    report=envelope["synthetic_report"]
    pin=sha(json.dumps(report,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii"))
    if envelope["fixture_sha256"]!=FIXTURE_SHA256 or envelope["native_report_sha256"]!=pin:
        raise ValueError("synthetic report or fixture pin mismatch")
    return report


def differences(left,right,path=()):
    if type(left) is not type(right):
        raise ValueError(f"result type discrepancy at {path}")
    if isinstance(left,dict):
        if left.keys()!=right.keys():
            raise ValueError(f"result keys discrepancy at {path}")
        return [row for key in sorted(left) for row in differences(left[key],right[key],(*path,key))]
    if isinstance(left,list):
        if len(left)!=len(right):
            raise ValueError(f"result length discrepancy at {path}")
        return [row for i,(a,b) in enumerate(zip(left,right,strict=True)) for row in differences(a,b,(*path,i))]
    if left==right and (type(left) is not float or left.hex()==right.hex()):
        return []
    if (len(path)!=3 or path[0]!="fitted_points" or not isinstance(path[1],int) or path[2] not in ALLOWED
            or type(left) is not float or abs(left-right)>IV_DELTA):
        raise ValueError(f"non-admitted exact result discrepancy at {path}")
    return [{"field":".".join(map(str,path)),"local":left,"hosted":right,"absolute_difference":abs(left-right)}]


def independent_economics(report,fixture):
    if report["status"]!="conditional_finite_grid_feasible" or report["withheld_quotes"]:
        raise ValueError("expected this exact feasible synthetic grid")
    points=report["fitted_points"]
    grid=fixture["forward_moneyness"]
    maturities=fixture["maturities"]
    if len(points)!=len(grid)*len(maturities):
        raise ValueError("grid coverage discrepancy")
    with mp.workdps(80):
        residual=mp.mpf(0)
        price_errors=[]
        var_errors=[]
        offsets=[]
        native_field_errors=[]
        curves=[]
        for j,maturity in enumerate(maturities):
            years=mp.mpf((date.fromisoformat(maturity["expiry"])-date.fromisoformat(fixture["as_of"])).days)/365
            unit=mp.mpf(maturity["stipulated_forward"])*mp.mpf(maturity["stipulated_discount_factor"])
            calls=[]
            for i,(moneyness,quote) in enumerate(zip(grid,maturity["call_quotes"],strict=True)):
                p=points[j*len(grid)+i]
                if p["expiry"]!=maturity["expiry"] or p["forward_moneyness"]!=moneyness:
                    raise ValueError("point identity discrepancy")
                k=mp.mpf(moneyness)
                c=mp.mpf(p["normalized_feasible_call"])
                low=mp.mpf(quote["bid"])/unit
                high=mp.mpf(quote["ask"])/unit
                if p["native_bid"]!=quote["bid"] or p["native_ask"]!=quote["ask"]:
                    raise ValueError("reported native quote differs from fixed fixture")
                for field,value in (
                    ("normalized_bid",low),("normalized_ask",high),
                    ("normalized_midpoint",(low+high)/2),("normalized_midpoint_adjustment",c-(low+high)/2),
                    ("model_call_native",c*unit),("modeled_strike",k*mp.mpf(maturity["stipulated_forward"])),
                    ("stipulated_discounted_forward",unit),
                ):
                    native_field_errors.append(abs(mp.mpf(p[field])-value))
                residual=max(residual,low-c,c-high,1-k-c,c-1,-c)
                offsets.append(abs(c-(low+high)/2))
                iv=mp.mpf(p["annual_implied_volatility"])
                if iv<=0:
                    raise ValueError("nonpositive implied volatility")
                # Independent 80-digit erfc CDF, not the model's native float cdf.
                width=iv*mp.sqrt(years)
                d1=-mp.log(k)/width+width/2
                def cdf(x):
                    return mp.erfc(-x/mp.sqrt(2))/2
                reproduced=cdf(d1)-k*cdf(d1-width)
                price_errors.append(abs(reproduced-c))
                var_errors.append(abs(iv*iv*years-mp.mpf(p["implied_total_variance"])))
                calls.append(c)
            slopes=[(b-a)/(mp.mpf(k2)-mp.mpf(k1))
                    for a,b,k1,k2 in zip([mp.mpf(1),*calls[:-1]],calls,[0,*grid[:-1]],grid,strict=True)]
            residual=max(residual,*(max(s,-1-s) for s in slopes),*
                         (a-b for a,b in zip(slopes[:-1],slopes[1:],strict=True)))
            if curves:
                residual=max(residual,*(a-b for a,b in zip(curves[-1],calls,strict=True)))
            curves.append(calls)
        objective=mp.fsum(offsets)
        obj_error=abs(objective-mp.mpf(report["sum_absolute_normalized_midpoint_adjustments"]))
        if max(residual,max(price_errors),max(var_errors),max(native_field_errors),obj_error)>PRICE_TOL:
            raise ValueError("independent high-precision economic residual exceeds diagnostic tolerance")
        return {"point_count":len(points),"decimal_digits":80,"mpmath_version":mp.__version__,
                "max_grid_constraint_residual":float(residual),"max_iv_price_reproduction_error":float(max(price_errors)),
                "max_total_variance_reproduction_error":float(max(var_errors)),
                "max_source_and_scaled_price_field_error":float(max(native_field_errors)),
                "sum_absolute_midpoint_adjustments":float(objective),"objective_reproduction_error":float(obj_error)}


def compare(local,hosted_receipt,fixture):
    hosted=hosted_receipt["fixed_public_option_chain_diagnostic"]
    local_report,hosted_report=verify_report(local),verify_report(hosted)
    rows=differences(local_report,hosted_report)
    left=independent_economics(local_report,fixture)
    right=independent_economics(hosted_report,fixture)
    return {"schema":"quantai-fixed-option-cross-runtime-v1","fixture_sha256":FIXTURE_SHA256,
            "local_native_report_sha256":local["native_report_sha256"],"hosted_native_report_sha256":hosted["native_report_sha256"],
            "exact_native_bytes_match":local["native_report_sha256"]==hosted["native_report_sha256"],
            "differences":rows,"max_absolute_difference":max((x["absolute_difference"] for x in rows),default=0),
            "diagnostic_iv_variance_delta_limit":IV_DELTA,"independent_price_residual_limit":PRICE_TOL,
            "local_economics":left,"hosted_economics":right,
            "scope":"Fixed stipulated six-point synthetic fixture only. No prices or constraint decisions differed; only listed numerical IV/variance diagnostics may vary within declared limits. This is not market validation, cross-host byte identity, a general economic materiality threshold, or a claim that the floating-point implementation cause was identified."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--local",type=Path,required=True)
    p.add_argument("--local-sha256",required=True)
    p.add_argument("--hosted",type=Path,required=True)
    p.add_argument("--hosted-sha256",required=True)
    p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=compare(pinned_json(a.local,a.local_sha256),pinned_json(a.hosted,a.hosted_sha256),pinned_json(a.fixture,FIXTURE_SHA256))
    result.update(local_receipt_sha256=a.local_sha256,hosted_receipt_sha256=a.hosted_sha256)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
