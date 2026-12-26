"""Observe generated supplied claims; never generate a short sale, return or cover."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import parse_fixture


def economic(r):
    return {k:v for k,v in r.items() if k!="observed_at"}


def evaluate(data,w):
    at=clock(w["at"])[0]
    rows=[r for r in data["events"] if clock(r["observed_at"])[0]<=at]
    seen={}
    conflicts=set()
    counts=Counter()
    for r in rows:
        key=r["id"]
        if key in seen:
            if economic(r)==economic(seen[key]):
                counts["idempotent_claim_redelivery"]+=1
            else:
                conflicts.add(key)
                counts["conflicting_claim_identity"]+=1
        else:
            seen[key]=r
    locates={}
    loans={}
    mark=None
    free=data["opening_free_cents"]
    collateral=data["opening_posted_collateral_cents"]
    restricted=0
    short_gross=cover_gross=claim_fees=borrow_fees=0
    unknown=bool(conflicts)
    for key,r in seen.items():
        if key in conflicts:
            continue
        kind=r["kind"]
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        if kind=="locate":
            locates[key]={"units":r["units"],"used":0,"source":source,"observed":observed,
                          "expiry":clock(r["expires_at"])[0]}
            counts["explicit_locate_not_borrow"]+=1
            continue
        if kind=="borrow":
            loc=locates.get(r["locate_id"])
            if (loc is None or source<loc["source"] or loc["observed"]>=observed
                    or observed>=loc["expiry"] or source>=loc["expiry"] or loc["used"]+r["units"]>loc["units"]):
                counts["borrow_without_valid_prior_locate_or_capacity_unknown"]+=1
                unknown=True
                continue
            loc["used"]+=r["units"]
            loans[key]={"borrowed":r["units"],"returned":0,"short":0,"sold":0,"covered":0,"recall":0,
                        "source":source,"observed":observed,"last_source":source}
            counts["explicit_borrow_observed"]+=1
            continue
        if kind=="mark":
            if mark is not None and source<=mark["source"]:
                counts["regressed_mark_unknown"]+=1
                mark=None
                unknown=True
                continue
            mark={"source":source,"ask":r["ask_cents"]}
            counts["explicit_mark_observed"]+=1
            continue
        loan=loans.get(r["loan_id"])
        if loan is None or source<loan["source"] or observed<=loan["observed"]:
            counts["claim_without_prior_explicit_loan_unknown"]+=1
            unknown=True
            continue
        # Recall may arrive delayed; retain it as evidence rather than
        # retrospectively approving/failing earlier as-of reviews.
        if kind!="recall" and source<loan["last_source"]:
            counts["regressed_loan_claim_unknown"]+=1
            unknown=True
            continue
        outstanding=loan["borrowed"]-loan["returned"]
        unused=outstanding-loan["short"]
        n=r.get("units",0)
        if kind=="recall":
            if n>outstanding or n<=loan["recall"]:
                counts["recall_scope_unknown"]+=1
                unknown=True
                continue
            loan["recall"]=n
            counts["explicit_recall_no_automatic_cover_or_return"]+=1
        elif kind=="short_claim":
            if n>unused or loan["recall"]:
                counts["short_claim_exceeds_borrow_or_recalled_unknown"]+=1
                unknown=True
                continue
            if r["fee_cents"]>free:
                counts["short_claim_fee_cash_unknown"]+=1
                unknown=True
                continue
            loan["short"]+=n
            loan["sold"]+=n
            gross=n*r["price_cents"]
            short_gross+=gross
            restricted+=gross
            claim_fees+=r["fee_cents"]
            free-=r["fee_cents"]
            counts["supplied_short_claim_observed_only"]+=1
        elif kind=="cover_claim":
            if n>loan["short"] or n*r["price_cents"]+r["fee_cents"]>free:
                counts["cover_claim_exceeds_short_or_free_cash_unknown"]+=1
                unknown=True
                continue
            loan["short"]-=n
            loan["covered"]+=n
            gross=n*r["price_cents"]
            cover_gross+=gross
            claim_fees+=r["fee_cents"]
            free-=gross+r["fee_cents"]
            counts["supplied_cover_claim_observed_only"]+=1
        elif kind=="return":
            if n>unused:
                counts["return_exceeds_unused_borrow_unknown"]+=1
                unknown=True
                continue
            loan["returned"]+=n
            loan["recall"]=max(0,loan["recall"]-n)
            counts["explicit_loan_return_observed"]+=1
        else:
            if r["fee_cents"]>free:
                counts["borrow_fee_cash_unknown"]+=1
                unknown=True
                continue
            borrow_fees+=r["fee_cents"]
            free-=r["fee_cents"]
            counts["explicit_borrow_fee_debit_observed"]+=1
        loan["last_source"]=max(loan["last_source"],source)
        if (not 0<=loan["short"]<=loan["borrowed"]-loan["returned"]
                or loan["short"]!=loan["sold"]-loan["covered"]):
            raise ArithmeticError("loan/short unit conservation differs")
    issued=sum(v["units"] for v in locates.values())
    borrowed=sum(v["borrowed"] for v in loans.values())
    returned=sum(v["returned"] for v in loans.values())
    short=sum(v["short"] for v in loans.values())
    unused=borrowed-returned-short
    recall=sum(v["recall"] for v in loans.values())
    active_locate=sum(v["units"]-v["used"] for v in locates.values() if at<v["expiry"])
    expired_unconsumed=sum(v["units"]-v["used"] for v in locates.values() if at>=v["expiry"])
    if (issued!=borrowed+active_locate+expired_unconsumed or unused<0
            or free+collateral+restricted!=data["opening_free_cents"]+collateral+short_gross-cover_gross-claim_fees-borrow_fees):
        raise ArithmeticError("generated locate/borrow/cash conservation differs")
    coverage=w["claim_coverage"]==w["borrow_fee_coverage"]=="complete_generated_scope"
    complete=coverage and not unknown
    fresh=mark is not None and 0<=at-mark["source"]<=data["max_mark_age_seconds"]*NS
    liability=(short*mark["ask"] if short and fresh and complete else 0 if short==0 and complete else None)
    required=None if liability is None else (liability*data["fictional_collateral_ratio_bps"]+9999)//10000
    ratio_state=("unknown_incomplete_or_stale_mark" if required is None else
                 "fictional_posted_collateral_shortfall" if collateral<required else "fictional_threshold_met_only")
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"observed_prefix_sha256":sha(rows),
            "coverage":{"claims":w["claim_coverage"],"borrow_fee":w["borrow_fee_coverage"]},"outcome_counts":dict(sorted(counts.items())),
            "locate_units_issued":issued,"locate_units_consumed_by_explicit_borrow":borrowed,
            "unconsumed_unexpired_locate_units":active_locate,"unconsumed_expired_locate_units":expired_unconsumed,
            "observed_borrowed_units":borrowed,"observed_returned_units":returned,"observed_short_units":short,
            "supplied_short_claim_units":sum(v["sold"] for v in loans.values()),
            "supplied_cover_claim_units":sum(v["covered"] for v in loans.values()),
            "unused_borrowed_units":unused,"recalled_outstanding_units":recall,
            "explicit_borrow_fee_debit_cents":borrow_fees,"supplied_claim_fee_debit_cents":claim_fees,
            "free_cash_diagnostic_cents":free,"restricted_short_proceeds_diagnostic_cents":restricted,
            "posted_collateral_diagnostic_cents":collateral,"mark_fresh":fresh,"short_liability_proxy_cents":liability,
            "fictional_required_posted_collateral_cents":required,"fictional_collateral_state":ratio_state,
            "review_status":"withheld_unknown_recall_or_collateral" if (not complete or recall or required is None or collateral<required)
                             else "generated_evidence_review_only",
            "conditional_generated_cash_ledger":None if not complete else {"free_cash_cents":free,
                       "restricted_short_proceeds_cents":restricted,"posted_collateral_cents":collateral,"total_cash_cents":free+restricted+collateral},
            "exact_locate_loan_cash_conservation":True,"actual_margin_or_buying_power_inferred":False,
            "total_cash_is_not_equity_nav":True,"actual_order_authorized":False}


def study(data,fixture_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated claim fixture differs")
    body={"schema":"quantai.generated-borrow-evidence.receipt.v1","scope":"generated supplied claims only; unsupported by native long-only engine",
          "fixture_file_sha256":fixture_pin,"fictional_collateral_ratio_bps":data["fictional_collateral_ratio_bps"],
          "windows":[evaluate(data,w) for w in data["reviews"]],"restricted_proceeds_release_inferred":False,
          "borrow_rate_or_fee_accrual_inferred":False,"actual_margin_or_buying_power_inferred":False,
          "actual_account_access":False,"actual_execution_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
