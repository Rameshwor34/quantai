"""Explicit full reversal/rebook of supplied synthetic settlement evidence only."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper_cash_funding_review.review import study as funding_study
from quantai.paper_settlement_boundary.review import obligations
from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.paper_tiered_fee_parity.review import study as fee_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_fixture


def economic(r):
    return {k:v for k,v in r.items() if k!="observed_at"}


def original_claims(settle_data,fee,original):
    obligations_by=obligations(settle_data,fee)
    at=clock(original["review_at"])[0]
    seen={}
    completed={}
    for row in settle_data["settlement_observations"]:
        if clock(row["observed_at"])[0]>at:
            continue
        content=economic(row)
        if row["id"] in seen:
            if seen[row["id"]]!=content:
                raise ValueError("original source has conflicting identity")
            continue
        seen[row["id"]]=content
        if row["status"]=="failed":
            continue
        f=obligations_by[row["fill_ordinal"]]
        if (row["fill_ordinal"] in completed or row["symbol"]!=f["symbol"] or row["side"]!=f["side"]
                or row["units"]!=f["units"] or row["cash_delta_cents"]!=f["cash_delta_cents"]):
            raise ValueError("original explicit settlement identity or arithmetic differs")
        completed[row["fill_ordinal"]]=row
    if (set(completed)!=set(obligations_by) or original["matched_settlement_count"]!=len(completed)
            or original["pending_obligation_count"]!=0 or original["conditional_generated_settled_ledger"] is None):
        raise ValueError("full independently reconciled original settlement scope required")
    ledger=original["conditional_generated_settled_ledger"]
    units=Counter({k:0 for k in ledger["units"]})
    for r in completed.values():
        units[r["symbol"]]+=r["units"] if r["side"]=="buy" else -r["units"]
    if (dict(units)!=ledger["units"] or fee["native_summary"]["initial_cash_cents"]
            +sum(r["cash_delta_cents"] for r in completed.values())!=ledger["cash_cents"]):
        raise ArithmeticError("original explicit transfer cash/units differ from full ledger")
    return {r["id"]:{"fill_ordinal":n,"symbol":r["symbol"],"cash_delta_cents":r["cash_delta_cents"],
                     "signed_units_delta":r["units"] if r["side"]=="buy" else -r["units"]}
            for n,r in completed.items()}


def evaluate_window(data,w,original,funding,claims):
    at=clock(w["at"])[0]
    rows=[r for r in data["correction_observations"] if clock(r["observed_at"])[0]<=at]
    seen={}
    tainted=set()
    status={k:"original_settled" for k in claims}
    reversed_by={}
    counts=Counter()
    original_cash=original["conditional_generated_settled_ledger"]["cash_cents"]
    original_units=original["conditional_generated_settled_ledger"]["units"]
    cash=original_cash
    units=Counter(original_units)
    cash_delta=0
    unit_delta=Counter()
    for r in rows:
        k=r["original_settlement_id"]
        old=seen.get(r["id"])
        content=economic(r)
        if old is not None:
            if old==content:
                counts["idempotent_correction_redelivery"]+=1
            else:
                tainted.update((k,old["original_settlement_id"]))
                counts["conflicting_correction_identity_unknown"]+=1
            continue
        seen[r["id"]]=content
        f=claims.get(k)
        if f is None or k in tainted or (r["fill_ordinal"],r["symbol"])!=(f["fill_ordinal"],f["symbol"]):
            tainted.add(k)
            counts["unmatched_original_identity_unknown"]+=1
            continue
        kind=r["kind"]
        if kind=="unsupported_notice":
            tainted.add(k)
            counts["unsupported_notice_no_inferred_effect"]+=1
            continue
        multiplier=-1 if kind=="reverse" else 1
        if (r["cash_delta_cents"]!=multiplier*f["cash_delta_cents"]
                or r["signed_units_delta"]!=multiplier*f["signed_units_delta"]):
            tainted.add(k)
            counts["explicit_full_delta_mismatch_unknown"]+=1
            continue
        if kind=="reverse":
            if status[k]!="original_settled":
                tainted.add(k)
                counts["unsupported_repeat_reversal_unknown"]+=1
                continue
        else:
            reversal=reversed_by.get(k)
            if (status[k]!="reversed_pending" or reversal is None or r["reversal_id"]!=reversal["id"]
                    or clock(r["source_at"])[0]<=clock(reversal["source_at"])[0]
                    or clock(r["observed_at"])[0]<=clock(reversal["observed_at"])[0]):
                tainted.add(k)
                counts["rebook_without_prior_exact_reversal_unknown"]+=1
                continue
        if cash+r["cash_delta_cents"]<0 or units[f["symbol"]]+r["signed_units_delta"]<0:
            tainted.add(k)
            counts["explicit_correction_cash_or_units_infeasible_unknown"]+=1
            continue
        cash+=r["cash_delta_cents"]
        cash_delta+=r["cash_delta_cents"]
        units[f["symbol"]]+=r["signed_units_delta"]
        unit_delta[f["symbol"]]+=r["signed_units_delta"]
        if kind=="reverse":
            status[k]="reversed_pending"
            reversed_by[k]=r
            counts["explicit_full_reversal_observed"]+=1
        else:
            status[k]="explicitly_rebooked"
            counts["explicit_full_rebook_observed"]+=1
    pending={k:claims[k] for k,v in status.items() if v=="reversed_pending"}
    payable=sum(-v["cash_delta_cents"] for v in pending.values() if v["cash_delta_cents"]<0)
    receivable=sum(v["cash_delta_cents"] for v in pending.values() if v["cash_delta_cents"]>0)
    pending_units=Counter()
    for f in pending.values():
        pending_units[f["symbol"]]+=f["signed_units_delta"]
    if (cash!=original_cash+cash_delta or cash-payable+receivable!=original["trade_economic_cash_cents"]
            or any(units[k]!=original_units[k]+unit_delta[k] or units[k]+pending_units[k]!=original["trade_economic_units"][k]
                   for k in original_units)):
        raise ArithmeticError("explicit revision settlement/economic conservation differs")
    complete=w["correction_coverage"]=="complete_generated_scope" and not tainted
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"correction_coverage":w["correction_coverage"],
            "observed_correction_prefix_sha256":sha(rows),"observed_correction_rows":len(rows),
            "outcome_counts":dict(sorted(counts.items())),"original_claim_state_counts":dict(sorted(Counter(status.values()).items())),
            "quarantined_original_claim_count":len(tainted),"explicit_net_correction_cash_delta_cents":cash_delta,
            "explicit_net_correction_units_by_symbol":{k:unit_delta[k] for k in sorted(units)},
            "settled_cash_diagnostic_cents":cash,"settled_units_diagnostic":dict(sorted(units.items())),
            "restored_pending_gross_payable_cents":payable,"restored_pending_gross_receivable_cents":receivable,
            "restored_pending_net_units":{k:pending_units[k] for k in sorted(units)},
            "unchanged_trade_economic_cash_cents":original["trade_economic_cash_cents"],
            "exact_cash_and_signed_units_conservation":True,
            "conditional_revised_generated_settlement_ledger":None if not complete else {"cash_cents":cash,"units":dict(sorted(units.items()))},
            "historical_original_settlement_review_sha256":sha(original),"historical_funding_review_sha256":sha(funding),
            "current_funding_review_required":True,"revised_funding_residual_cents":None,
            "actual_reversal_or_payment_performed":False,"actual_order_authorized":False}


def study(data,fixture_pin,funding_data,funding_pin,settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated correction fixture differs")
    if data["source_files"]!={"funding":funding_pin,"settlement":settle_pin,"fee":fee_pin,"action":action_pin}:
        raise ValueError("independent predecessor file pins differ")
    settlement=settlement_study(settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin)
    funding=funding_study(funding_data,funding_pin,settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin)
    if data["expected_receipts"]!={"settlement":settlement["receipt_sha256"],"funding":funding["receipt_sha256"]}:
        raise ValueError("independently rederived predecessor receipts differ")
    original=settlement["windows"][-1]
    historical_funding=funding["windows"][-1]
    if (original["review_id"]!=data["original_review_id"] or historical_funding["review_id"]!=original["review_id"]
            or clock(original["review_at"])[0]!=clock(data["original_review_at"])[0]
            or clock(historical_funding["review_at"])[0]!=clock(original["review_at"])[0]
            or historical_funding["settlement_review_sha256"]!=sha(original)):
        raise ValueError("exact original settlement/funding review identity, clock or commitment differs")
    fee=fee_study(fee_data,fee_pin)
    claims=original_claims(settle_data,fee,original)
    # Preserve historical evidence; independent correction review recomposes
    # from the exact original state each time, never rewriting either receipt.
    windows=[evaluate_window(data,w,original,historical_funding,claims) for w in data["reviews"]]
    body={"schema":"quantai.generated-settlement-revisions.receipt.v1","scope":"generated explicit full reversal/rebook only; no real corrections",
          "fixture_file_sha256":fixture_pin,"source_receipts":data["expected_receipts"],
          "historical_original_settlement_review_sha256":sha(original),"historical_funding_review_sha256":sha(historical_funding),
          "historical_evidence_rewritten":False,"windows":windows,
          "actual_account_access":False,"actual_reversal_or_payment_performed":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
