"""Compare generated status snapshots with independent explicit neutral evidence."""
from __future__ import annotations

import hashlib
from collections import Counter
from fractions import Fraction

from quantai.paper_export_audit.compare import compare as neutral_compare
from quantai.paper_export_audit.lifecycle import reconstruct
from quantai.quote_stream.model import canonical, clock, sha

from .adapter import adapt

EXPECTED_STATE={"submit":None,"ack":"reported_open","partial":"reported_partial",
                "executed":"reported_terminal_filled","cancel":"reported_terminal_canceled",
                "expire":"reported_terminal_expired","reject":"reported_terminal_rejected"}


def _expected(neutral,asof):
    summary,known=reconstruct(neutral)
    if not summary["coverage_complete"] or any(clock(r["source_at"])[0]>asof for r in known):
        raise ValueError("generated expected source must be complete within observation horizon")
    orders={}
    for row in known:
        key=row["order_id"]
        kind=row["kind"]
        if kind=="submit":
            orders[key]={"symbol":row["symbol"],"side":row["side"],"requested_shares":row["lots"],
                         "limit_cents_per_share":row["limit_cents"],"tif":row["tif"],"filled":0,"gross":0}
        else:
            o=orders[key]
            if kind in {"partial","executed"}:
                o["filled"]+=row["lots"]
                o["gross"]+=row["gross_cents"]
        o=orders[key]
        o["state"]=EXPECTED_STATE[kind]
        o["last_ns"]=clock(row["source_at"])[0]
    return orders


def study(data,neutral,signals,quotes,data_pin,neutral_pin,signal_pin,quote_pin,paper_pin,neutral_receipt_pin):
    pins=("neutral_export_file_sha256","signal_file_sha256","quote_file_sha256","expected_paper_receipt_sha256",
          "neutral_import_receipt_sha256")
    if tuple(data[k] for k in pins)!=(neutral_pin,signal_pin,quote_pin,paper_pin,neutral_receipt_pin):
        raise ValueError("independently declared source pins differ")
    if (hashlib.sha256(canonical(data)+b"\n").hexdigest(),hashlib.sha256(canonical(neutral)+b"\n").hexdigest())!=(data_pin,neutral_pin):
        raise ValueError("generated provider-like or neutral source file content differs")
    source=neutral_compare(neutral,signals,quotes,signal_pin,quote_pin,paper_pin)
    if source["receipt_sha256"]!=neutral_receipt_pin or source["comparison"]["status"]!="exact_complete_match":
        raise ValueError("independently rederived M1417 evidence differs")
    expected=_expected(neutral,clock(data["as_of"])[0])
    adapter,rows=adapt(data)
    actual={v["client_order_id"]:v for v in rows}
    counts=Counter()
    discrepancies=Counter()
    reported_qty=0
    expected_qty=sum(v["filled"] for v in expected.values())
    for key,e in expected.items():
        a=actual.get(key)
        if a is None:
            counts["missing_or_quarantined_snapshot_unknown"]+=1
            continue
        fields=("symbol","side","requested_shares","limit_cents_per_share","tif")
        if any(a[k]!=e[k] for k in fields):
            counts["reported_identity_or_intent_discrepancy"]+=1
            discrepancies.update(k for k in fields if a[k]!=e[k])
            continue
        reported_qty+=a["reported_cumulative_filled_shares"]
        if clock(a["source_updated_at"])[0]<e["last_ns"]:
            counts["snapshot_precedes_expected_source_unknown"]+=1
            continue
        if a["neutral_reported_state"] not in set(EXPECTED_STATE.values())- {None} or e["state"] is None:
            counts["unsupported_or_unconfirmed_state_unknown"]+=1
            continue
        if a["reported_cumulative_filled_shares"]!=e["filled"] or a["neutral_reported_state"]!=e["state"]:
            counts["reported_status_or_quantity_discrepancy"]+=1
            if a["reported_cumulative_filled_shares"]!=e["filled"]:
                discrepancies["reported_cumulative_filled_shares"]+=1
            if a["neutral_reported_state"]!=e["state"]:
                discrepancies["neutral_reported_state"]+=1
            continue
        avg=a["reported_average_dollars"]
        if e["filled"]:
            reference=Fraction(e["gross"],100*e["filled"])
            if avg is None or Fraction(avg["numerator"],avg["denominator"])!=reference:
                # A reported average can be rounded. Never reconstruct
                # execution price, fee, cash or fill deltas from it.
                counts["status_quantity_match_average_not_exact"]+=1
                continue
        counts["reported_status_quantity_average_match"]+=1
    extras=len(set(actual)-set(expected))
    unknown=sum(v for k,v in counts.items() if "unknown" in k)
    mismatch=sum(v for k,v in counts.items() if "discrepancy" in k)
    nonexact=counts["status_quantity_match_average_not_exact"]
    exact=(data["coverage"]=="complete_generated_order_set" and not unknown and not mismatch and not nonexact
           and not extras and not adapter["quarantined_provider_identity_count"])
    result={"comparison_status":"exact_generated_snapshot_match" if exact else "review_required_incomplete_or_different",
            "expected_neutral_orders":len(expected),"extra_snapshot_client_id_count":extras,
            "expected_explicit_filled_shares":expected_qty,"matched_identity_reported_cumulative_shares":reported_qty,
            "comparison_counts":dict(sorted(counts.items())),"known_discrepancy_field_counts":dict(sorted(discrepancies.items())),
            "unknown_expected_order_count":unknown,"known_discrepancy_order_count":mismatch,
            "status_quantity_match_average_not_exact_count":nonexact,
            "complete_generated_order_set_declared":data["coverage"]=="complete_generated_order_set",
            "actual_fill_or_cash_ledger_inferred":False}
    body={"schema":"quantai.provider-readonly-status.receipt.v1",
          "scope":"Generated Alpaca-v2-like paper status snapshot subset; public documentation only, no account/authentication, actual fills, request emission, HTTP client or trading.",
          "snapshot_fixture_file_sha256":data_pin,"neutral_export_file_sha256":neutral_pin,
          "signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,"expected_paper_receipt_sha256":paper_pin,
          "native_neutral_import_receipt_sha256":neutral_receipt_pin,"adapter":adapter,"comparison":result,
          "neutral_schema":"quantai.neutral-order-status-observation.v1 (not a lifecycle event import)",
          "source_status_cannot_prove_order_execution_history":True,
          "actual_provider_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
