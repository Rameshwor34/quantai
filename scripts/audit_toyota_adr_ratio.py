"""Isolated issuer/depositary facts and public central-bank reference labels."""
from __future__ import annotations

import json
import sys
from datetime import date, time
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.adr_ratio_documentary_review import (  # noqa: E402
    OrdinaryDividend,
    RatioChange,
    ReferenceFx,
    conditional_gross_entitlement,
    gross_reference_proxy,
    nominal_endpoints,
    split_reference_scenario,
)


def audit():
    d=date.fromisoformat
    change=RatioChange(F(5),2,10,d("2021-09-30"),d("2021-10-01"),d("2021-09-03"),d("2022-03-31"))
    interim=OrdinaryDividend(d("2021-09-30"),d("2021-11-04"),d("2021-11-25"),F(120),"pre_split")
    final=OrdinaryDividend(d("2022-03-31"),d("2022-05-11"),d("2022-05-27"),F(28),"post_split")
    a,b=(conditional_gross_entitlement(change,x) for x in (interim,final))
    post_annual=F(a["normalized_post_split_jpy_per_ordinary"])+F(b["normalized_post_split_jpy_per_ordinary"])
    gross=F(a["conditional_gross_jpy_per_ads"])+F(b["conditional_gross_jpy_per_ads"])
    assert post_annual==52 and post_annual*5==260 and gross==520
    assert Decimal("120")*2==Decimal(a["conditional_gross_jpy_per_ads"])
    assert Decimal("28")*10==Decimal(b["conditional_gross_jpy_per_ads"])
    # Thanksgiving domestic payment label has no same-day H.10 rate; no nearby substitution.
    missing=ReferenceFx(interim.effective,d("2021-11-29"),None)
    may=ReferenceFx(final.effective,d("2022-05-31"),F("127.1400"))
    x=gross_reference_proxy(F(a["conditional_gross_jpy_per_ads"]),interim.effective,missing)
    y=gross_reference_proxy(F(b["conditional_gross_jpy_per_ads"]),final.effective,may)
    scenario=split_reference_scenario(change,F(10000),F(2000),
                ReferenceFx(d("2021-09-30"),d("2021-10-04"),F("111.5000")),
                ReferenceFx(d("2021-10-01"),d("2021-10-04"),F("110.9700")))
    return {"scope":"actual_documentary_terms_and_conditional_reference_arithmetic_not_actual_ADS_cash_or_return",
            "hypothetical_ratio_bridge":change.bridge(1),"dividend_entitlements":[a,b],
            "normalized_annual_jpy_per_post_split_ordinary":str(post_annual),
            "conditional_annual_gross_jpy_per_continuously_held_ads":str(gross),
            "issuer_domestic_payment_reference_proxies":[x,y],"hypothetical_price_split_scenario":scenario,
            "nominal_clock_examples":[nominal_endpoints(d("2021-09-30"),known_tokyo_close=time(15)),
                                      nominal_endpoints(d("2021-10-01"),known_tokyo_close=time(15)),
                                      nominal_endpoints(d("2024-11-05"),known_tokyo_close=time(15,30))],
            "actual_net_usd_dividends":None,"actual_market_return":None}


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
