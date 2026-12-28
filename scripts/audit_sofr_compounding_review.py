"""Pinned private SOFR and SOFRAI retrospective check; only aggregates are emitted."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research import nyfed_funding_reference as fed  # noqa: E402
from quantai.research.sofr_compounding_review import (  # noqa: E402
    compound_reference,
    expected_business_dates,
    index_ratio_bounds,
    rounded_half_up,
)

RATE_SHA="5967e45f64ecbc15bc1e90c6fa429a177991bc5e6c1be463b2a5b794db220f60"
INDEX_SHA="93cdb97f6ee15550fa04cb8da3b8b6c2bc08e2999ad4a0c413fd29696a0abae7"
START,END=date(2023,12,20),date(2024,7,10)
HOLIDAYS=frozenset(date.fromisoformat(x) for x in (
    "2023-12-25","2024-01-01","2024-01-15","2024-02-19","2024-03-29",
    "2024-05-27","2024-06-19","2024-07-04"))
CAPTURE=datetime(2026,12,28,2,37,8,tzinfo=UTC)


def pinned(path,n,sha):
    with path.open("rb") as f:
        b=f.read(n+1)
    if len(b)!=n or hashlib.sha256(b).hexdigest()!=sha:
        raise ValueError("private source byte count or hash mismatch")
    return b


def parse_index(raw):
    obj=fed.decode(raw)
    if set(obj)!={"refRates"} or type(obj["refRates"]) is not list or len(obj["refRates"])!=12:
        raise ValueError("bounded SOFRAI source row count")
    result={}
    last=None
    for r in obj["refRates"]:
        if set(r)!={"effectiveDate","type","average30day","average90day","average180day","index","revisionIndicator"}:
            raise ValueError("exact SOFRAI source fields")
        day=date.fromisoformat(r["effectiveDate"])
        if r["type"]!="SOFRAI" or r["revisionIndicator"]!="" or (last is not None and day>=last):
            raise ValueError("explicit SOFRAI identity, no flagged revision and descending labels")
        for k,places in (("average30day",5),("average90day",5),("average180day",5),("index",8)):
            v=r[k]
            if type(v) is not Decimal or not v.is_finite() or v.as_tuple().exponent!=-places:
                raise ValueError("unexpected native display precision")
        result[day]=r
        last=day
    return result


def audit(rate_path,index_path):
    rows=fed.parse(pinned(rate_path,29274,RATE_SHA),"SOFR",138,CAPTURE)
    if any(not fed.clean(x) for x in rows.values()):
        raise ValueError("flagged or missing input fixing")
    rates={d:v.bp for d,v in rows.items()}
    business=expected_business_dates(START,END,HOLIDAYS)
    index=parse_index(pinned(index_path,2118,INDEX_SHA))
    assert set(index)=={d for d in business if d>=date(2024,6,24)}
    errors=[]
    mismatches=0
    naive_gaps=[]
    clipped=0
    oracle_checks=0
    with localcontext() as ctx:
        ctx.prec=70
        for end,r in sorted(index.items()):
            for days in (30,90,180):
                start=end-timedelta(days=days)
                v=compound_reference(rates,business,start,end)
                expected=Fraction(r[f"average{days}day"])
                error=rounded_half_up(v["annualized_percent"],5)-expected
                errors.append(error)
                mismatches+=error!=0
                naive_gaps.append(v["incorrect_calendar_day_compound_annualized_percent"]-v["annualized_percent"])
                clipped+=v["segments"][0][0]!=start
                # Independent day-by-day grouping and Decimal arithmetic oracle.
                groups={}
                cur=start
                while cur<end:
                    prev=cur
                    while prev not in business:
                        prev-=timedelta(days=1)
                    groups[prev]=groups.get(prev,0)+1
                    cur+=timedelta(days=1)
                factor=Decimal(1)
                for day,n in sorted(groups.items()):
                    factor*=1+Decimal(rates[day])*n/Decimal(3600000)
                annual=(factor-1)*Decimal(36000)/days
                assert Fraction(annual.quantize(Decimal(".00001"),rounding=ROUND_HALF_UP))==rounded_half_up(v["annualized_percent"],5)
                oracle_checks+=1
    bounds_ok=0
    index_errors=[]
    for a,b in zip(sorted(index),sorted(index)[1:]):
        v=compound_reference(rates,business,a,b)
        bounds=index_ratio_bounds(Fraction(index[a]["index"]),Fraction(index[b]["index"]),(b-a).days)
        bounds_ok+=bounds["lower_factor"]<=v["factor"]<=bounds["upper_factor"]
        index_errors.append(abs(bounds["display_ratio"]-v["factor"]))
    # Only aggregate results; no date-level rate rows or full receipt.
    return {"daily_fixing_labels":len(rates),"index_labels":len(index),"validated_closed_weekdays":len(HOLIDAYS),
            "rolling_average_checks":len(errors),"rounded_average_matches":len(errors)-mismatches,
            "max_abs_rounded_average_difference_percent":str(max(map(abs,errors))),
            "first_nonbusiness_partial_segments":clipped,"calendar_day_compounding_not_equivalent_count":sum(x!=0 for x in naive_gaps),
            "max_abs_wrong_calendar_compounding_difference_percent":str(float(max(map(abs,naive_gaps)))),
            "independent_decimal_rounding_checks":oracle_checks,
            "adjacent_index_ratio_intervals":len(index_errors),"daily_product_inside_display_bounds":bounds_ok,
            "max_abs_display_ratio_factor_difference":str(float(max(index_errors))),
            "actual_historical_receipt":None,"actual_executable_financing":None}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("private_sofr",type=Path)
    p.add_argument("private_sofrai",type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.private_sofr,a.private_sofrai),sort_keys=True,indent=2))
