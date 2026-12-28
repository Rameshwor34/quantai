"""Exact pinned private public-Treasury FRN auction receipts; output derived comparisons only."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from quantai.research.treasury_frn_review import (  # noqa: E402
    BillAuction,
    accrued_interest,
    active_bill,
    effective_schedule,
    payments,
    preceding_business_days,
    projected_price,
)

FRN_SHA="2ae6900b59be241239152779f4d172a6f75b5f7b0985c8d753f7a6b466b8af30"
BILLS_SHA="afef22bfc5ee5c9661e15bb9e72f2e447092b5e0097c5c8c7e7b8c43df561517"
EXPECTED_BILLS=frozenset(date.fromisoformat(s) for s in (
    "2024-10-15","2024-10-21","2024-10-28","2024-11-04","2024-11-12","2024-11-18",
    "2024-11-25","2024-12-02","2024-12-09","2024-12-16","2024-12-23","2024-12-30"))
HOLIDAYS=frozenset(date.fromisoformat(s) for s in ("2024-11-11","2024-11-28","2024-12-25"))
# Independently displayed auction result PDF values; no raw PDF or API response committed.
PDF_FACTS={
    "2024-10-31":("2024-10-29","2024-10-21","4.510","0.205","0.205","100.000000","0"),
    "2024-11-29":("2024-11-26","2024-11-18","4.420","0.205","0.170","100.061766","0.378098425"),
    "2024-12-27":("2024-12-24","2024-12-16","4.250","0.205","0.140","100.112855","0.734046998"),
}


def pinned(path,n,sha,count):
    with path.open("rb") as f:
        raw=f.read(n+1)
    if len(raw)!=n or hashlib.sha256(raw).hexdigest()!=sha:
        raise ValueError("private source hash/size mismatch")
    obj=json.loads(raw)
    if obj["meta"]["total-count"]!=count or len(obj["data"])!=count or obj["meta"]["total-pages"]!=1:
        raise ValueError("bounded full filtered cohort required")
    return obj["data"]


def audit(frn_path,bill_path):
    frn=pinned(frn_path,22047,FRN_SHA,3)
    bill_rows=pinned(bill_path,4637,BILLS_SHA,12)
    bills=[]
    for row in bill_rows:
        assert row["security_type"]=="Bill" and row["security_term"]=="13-Week"
        b=BillAuction(*(date.fromisoformat(row[k]) for k in ("auction_date","issue_date","maturity_date")),
                      F(row["high_discnt_rate"]))
        bills.append(b)
    bills=tuple(bills)
    settlements=tuple(date.fromisoformat(r["issue_date"]) for r in frn)
    nominal=effective_schedule(bills,EXPECTED_BILLS,(),HOLIDAYS)
    schedule=effective_schedule(bills,EXPECTED_BILLS,settlements,HOLIDAYS)
    dated=date(2024,10,31)
    maturity=date(2026,10,31)
    spread=F("0.205")
    results=[]
    oracle_checks=0
    schedule_checks=0
    # Independently enumerated intervals using published auction and settlement dates:
    # Nov1–4, Nov5–12, Nov13–18, Nov19–28 (first reopening), then Nov29 remains old;
    # the Nov25 fixing runs Nov30–Dec2, followed by full weekly intervals.
    groups={
        "2024-10-31":{},
        "2024-11-29":{"2024-10-21":1,"2024-10-28":4,"2024-11-04":8,"2024-11-12":6,"2024-11-18":10},
        "2024-12-27":{"2024-10-21":1,"2024-10-28":4,"2024-11-04":8,"2024-11-12":6,"2024-11-18":11,
                      "2024-11-25":3,"2024-12-02":7,"2024-12-09":7,"2024-12-16":10},
    }
    with localcontext() as ctx:
        ctx.prec=60
        idxs={}
        for b in bills:
            n=(b.maturity-b.issue).days
            base=Decimal(b.discount_percent.numerator)/b.discount_percent.denominator
            value=(base/(1-base*n/36000)).quantize(Decimal(".000000001"),rounding=ROUND_HALF_UP)
            assert F(value)==b.index_percent()
            idxs[b.auction]=value
            oracle_checks+=1
    for r,settlement in zip(frn,settlements,strict=True):
        assert (r["cusip"],r["security_type"],r["original_security_term"],r["floating_rate"],r["int_payment_frequency"],
                r["inflation_index_security"],r["callable"])==("91282CLT6","Note","2-Year","Yes","Quarterly","No","No")
        assert r["dated_date"]==dated.isoformat() and r["maturity_date"]==maturity.isoformat()
        assert r["first_int_payment_date"]=="2025-01-31"
        assert r["reopening"]==("No" if settlement==dated else "Yes")
        assert r["security_term"]=={"2024-10-31":"2-Year","2024-11-29":"1-Year 11-Month","2024-12-27":"1-Year 10-Month"}[r["issue_date"]]
        if settlement!=dated:
            assert r["original_issue_date"]==dated.isoformat()
        raw_accrued=F(0) if r["accrued_int_per100"]=="null" else F(r["accrued_int_per100"])
        pdf=PDF_FACTS[r["issue_date"]]
        assert (r["auction_date"],r["frn_index_determination_date"])==pdf[:2]
        assert (F(r["frn_index_determination_rate"]),F(r["spread"]),F(r["high_discnt_margin"]),
                F(r["price_per100"]),raw_accrued)==tuple(map(F,pdf[2:]))
        index_bill=active_bill(schedule,settlement)
        assert index_bill.auction.isoformat()==r["frn_index_determination_date"]
        assert index_bill.discount_percent==F(r["frn_index_determination_rate"])
        index=index_bill.index_percent()
        assert F(r["spread"])==spread
        ai=accrued_interest(schedule,dated,settlement,spread)
        no_lock=accrued_interest(nominal,dated,settlement,spread)
        price=projected_price(dated=dated,maturity=maturity,settlement=settlement,index_percent=index,
                              spread_percent=spread,discount_margin_percent=F(r["high_discnt_margin"]),accrued_per100=ai)
        assert ai==raw_accrued and price["clean_per100"]==F(r["price_per100"])
        # Separate manually enumerated day/auction groups, then an independent Decimal oracle.
        chosen=Counter(active_bill(schedule,dated+timedelta(days=i)).auction.isoformat()
                       for i in range((settlement-dated).days))
        assert dict(chosen)==groups[r["issue_date"]]
        schedule_checks+=1
        with localcontext() as ctx:
            ctx.prec=60
            def dec(v):
                return Decimal(v.numerator)/v.denominator
            def q(v,places):
                return v.quantize(Decimal(10)**(-places),rounding=ROUND_HALF_UP)
            independent_ai=sum((n*q(max(idxs[date.fromisoformat(a)]+dec(spread),0)/360,9)
                                for a,n in groups[r["issue_date"]].items()),Decimal(0))
            assert F(independent_ai)==ai
            oracle_checks+=1
            rate=idxs[index_bill.auction]
            daily=q(max(rate+dec(spread),0)/360,9)
            margin=Decimal(r["high_discnt_margin"])
            prod=Decimal(1)
            dirty=Decimal(0)
            pay=payments(dated,maturity)
            for j,(a,b) in enumerate(zip((settlement,*pay[:-1]),pay,strict=True)):
                n=(b-a).days
                prod*=q(1+(rate+margin)*n/36000,9)
                dirty+=(daily*n+(100 if j==7 else 0)+(dec(ai) if j==0 else 0))/prod
            assert F(q(dirty-dec(ai),6))==price["clean_per100"]
            oracle_checks+=1
        results.append({"settlement":settlement.isoformat(),"index_determination":index_bill.auction.isoformat(),
                        "lockout_start":preceding_business_days(settlement,HOLIDAYS)[0].isoformat(),
                        "index_percent":str(index),"accrued_days":(settlement-dated).days,
                        "no_lockout_accrued_difference":str(no_lock-ai),
                        **{k:str(v) if type(v) is F else v for k,v in price.items()}})
    return {"scope":"actual_documented_FRN_auction_terms_and_projected_invoice_arithmetic",
            "results":results,"bill_auction_rows":len(bills),"shortened_90_day_bill_count":
                sum((b.maturity-b.issue).days==90 for b in bills),
            "distinct_independent_decimal_checks":oracle_checks,"manual_accrual_group_checks":schedule_checks,
            "actual_buyer_cashflows_or_return":None}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("private_frn",type=Path)
    p.add_argument("private_bills",type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.private_frn,a.private_bills),sort_keys=True,indent=2))
