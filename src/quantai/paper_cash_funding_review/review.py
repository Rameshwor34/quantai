"""Observe supplied cash-outflow commitments without creating or authorizing transfers."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper_settlement_boundary.review import study as settlement_study
from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_fixture

TERMINAL={"released","rejected","debited"}


def economic(r):
    return {k:v for k,v in r.items() if k!="observed_at"}


def evaluate_window(data,w,settlement):
    at=clock(w["at"])[0]
    if clock(settlement["review_at"])[0]!=at or settlement["review_id"]!=w["settlement_review_id"]:
        raise ValueError("exact settlement review identity and clock required")
    seen={}
    requests={}
    tainted=set()
    counts=Counter()
    explicit_debits=0
    rows=[r for r in data["events"] if clock(r["observed_at"])[0]<=at]
    for r in rows:
        k=r["request_id"]
        content=economic(r)
        event_id=r["id"]
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        old=seen.get(event_id)
        if old is not None:
            if old==content:
                counts["idempotent_cash_claim_redelivery"]+=1
            else:
                tainted.update((k,old["request_id"]))
                counts["conflicting_cash_claim_identity"]+=1
            continue
        seen[event_id]=content
        q=requests.get(k)
        if k in tainted:
            counts["quarantined_request_claim_refused"]+=1
            continue
        if r["kind"]=="request":
            if q is not None:
                tainted.add(k)
                counts["second_request_identity_unknown"]+=1
                continue
            requests[k]={"amount":r["amount_cents"],"state":"requested_unheld","source":source,"observed":observed}
            counts["supplied_request_observed_no_transfer"]+=1
            continue
        if (q is None or q["amount"]!=r["amount_cents"] or source<q["source"] or observed<=q["observed"]
                or q["state"] in TERMINAL):
            tainted.add(k)
            counts["request_amount_clock_or_terminal_conflict_unknown"]+=1
            continue
        kind=r["kind"]
        if kind=="unknown_status":
            tainted.add(k)
            counts["explicit_status_unknown_commitment_retained"]+=1
            continue
        if kind=="hold" and q["state"]=="requested_unheld":
            q["state"]="held"
            counts["explicit_hold_observed_no_transfer"]+=1
        elif kind=="reject" and q["state"]=="requested_unheld":
            q["state"]="rejected"
            counts["explicit_unheld_request_rejected"]+=1
        elif kind=="release" and q["state"]=="held":
            q["state"]="released"
            counts["explicit_hold_released_no_debit"]+=1
        elif kind=="debit" and q["state"]=="held":
            q["state"]="debited"
            explicit_debits+=q["amount"]
            counts["explicit_generated_debit_observed"]+=1
        else:
            tainted.add(k)
            counts["unsupported_request_transition_unknown"]+=1
            continue
        q["source"]=source
        q["observed"]=observed
    # Quarantined commitments are retained at the last explicit state, not
    # released or double-debited. A conflict means full funding scope unknown.
    held=sum(q["amount"] for q in requests.values() if q["state"]=="held")
    requested=sum(q["amount"] for q in requests.values() if q["state"]=="requested_unheld")
    debited=sum(q["amount"] for q in requests.values() if q["state"]=="debited")
    released=sum(q["amount"] for q in requests.values() if q["state"]=="released")
    rejected=sum(q["amount"] for q in requests.values() if q["state"]=="rejected")
    all_requests=sum(q["amount"] for q in requests.values())
    if all_requests!=held+requested+debited+released+rejected or debited!=explicit_debits:
        raise ArithmeticError("generated request amount partition or debit conservation differs")
    settled=settlement["settled_cash_diagnostic_cents"]
    payable=settlement["pending_gross_payable_cents"]
    receivable=settlement["pending_gross_receivable_cents"]
    economic_cash=settlement["trade_economic_cash_cents"]
    adjusted=settled-explicit_debits
    diagnostic=adjusted-payable-held-data["fictional_cash_buffer_cents"]
    if adjusted-payable+receivable!=economic_cash-explicit_debits:
        raise ArithmeticError("settlement/economic/outflow cash conservation differs")
    complete=(settlement["conditional_generated_settled_ledger"] is not None
              and w["outflow_coverage"]=="complete_generated_scope" and not tainted)
    residual=diagnostic if complete else None
    request_status=("unknown_incomplete_cash_or_commitment_scope" if residual is None else
                    "fictional_existing_holds_or_buffer_shortfall" if residual<0 else
                    "fictional_unheld_requests_exceed_residual" if requested>residual else
                    "fictional_arithmetic_constraints_met_only")
    operational=("withheld_unknown_scope" if not complete else
                 "withheld_failed_or_overdue_settlement" if settlement["pending_failed_obligation_count"] or settlement["pending_past_due_date_count"] else
                 "withheld_outflow_arithmetic_shortfall" if residual<0 or requested>residual else
                 "generated_arithmetic_review_only_no_transfer")
    return {"review_id":w["id"],"review_at":clock(w["at"])[1],"settlement_review_sha256":sha(settlement),
            "observed_outflow_prefix_sha256":sha(rows),"outflow_coverage":w["outflow_coverage"],
            "outcome_counts":dict(sorted(counts.items())),"request_state_counts":dict(sorted(Counter(q["state"] for q in requests.values()).items())),
            "quarantined_request_count":len(tainted),"total_requested_cents":all_requests,
            "held_commitment_cents":held,"unheld_requested_cents":requested,"explicit_debited_cents":debited,
            "released_cents":released,"rejected_cents":rejected,
            "source_settled_cash_diagnostic_cents":settled,"source_gross_pending_payable_cents":payable,
            "source_gross_pending_receivable_excluded_cents":receivable,"fictional_cash_buffer_cents":data["fictional_cash_buffer_cents"],
            "source_pending_failed_obligation_count":settlement["pending_failed_obligation_count"],
            "source_pending_past_due_date_count":settlement["pending_past_due_date_count"],
            "mechanical_cash_after_explicit_debits_cents":adjusted,
            "mechanical_residual_after_payables_holds_buffer_cents":diagnostic,
            "conditional_residual_review_cents":residual,"review_status":request_status,"operational_review_status":operational,
            "fictional_unheld_request_excess_cents":None if residual is None else max(0,requested-max(0,residual)),
            "exact_request_and_cash_conservation":True,"corporate_action_or_collateral_cash_included":False,
            "actual_cash_availability_or_buying_power_inferred":False,
            "actual_withdrawal_authorized":False,"actual_payment_performed":False}


def study(data,fixture_pin,settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated outflow fixture differs")
    if (data["settlement_fixture_file_sha256"],data["fee_fixture_file_sha256"],data["action_fixture_file_sha256"])!=(settle_pin,fee_pin,action_pin):
        raise ValueError("independent predecessor source pins differ")
    source=settlement_study(settle_data,settle_pin,fee_data,fee_pin,action_data,action_pin)
    if source["receipt_sha256"]!=data["settlement_receipt_sha256"]:
        raise ValueError("independently recomputed settlement source differs")
    by={w["review_id"]:w for w in source["windows"]}
    windows=[]
    for w in data["reviews"]:
        if w["settlement_review_id"] not in by:
            raise ValueError("missing exact settlement review")
        windows.append(evaluate_window(data,w,by[w["settlement_review_id"]]))
    body={"schema":"quantai.generated-cash-funding-review.receipt.v1","scope":"generated independent outflow commitments; no transfers or funding",
          "fixture_file_sha256":fixture_pin,"settlement_fixture_file_sha256":settle_pin,"settlement_receipt_sha256":source["receipt_sha256"],
          "windows":windows,"pending_receivables_spent_or_netted":False,"cross_pool_collateral_or_fx_conversion_inferred":False,
          "actual_account_access":False,"actual_withdrawal_authorized":False,"actual_payment_performed":False}
    return {**body,"receipt_sha256":sha(body)}
