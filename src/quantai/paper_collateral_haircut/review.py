"""Exact direct FX/minor-unit collateral proxy, isolated pools, fail-closed unknowns."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.paper_borrow_evidence.review import study as borrow_study
from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import parse_fixture


def rational(v):
    return {"numerator":v.numerator,"denominator":v.denominator}


def key(r):
    return ("mark",r["symbol"],r["currency"]) if r["kind"]=="mark" else ("fx",r["local_currency"],r["base_currency"])


def observed_market(data,at):
    rows=[r for r in data["observations"] if clock(r["observed_at"])[0]<=at]
    seen={}
    latest={}
    tainted=set()
    counts=Counter()
    for r in rows:
        identity=r["id"]
        k=key(r)
        old=seen.get(identity)
        content={f:v for f,v in r.items() if f!="observed_at"}
        if old is not None:
            if old==content:
                counts["idempotent_market_redelivery"]+=1
            else:
                tainted.update((k,key(old)))
                counts["conflicting_market_identity"]+=1
            continue
        seen[identity]=content
        previous=latest.get(k)
        if previous is not None and clock(r["source_at"])[0]<=clock(previous["source_at"])[0]:
            tainted.add(k)
            counts["nonincreasing_source_mark_or_fx_unknown"]+=1
        else:
            latest[k]=r
            counts["explicit_market_observation"]+=1
    return rows,latest,tainted,counts


def lookup(k,at,latest,tainted,age):
    if k in tainted:
        return None,"conflicting_market_evidence"
    r=latest.get(k)
    if r is None:
        return None,"missing_market_evidence"
    if not 0<=at-clock(r["source_at"])[0]<=age*NS:
        return None,"stale_market_evidence"
    return r,None


def value_asset(data,a,borrow,at,latest,tainted):
    if clock(a["observed_at"])[0]>at:
        return None,None,"asset_allocation_not_yet_observed"
    if not a["eligible"]:
        return Fraction(0),0,"explicitly_ineligible_zero_credit"
    if a["kind"]=="borrow_posted_cash":
        ledger=borrow["conditional_generated_cash_ledger"]
        if ledger is None:
            return None,None,"borrow_posted_cash_scope_unknown"
        local=ledger["posted_collateral_cents"]
    elif a["kind"]=="cash_minor":
        local=a["units"]
    else:
        m,reason=lookup(("mark",a["mark_symbol"],a["currency"]),at,latest,tainted,data["max_mark_age_seconds"])
        if m is None:
            return None,None,"security_"+reason
        local=a["units"]*m["bid_minor_per_unit"]
    if a["currency"]=="USD":
        fx=Fraction(1)
    else:
        r,reason=lookup(("fx",a["currency"],"USD"),at,latest,tainted,data["max_fx_age_seconds"])
        if r is None:
            return None,None,"fx_"+reason
        fx=Fraction(r["bid_numerator"],r["bid_denominator"])
    # USD minor per local minor = USD major/local major * 100/10^digits.
    before=Fraction(local*100,10**data["currency_minor_digits"][a["currency"]])*fx
    if before>10**12:
        raise ValueError("generated collateral value exceeds supported bound")
    adjusted=before*Fraction(10000-a["haircut_bps"],10000)
    after=adjusted.numerator//adjusted.denominator
    if not 0<=after<=before:
        raise ArithmeticError("collateral haircut or floor arithmetic differs")
    return before,after,"valued_generated_eligible_asset"


def evaluate_window(data,w,borrow):
    at=clock(w["at"])[0]
    if clock(borrow["review_at"])[0]!=at or borrow["review_id"]!=w["borrow_review_id"]:
        raise ValueError("borrow-derived requirement must be exact matching review clock/identity")
    rows,latest,tainted,counts=observed_market(data,at)
    pools=[]
    for p in data["pools"]:
        requirement=(borrow["fictional_required_posted_collateral_cents"] if p["requirement_kind"]=="borrow_review"
                     else p["fixed_requirement_usd_cents"])
        entries=[]
        before=Fraction(0)
        known=0
        unknown=0
        for a in data["assets"]:
            if a["pool"]!=p["id"]:
                continue
            gross,credit,status=value_asset(data,a,borrow,at,latest,tainted)
            if credit is None:
                unknown+=1
            else:
                before+=gross
                known+=credit
            entries.append({"asset_kind":a["kind"],"currency":a["currency"],"haircut_bps":a["haircut_bps"],
                            "eligibility_status":status,"unhaircut_base_minor":None if gross is None else rational(gross),
                            "haircut_credit_usd_cents":credit})
        complete=w["pool_coverage"][p["id"]]=="complete_generated_scope" and unknown==0
        total=known if complete else None
        if requirement is None or total is None:
            state="unknown_missing_scope_mark_fx_or_requirement"
        else:
            state="fictional_isolated_requirement_shortfall" if total<requirement else "fictional_isolated_requirement_met_only"
        pools.append({"pool_id":p["id"],"required_usd_cents":requirement,"known_credit_lower_bound_usd_cents":known,
                      "known_unhaircut_base_minor":rational(before),"total_eligible_credit_usd_cents":total,
                      "unknown_asset_count":unknown,"coverage":w["pool_coverage"][p["id"]],
                      "isolated_shortfall_usd_cents":None if total is None or requirement is None else max(0,requirement-total),
                      "review_state":state,"asset_evidence":entries,
                      "borrow_review_state_separate":borrow["review_status"] if p["requirement_kind"]=="borrow_review" else None,
                      "actual_margin_or_buying_power_inferred":False})
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"borrow_review_commitment_sha256":sha(borrow),
            "observed_market_prefix_sha256":sha(rows),"market_outcome_counts":dict(sorted(counts.items())),
            "pools":pools,"pooled_collateral_or_cross_pool_offset_inferred":False,"actual_order_authorized":False}


def study(data,fixture_pin,borrow_data,borrow_pin):
    parse_fixture(data)
    if (hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin
            or data["borrow_fixture_file_sha256"]!=borrow_pin):
        raise ValueError("independent generated source pins differ")
    borrow=borrow_study(borrow_data,borrow_pin)
    if borrow["receipt_sha256"]!=data["borrow_receipt_sha256"]:
        raise ValueError("independently recomputed borrow receipt differs")
    by={w["review_id"]:w for w in borrow["windows"]}
    windows=[]
    for w in data["reviews"]:
        if w["borrow_review_id"] not in by:
            raise ValueError("missing exact borrow review")
        windows.append(evaluate_window(data,w,by[w["borrow_review_id"]]))
    body={"schema":"quantai.generated-collateral-haircut.receipt.v1","scope":"generated isolated collateral valuation; no real margin or asset transfer",
          "fixture_file_sha256":fixture_pin,"borrow_fixture_file_sha256":borrow_pin,"borrow_receipt_sha256":borrow["receipt_sha256"],
          "windows":windows,"fx_conversion_performed":False,"cross_pool_offset_inferred":False,
          "restricted_short_proceeds_or_free_cash_used_as_posted_collateral":False,
          "actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
