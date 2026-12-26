"""Match generated explicit activity deltas to independently verified neutral fill source."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper_export_audit.compare import compare as neutral_compare
from quantai.paper_export_audit.lifecycle import reconstruct
from quantai.paper_provider_readonly.adapter import adapt as status_adapt
from quantai.paper_provider_readonly.compare import study as status_compare
from quantai.quote_stream.model import canonical, clock, sha

from .normalize import adapt


def expected_fills(neutral,orders,asof):
    audit,rows=reconstruct(neutral)
    if not audit["coverage_complete"] or any(clock(r["source_at"])[0]>asof for r in rows):
        raise ValueError("expected explicit neutral source incomplete at horizon")
    id_by_client={v["client_order_id"]:k for k,v in orders.items()}
    expected={k:[] for k in orders}
    cum=Counter()
    for row in rows:
        if row["kind"] not in {"partial","executed"}:
            continue
        client=row["order_id"]
        if client not in id_by_client:
            raise ValueError("expected fill lacks independently verified generated order identity")
        key=id_by_client[client]
        o=orders[key]
        cum[key]+=row["lots"]
        expected[key].append({"symbol":o["symbol"],"side":o["side"],"shares":row["lots"],
                              "reported_cumulative_shares":cum[key],
                              "reported_leaves_shares":o["requested_shares"]-cum[key],
                              "price_cents_per_share":row["price_cents"],
                              "source_transaction_at":clock(row["source_at"])[1],
                              "reported_fill_type":"fill" if row["kind"]=="executed" else "partial_fill"})
    return expected,audit["full_export_totals"]


def study(data,status_data,neutral,signals,quotes,data_pin,status_pin,neutral_pin,signal_pin,quote_pin,
          paper_pin,neutral_receipt_pin,status_receipt_pin):
    keys=("provider_status_file_sha256","provider_status_receipt_sha256","neutral_export_file_sha256",
          "neutral_receipt_sha256","signal_file_sha256","quote_file_sha256","paper_receipt_sha256")
    if tuple(data[k] for k in keys)!=(status_pin,status_receipt_pin,neutral_pin,neutral_receipt_pin,signal_pin,quote_pin,paper_pin):
        raise ValueError("independently declared source receipts/pins differ")
    actual_pins=tuple(hashlib.sha256(canonical(v)+b"\n").hexdigest() for v in (data,status_data,neutral))
    if actual_pins!=(data_pin,status_pin,neutral_pin):
        raise ValueError("generated activity/status/neutral file content differs")
    status=status_compare(status_data,neutral,signals,quotes,status_pin,neutral_pin,signal_pin,quote_pin,paper_pin,neutral_receipt_pin)
    source=neutral_compare(neutral,signals,quotes,signal_pin,quote_pin,paper_pin)
    if (status["receipt_sha256"]!=status_receipt_pin or source["receipt_sha256"]!=neutral_receipt_pin
            or status["comparison"]["comparison_status"]!="exact_generated_snapshot_match"
            or source["comparison"]["status"]!="exact_complete_match"):
        raise ValueError("independently rederived status or explicit neutral source receipt differs")
    if clock(status_data["as_of"])[0]>clock(data["as_of"])[0]:
        raise ValueError("generated order identity source from future horizon")
    _,snapshots=status_adapt(status_data)
    orders={r["provider_order_id"]:r for r in snapshots}
    expected,ledger=expected_fills(neutral,orders,clock(data["as_of"])[0])
    audit,known,tainted=adapt(data,orders)
    fields=("symbol","side","shares","reported_cumulative_shares","reported_leaves_shares",
            "price_cents_per_share","source_transaction_at","reported_fill_type")
    counts=Counter()
    mismatches=Counter()
    matching=[]
    unknown_expected=0
    for key,expect in expected.items():
        actual=known.get(key,[])
        if key in tainted:
            counts["quarantined_order_full_fill_history_unknown"]+=1
            unknown_expected+=len(expect)
            continue
        matched=0
        for a,e in zip(actual,expect,strict=False):
            differences=[k for k in fields if a[k]!=e[k]]
            if differences:
                mismatches.update(differences)
                break
            matching.append(a)
            matched+=1
        if matched<min(len(actual),len(expect)) or len(actual)>len(expect):
            counts["known_fill_discrepancy_order"]+=1
        elif len(actual)<len(expect):
            counts["missing_explicit_fills_unknown_order"]+=1
            unknown_expected+=len(expect)-len(actual)
        elif expect:
            counts["exact_explicit_fill_match_order"]+=1
        else:
            counts["no_expected_fill_observed_order"]+=1
    explicit_count=sum(map(len,expected.values()))
    exact_fills=(data["fill_coverage"]=="complete_generated_scope" and not tainted
                 and not counts["known_fill_discrepancy_order"] and len(matching)==explicit_count)
    fee_observed=audit["explicit_fee_debit_observed_cents"]
    fee_supported=(data["fee_coverage"]=="complete_generated_scope" and fee_observed is not None
                   and not audit["fee_identity_conflict"] and audit["unsupported_activity_count"]==0)
    fee_status=("unknown_incomplete_or_unsupported_fee_scope" if not fee_supported else
                "exact_explicit_aggregate_fee_match" if fee_observed==ledger["fees_cents"] else
                "explicit_aggregate_fee_discrepancy")
    complete=(exact_fills and fee_status=="exact_explicit_aggregate_fee_match"
              and data["account_coverage"]=="complete_generated_scope")
    # Only matched explicit deltas can support an independent reconciled
    # principal/quantity calculation, never a cumulative difference guess.
    buy=sell=0
    positions=Counter({k:0 for k in neutral["symbols"]})
    for a in matching:
        gross=a["shares"]*a["price_cents_per_share"]
        if a["side"]=="buy":
            buy+=gross
            positions[a["symbol"]]+=a["shares"]
        else:
            sell+=gross
            positions[a["symbol"]]-=a["shares"]
    matched={"explicit_delta_rows":len(matching),"explicit_delta_shares":sum(a["shares"] for a in matching),
             "buy_principal_cents":buy,"sell_principal_cents":sell}
    reconciled=None
    if complete:
        cash=neutral["initial_cash_cents"]-buy+sell-fee_observed
        if (cash!=ledger["cash_cents"] or dict(positions)!=ledger["holdings_lots"]
                or buy!=ledger["principal_buy_cents"] or sell!=ledger["principal_sell_cents"]
                or matched["explicit_delta_shares"]!=ledger["executed_lots"]):
            raise ArithmeticError("complete generated explicit activity ledger reconciliation differs")
        reconciled={"cash_cents":cash,"holdings_lots":dict(positions),"aggregate_fees_cents":fee_observed,
                    "exact_generated_account_scope_only":True,"per_fill_fee_attribution_available":False}
    body={"schema":"quantai.provider-readonly-activity.receipt.v1",
          "scope":"Generated legacy Alpaca-like paper account activity subset only; public documentation, no account, real records, provider calls, orders or actual financial inference.",
          "activity_fixture_file_sha256":data_pin,"provider_status_file_sha256":status_pin,
          "provider_status_receipt_sha256":status_receipt_pin,"neutral_export_file_sha256":neutral_pin,
          "neutral_receipt_sha256":neutral_receipt_pin,"signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,
          "paper_receipt_sha256":paper_pin,"adapter":audit,
          "comparison":{"expected_explicit_fill_rows":explicit_count,"expected_explicit_filled_shares":ledger["executed_lots"],
                        "expected_order_match_counts":dict(sorted(counts.items())),"known_discrepancy_field_counts":dict(sorted(mismatches.items())),
                        "unknown_expected_explicit_fill_rows":unknown_expected,"explicit_matched_fill_aggregates":matched,
                        "exact_complete_generated_fill_match":exact_fills,"fee_comparison":fee_status,
                        "expected_explicit_neutral_aggregate_fee_cents":ledger["fees_cents"],
                        "generated_account_scope_complete":complete,"conditionally_reconciled_generated_account_ledger":reconciled},
          "neutral_observation_schema":"quantai.neutral-account-activity-observation.v1 (not neutral lifecycle events)",
          "per_fill_fee_attribution_invented":False,"missing_activity_inferred":False,
          "actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
