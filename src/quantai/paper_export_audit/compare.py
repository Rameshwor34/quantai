"""Compare explicit neutral events with an independently pinned local paper trace."""
from __future__ import annotations

from quantai.multi_paper.schedule import schedule
from quantai.multi_paper_stress.study import _file_pin, audit_paper_events
from quantai.quote_stream.model import clock, sha

from .lifecycle import reconstruct
from .model import parse_export


def _semantic(row):
    return {**{k:v for k,v in row.items() if k not in {"sequence","event_id","source_at"}},
            "source_at":clock(row["source_at"])[1]}


def expected_events(witness):
    """Map only explicit native events/results, never infer fills from quotes."""
    events=[]
    remaining={}
    for row in witness.paper_trace:
        e,r=row["event"],row["result"]
        at=e["observed_at"] if e["kind"]=="quote" else e["at"]
        def append(order,kind,*,event_at=at,**fields):
            events.append(_semantic({"kind":kind,"order_id":order,"source_at":event_at,**fields}))
        for order in r["expired"]:
            append(order,"expire",reason="utc_day_expired")
        if e["kind"]=="submit":
            order=e["command_id"]
            if order in remaining:
                raise ArithmeticError("native submission repeated")
            append(order,"submit",**{k:e[k] for k in ("symbol","side","lots","limit_cents","tif")})
            remaining[order]=e["lots"]
            if r["result"]=="open":
                append(order,"ack")
            elif r["result"]=="rejected":
                append(order,"reject",reason=r["reason"])
            else:
                raise ArithmeticError("unknown native submit result")
        elif e["kind"]=="halt":
            for order in r["cancelled"]:
                append(order,"cancel",reason="paper_halt")
        elif e["kind"]=="cancel" and r["result"]=="cancelled":
            append(e["order_id"],"cancel",reason="explicit_cancel")
        for fill in r["fills"]:
            order=fill["order_id"]
            remaining[order]-=fill["lots"]
            if remaining[order]<0:
                raise ArithmeticError("native fill exceeds requested quantity")
            append(order,"partial" if remaining[order] else "executed",
                   **{k:fill[k] for k in ("lots","price_cents","gross_cents","fee_cents")})
    return tuple(events)


def compare(data,signals,quotes,signal_pin,quote_pin,paper_pin):
    parse_export(data)
    if (data["signal_file_sha256"]!=signal_pin or data["quote_file_sha256"]!=quote_pin
            or not _file_pin(signals.document(),signal_pin) or not _file_pin(quotes.document(),quote_pin)
            or data["expected_paper_receipt_sha256"]!=paper_pin):
        raise ValueError("synthetic export source/replay pins differ")
    witness=schedule(signals,quotes)
    if witness.receipt["receipt_sha256"]!=paper_pin:
        raise ValueError("independently recomputed baseline differs from expected receipt pin")
    audit_paper_events(signals,quotes,witness,-1)
    if (data["initial_cash_cents"]!=signals.policy.initial_cash_cents
            or data["symbols"]!=sorted(m.paper_symbol for m in signals.mappings)):
        raise ValueError("neutral portfolio initial cash or universe differs from expected replay")
    expected=expected_events(witness)
    diff,known=reconstruct(data)
    actual=tuple(_semantic(row) for row in known)
    matched=0
    for a,b in zip(actual,expected,strict=False):
        if a!=b:
            break
        matched+=1
    first_difference=None if matched==len(actual) and len(actual)<=len(expected) else matched+1
    horizon_equal=data["last_expected_sequence"]==len(expected)
    if first_difference is not None or not horizon_equal:
        status="mismatch"
    elif diff["coverage_complete"] and matched==len(expected):
        status="exact_complete_match"
    else:
        status="known_prefix_match_full_unknown"
    n=witness.receipt["paper_summary_at_last_engine_event"]
    observed=diff["full_export_totals"]
    ledger_keys={"requested_lots":"requested_lots","executed_lots":"filled_lots","rejected_lots":"rejected_lots",
                 "closed_unfilled_lots":"closed_unfilled_lots","open_accepted_unfilled_lots":"open_unfilled_lots",
                 "cash_cents":"ending_cash_cents","principal_buy_cents":"principal_buy_cents",
                 "principal_sell_cents":"principal_sell_cents","fees_cents":"fees_cents"}
    if observed is None:
        ledger_match=None
    else:
        holdings={m.paper_symbol:next(v["ending_lots"] for v in witness.receipt["mapped_instruments"]
                                     if v["stream_id"]==m.stream_id) for m in signals.mappings}
        ledger_match=(all(observed[a]==n[b] for a,b in ledger_keys.items())
                      and observed["accepted_lots"]==n["requested_lots"]-n["rejected_lots"]
                      and observed["unacknowledged_lots"]==0 and observed["holdings_lots"]==holdings)
    if status=="exact_complete_match" and ledger_match is not True:
        raise ArithmeticError("exact semantic events but divergent ledger")
    body={"schema":"quantai.neutral-paper-export.receipt.v1",
          "scope":"Generated neutral export only; no broker connection, actual order, inferred fill, real market data or execution quality claim.",
          "signal_file_sha256":signal_pin,"quote_file_sha256":quote_pin,"expected_paper_receipt_sha256":paper_pin,
          "export_canonical_sha256":sha(data),"native_semantic_trace_sha256":sha(expected),
          "comparison":{"status":status,"expected_lifecycle_rows":len(expected),"declared_horizon_matches":horizon_equal,
                        "known_matching_prefix_rows":matched,"first_difference_ordinal":first_difference,
                        "complete_ledger_matches_expected":ledger_match,
                        "known_export_semantic_trace_sha256":sha(actual)},
          "export_audit":diff}
    return {**body,"receipt_sha256":sha(body)}
