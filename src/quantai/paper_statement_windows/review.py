"""As-of captures with independent coverage, exact quantity/fee comparisons and withheld ledger."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.forward_paper.model import pin
from quantai.paper_activity_readonly.model import parse_fixture as validate_activity
from quantai.paper_activity_readonly.normalize import adapt as activity_adapt
from quantai.paper_provider_readonly.adapter import adapt as status_adapt
from quantai.paper_provider_readonly.model import parse_fixture as validate_status
from quantai.quote_stream.model import bounded_int, canonical, choice, clock, exact_fields, identifier, sha

VALID_STATES={"reported_open","reported_partial","reported_terminal_filled","reported_terminal_canceled",
              "reported_terminal_expired","reported_terminal_rejected"}
COVERAGE={"complete","partial"}
MAX_WINDOWS=32


def validate_plan(p):
    exact_fields(p,{"schema","mode","status_file_sha256","activity_file_sha256","fee_due_at","windows"})
    choice(p["schema"],{"quantai.generated-statement-window-plan.v1"},"schema")
    choice(p["mode"],{"generated-offline-only"},"mode")
    pin(p["status_file_sha256"])
    pin(p["activity_file_sha256"])
    due=clock(p["fee_due_at"])[0]
    windows=p["windows"]
    if type(windows) is not list or not 1<=len(windows)<=MAX_WINDOWS:
        raise ValueError("bounded windows required")
    last=None
    names=set()
    for w in windows:
        exact_fields(w,{"id","review_at","status_cut","activity_cut","status_coverage","fill_coverage",
                        "fee_coverage","account_coverage","fee_reference","opening_cash_cents","expected_order_count"})
        identifier(w["id"])
        at,sc,ac=(clock(w[k])[0] for k in ("review_at","status_cut","activity_cut"))
        if w["id"] in names or sc>at or ac>at or (last is not None and at<=last):
            raise ValueError("duplicate window, future capture or non-increasing review clock")
        names.add(w["id"])
        last=at
        for field in ("status_coverage","fill_coverage","fee_coverage","account_coverage"):
            choice(w[field],COVERAGE,"window coverage")
        ref=w["fee_reference"]
        if ref is not None:
            exact_fields(ref,{"observed_at","aggregate_fee_cents"})
            if not due<=clock(ref["observed_at"])[0]<=at:
                raise ValueError("fee reference unavailable at review or before declared due clock")
            bounded_int(ref["aggregate_fee_cents"],"aggregate fee")
        for f in ("opening_cash_cents","expected_order_count"):
            if w[f] is not None:
                bounded_int(w[f],f,1 if f=="expected_order_count" else 0)
        if w["account_coverage"]=="complete" and (w["opening_cash_cents"] is None or w["expected_order_count"] is None):
            raise ValueError("complete account scope requires explicit opening cash and order universe count")
    return p


def cutoff(data,rows,cut):
    at,stamp=clock(cut)
    if at>clock(data["as_of"])[0]:
        raise ValueError("capture after source horizon")
    return {**data,"as_of":stamp,rows:[v for v in data[rows] if clock(v["observed_at"])[0]<=at]}


def review_window(w,status,activities,due):
    def digest(rows):
        return sha(rows)
    st=cutoff(status,"snapshots",w["status_cut"])
    ac=cutoff(activities,"activities",w["activity_cut"])
    st["coverage"]=("complete_generated_order_set" if w["status_coverage"]=="complete" else "partial_generated_order_set")
    for target,source in (("fill_coverage","fill_coverage"),("fee_coverage","fee_coverage"),("account_coverage","account_coverage")):
        ac[target]="complete_generated_scope" if w[source]=="complete" else "partial_generated_scope"
    # Empty capture means zero records known, not proof of no activity.
    sa,obs=status_adapt(st) if st["snapshots"] else ({"quarantined_provider_identity_count":0},())
    orders={o["provider_order_id"]:o for o in obs}
    aa,known,bad=(activity_adapt(ac,orders) if ac["activities"] else
                  ({"unsupported_activity_count":0,"fee_identity_conflict":False,"explicit_fee_debit_observed_cents":None,
                    "explicit_fee_debit_rows":0,"outcome_counts":{}}, {},set()))
    counts=Counter()
    observed_shares=matched_shares=buy=sell=0
    positions=Counter()
    comparable=0
    for key,o in orders.items():
        qty=o["reported_cumulative_filled_shares"]
        observed_shares+=qty
        rows=known.get(key,[])
        if key in bad or o["neutral_reported_state"] not in VALID_STATES:
            counts["unknown_quarantine_or_status"]+=1
            continue
        stamp=clock(o["source_updated_at"])[0]
        through=[r for r in rows if clock(r["source_transaction_at"])[0]<=stamp]
        later=len(through)<len(rows)
        n=sum(r["shares"] for r in through)
        cents=sum(r["shares"]*r["price_cents_per_share"] for r in through)
        avg=o["reported_average_dollars"]
        price_match=(qty==0 and avg in (None,{"numerator":0,"denominator":1})) or (
            qty>0 and avg is not None and Fraction(cents,100*qty)==Fraction(avg["numerator"],avg["denominator"]))
        if n!=qty or not price_match:
            if n>qty or (n==qty and not price_match):
                counts["explicit_quantity_or_average_discrepancy"]+=1
            elif w["fill_coverage"]=="complete" and clock(w["activity_cut"])[0]>=stamp:
                counts["explicit_complete_scope_discrepancy"]+=1
            else:
                counts["pending_or_unknown_activity_capture"]+=1
            continue
        if later:
            counts["pending_status_capture"]+=1
            continue
        counts["matched_observed_quantity_and_average"]+=1
        comparable+=1
        matched_shares+=n
        for r in through:
            principal=r["shares"]*r["price_cents_per_share"]
            if o["side"]=="buy":
                buy+=principal
                positions[o["symbol"]]+=r["shares"]
            else:
                sell+=principal
                positions[o["symbol"]]-=r["shares"]
    fee=aa["explicit_fee_debit_observed_cents"]
    ref=w["fee_reference"]
    if aa["fee_identity_conflict"] or aa["unsupported_activity_count"]:
        fee_status="unknown_conflict_or_unsupported_activity"
    elif w["fee_coverage"]!="complete" or ref is None or fee is None:
        fee_status=("pending_declared_fee_window" if clock(w["review_at"])[0]<due else "unknown_fee_scope_or_late_capture")
    else:
        fee_status=("exact_explicit_aggregate_fee_match" if fee==ref["aggregate_fee_cents"] else "explicit_fee_discrepancy")
    complete=(all(w[k]=="complete" for k in ("status_coverage","fill_coverage","fee_coverage","account_coverage"))
              and w["expected_order_count"]==len(orders)==comparable
              and sa["quarantined_provider_identity_count"]==0 and not bad
              and fee_status=="exact_explicit_aggregate_fee_match"
              and all(o["reported_terminal"] for o in orders.values())
              and clock(w["status_cut"])[0]<=clock(w["activity_cut"])[0]
              and all(o["symbol"] in positions or o["reported_cumulative_filled_shares"]==0 for o in orders.values()))
    ledger=None
    if complete:
        cash=w["opening_cash_cents"]-buy+sell-fee
        if cash<0 or any(v<0 for v in positions.values()):
            raise ValueError("conditionally reconciled generated cash/holdings violate long-only funding")
        ledger={"cash_cents":cash,"positions_shares":dict(sorted(positions.items())),"aggregate_fee_cents":fee}
    return {"window_id":w["id"],"review_at":clock(w["review_at"])[1],
            "status_cut":clock(w["status_cut"])[1],"activity_cut":clock(w["activity_cut"])[1],
            "declared_coverage":{k:w[k] for k in ("status_coverage","fill_coverage","fee_coverage","account_coverage")},
            "status_prefix_rows":len(st["snapshots"]),"activity_prefix_rows":len(ac["activities"]),
            "status_prefix_sha256":digest(st["snapshots"]),"activity_prefix_sha256":digest(ac["activities"]),
            "unquarantined_status_orders":len(orders),"quarantined_status_count":sa["quarantined_provider_identity_count"],
            "quarantined_activity_order_count":len(bad),"unsupported_activity_count":aa["unsupported_activity_count"],
            "quantity_comparison_counts":dict(sorted(counts.items())),"status_reported_shares_diagnostic":observed_shares,
            "matched_explicit_shares":matched_shares,"matched_buy_principal_cents":buy,"matched_sell_principal_cents":sell,
            "explicit_fee_debit_rows":aa["explicit_fee_debit_rows"],"explicit_fee_debit_observed_cents":fee,
            "fee_status":fee_status,"fee_reference_cents_as_of":None if ref is None else ref["aggregate_fee_cents"],
            "activity_outcome_counts":aa["outcome_counts"],
            "conditional_generated_ledger":ledger,"actual_cash_or_settlement_verified":False}


def study(plan,status,activity,plan_pin,status_pin,activity_pin):
    validate_plan(plan)
    validate_status(status)
    validate_activity(activity)
    for value,expected in ((plan,plan_pin),(status,status_pin),(activity,activity_pin)):
        if hashlib.sha256(canonical(value)+b"\n").hexdigest()!=expected:
            raise ValueError("independent generated source pin differs")
    if (plan["status_file_sha256"],plan["activity_file_sha256"])!=(status_pin,activity_pin):
        raise ValueError("plan source pins differ")
    if activity["provider_status_file_sha256"]!=status_pin:
        raise ValueError("activity source order identity pin differs")
    for w in plan["windows"]:
        if w["status_coverage"]=="complete" and (status["coverage"]!="complete_generated_order_set"
                or clock(w["status_cut"])[0]!=clock(status["as_of"])[0]):
            raise ValueError("complete status window requires explicit source scope and terminal capture horizon")
        for k in ("fill_coverage","fee_coverage","account_coverage"):
            if w[k]=="complete" and (activity[k]!="complete_generated_scope"
                    or clock(w["activity_cut"])[0]!=clock(activity["as_of"])[0]):
                raise ValueError("complete activity window requires explicit source scope and terminal capture horizon")
    due=clock(plan["fee_due_at"])[0]
    body={"schema":"quantai.statement-window-reconciliation.receipt.v1","scope":"generated local paper records only",
          "plan_file_sha256":plan_pin,"status_file_sha256":status_pin,"activity_file_sha256":activity_pin,
          "declared_fee_due_at":clock(plan["fee_due_at"])[1],
          "windows":[review_window(w,status,activity,due) for w in plan["windows"]],
          "settlement_or_margin_inferred":False,"actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
