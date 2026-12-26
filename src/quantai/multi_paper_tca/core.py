"""Exact half-cent units and independently checked source/clock attribution."""
from __future__ import annotations

from collections import Counter

from quantai.multi_paper_stress.study import audit_paper_events
from quantai.paper.model import event_document
from quantai.quote_stream.admission import Admission
from quantai.quote_stream.model import NS, clock, sha
from quantai.quote_stream.paper_adapter import project_quote

FLOW_KEYS=("executed_lots","execution_principal_cents","decision_benchmark_half_cents",
           "arrival_benchmark_half_cents","decision_to_arrival_half_cents",
           "arrival_to_execution_mid_half_cents","spread_half_cents","fee_half_cents",
           "executed_shortfall_half_cents","issue_to_arrival_lot_seconds",
           "arrival_to_fill_market_lot_seconds","market_to_observed_lot_seconds")


def _ns(s):
    return clock(s)[0]


def _sign(side):
    if side=="buy":
        return 1
    if side=="sell":
        return -1
    raise ValueError("invalid side")


def _mid(event):
    return event["bid_cents"]+event["ask_cents"]


def fill_cost(side,quantity,decision,arrival,execution,price,fee):
    """All price benchmark arguments are twice cents per lot; fee is total cents."""
    values=(quantity,decision,arrival,execution,price,fee)
    if any(type(x) is not int for x in values) or min(values[:-1])<=0 or fee<0:
        raise ValueError("integer positive quantity/prices and nonnegative fee required")
    sign=_sign(side)
    timing=sign*quantity*(arrival-decision)
    waiting=sign*quantity*(execution-arrival)
    spread=sign*quantity*(2*price-execution)
    fees=2*fee
    direct=sign*quantity*(2*price-decision)+fees
    if direct!=timing+waiting+spread+fees or spread<0:
        raise ArithmeticError("shortfall decomposition/side spread fails")
    return {"executed_lots":quantity,"execution_principal_cents":quantity*price,
            "decision_benchmark_half_cents":quantity*decision,
            "arrival_benchmark_half_cents":quantity*arrival,
            "decision_to_arrival_half_cents":timing,
            "arrival_to_execution_mid_half_cents":waiting,"spread_half_cents":spread,
            "fee_half_cents":fees,"executed_shortfall_half_cents":direct}


def _source_contexts(signals,quotes):
    selected={m.stream_id for m in signals.mappings}
    streams={s.stream_id:s for s in quotes.streams if s.stream_id in selected}
    admissions={key:Admission(s) for key,s in streams.items()}
    contexts={key:[] for key in streams}
    global_frontier=None
    for envelope in quotes.envelopes:
        key=envelope.stream_id
        if key not in streams:
            continue
        at=_ns(envelope.arrival_at)
        if global_frontier is not None and at<global_frontier:
            continue
        global_frontier=at
        status,normal=admissions[key].admit(envelope)
        if status in {"arrival_nonincreasing","duplicate_exact_wire","duplicate_semantic"}:
            continue
        paper=None
        if normal is not None:
            _,paper=project_quote(streams[key],normal)
        contexts[key].append((at,normal,None if paper is None else event_document(paper)))
    return streams,contexts


def _latest(contexts,key,at,*,inclusive=False):
    return next((v for v in reversed(contexts[key]) if v[0]<at or (inclusive and v[0]==at)),None)


def _fresh(context,at,max_age,applied):
    return (context is not None and context[1] is not None and context[2] is not None
            and 0<=at-context[1].event_ns<=max_age
            and applied[sha(context[2])]==1)


def _max_age(signals,stream):
    return min(signals.max_evidence_age_seconds*NS,signals.policy.max_quote_age_seconds*NS,stream.max_age_ns)


def _clock_seconds(delta):
    if delta<0 or delta%NS:
        raise ArithmeticError("noncausal or fractional paper clock")
    return delta//NS


def attribute(signals,quotes,witness):
    """Reconcile accepted-order costs and residuals, keeping rejected intent separate."""
    audit_paper_events(signals,quotes,witness,-1)
    streams,contexts=_source_contexts(signals,quotes)
    by_symbol={s.paper_symbol:k for k,s in streams.items()}
    # Full identity includes available clock since duplicates share content digest.
    intents={}
    for s in signals.signals:
        intents.setdefault((s.signal_id,s.available_at),s)
    applied=Counter()
    orders={}
    entries=[]
    final=int(witness.receipt["last_chronological_input_ns"])
    previous=None
    for row in witness.paper_trace:
        event,result=row["event"],row["result"]
        at=_ns(event["observed_at"] if event["kind"]=="quote" else event["at"])
        if previous is not None and previous>=at:
            raise ArithmeticError("paper trace chronology differs")
        previous=at
        if event["kind"]=="quote":
            applied[sha(event)]+=1
        elif event["kind"]=="submit":
            sig=intents.get((event["command_id"],event["at"]))
            key=by_symbol[event["symbol"]]
            if (sig is None or sig.stream_id!=key or sig.side!=event["side"]
                    or sig.lots!=event["lots"] or sig.limit_cents!=event["limit_cents"]
                    or sig.tif!=event["tif"] or not any(m.matches(sig) for m in signals.mappings)):
                raise ArithmeticError("submit does not match exact source instruction")
            if event["command_id"] in orders:
                raise ArithmeticError("duplicate native submit")
            if result["result"]=="rejected":
                continue
            if result["result"]!="open":
                raise ArithmeticError("unexpected submit outcome")
            decision=_ns(sig.issued_at)
            first=_latest(contexts,key,decision)
            arrival=_latest(contexts,key,at)
            max_age=_max_age(signals,streams[key])
            if (not _fresh(first,decision,max_age,applied) or not _fresh(arrival,at,max_age,applied)
                    or first[1].content_sha256!=sig.evidence_sha256
                    or first[2]["event_at"]!=sig.evidence_event_at
                    or first[2]["observed_at"]!=sig.evidence_observed_at
                    or first!=arrival or decision>at):
                raise ArithmeticError("accepted submit lacks independently matching decision/arrival evidence")
            orders[event["command_id"]]={"key":key,"side":sig.side,"requested":sig.lots,"filled":0,
                                          "decision":_mid(first[2]),"arrival":_mid(arrival[2]),
                                          "issued_ns":decision,"available_ns":at}
        for fill in result["fills"]:
            order=orders.get(fill["order_id"])
            if order is None:
                raise ArithmeticError("fill lacks accepted order")
            key=order["key"]
            context=_latest(contexts,key,at,inclusive=True)
            if (not _fresh(context,at,min(streams[key].max_age_ns,signals.policy.max_quote_age_seconds*NS),applied)
                    or context[2]!=event or event["symbol"]!=streams[key].paper_symbol):
                raise ArithmeticError("fill benchmark missing or source mismatch")
            qty=fill["lots"]
            values=fill_cost(order["side"],qty,order["decision"],order["arrival"],_mid(event),
                             fill["price_cents"],fill["fee_cents"])
            market=_ns(event["event_at"])
            values.update(issue_to_arrival_lot_seconds=qty*_clock_seconds(order["available_ns"]-order["issued_ns"]),
                          arrival_to_fill_market_lot_seconds=qty*_clock_seconds(market-order["available_ns"]),
                          market_to_observed_lot_seconds=qty*_clock_seconds(at-market))
            if market<=order["available_ns"]:
                raise ArithmeticError("execution before order arrival")
            order["filled"]+=qty
            if order["filled"]>order["requested"]:
                raise ArithmeticError("filled beyond accepted amount")
            entries.append({"stream":key,"side":order["side"],"observed_ns":str(at),**values})
    rows=[]
    for key,stream in sorted(streams.items()):
        terminal=_latest(contexts,key,final,inclusive=True)
        usable=_fresh(terminal,final,_max_age(signals,stream),applied)
        for side in ("buy","sell"):
            subset=[v for v in entries if v["stream"]==key and v["side"]==side]
            os=[v for v in orders.values() if v["key"]==key and v["side"]==side]
            flow={k:sum(v[k] for v in subset) for k in FLOW_KEYS}
            accepted=sum(v["requested"] for v in os)
            remaining=accepted-flow["executed_lots"]
            known=remaining if usable else 0
            cost=sum(_sign(side)*(v["requested"]-v["filled"])*(_mid(terminal[2])-v["decision"]) for v in os) if usable else 0
            rows.append({"stream_id":key,"side":side,"accepted_lots":accepted,**flow,
                         "residual_lots":remaining,"residual_marked_lots":known,
                         "residual_unmarked_lots":remaining-known,
                         "residual_known_opportunity_half_cents":cost,
                         "residual_mark_status":"not_needed" if not remaining else "observed_fresh" if usable else "unavailable",
                         "complete_implementation_shortfall_half_cents":flow["executed_shortfall_half_cents"]+cost if known==remaining else None})
    totals=Counter()
    keys=(*FLOW_KEYS,"accepted_lots","residual_lots","residual_marked_lots","residual_unmarked_lots",
          "residual_known_opportunity_half_cents")
    for row in rows:
        totals.update({k:row[k] for k in keys})
    summary=witness.receipt["paper_summary_at_last_engine_event"]
    for side in ("buy","sell"):
        k=f"principal_{side}_cents"
        if sum(r["execution_principal_cents"] for r in rows if r["side"]==side)!=summary[k]:
            raise ArithmeticError("principal mismatch")
    if (totals["executed_lots"]!=summary["filled_lots"] or totals["fee_half_cents"]!=2*summary["fees_cents"]
            or totals["accepted_lots"]+summary["rejected_lots"]!=summary["requested_lots"]
            or totals["residual_lots"]!=summary["closed_unfilled_lots"]+summary["open_unfilled_lots"]
            or totals["executed_shortfall_half_cents"]!=sum(totals[k] for k in
                ("decision_to_arrival_half_cents","arrival_to_execution_mid_half_cents","spread_half_cents","fee_half_cents"))):
        raise ArithmeticError("aggregate attribution does not reconcile")
    total={**dict(totals),"native_rejected_lots":summary["rejected_lots"],
           "residual_open_lots":summary["open_unfilled_lots"],"residual_closed_lots":summary["closed_unfilled_lots"],
           "complete_implementation_shortfall_half_cents":None if totals["residual_unmarked_lots"] else
           totals["executed_shortfall_half_cents"]+totals["residual_known_opportunity_half_cents"]}
    return {"totals":total,"instrument_side":rows,"fill_attribution_sha256":sha(entries),
            "fill_attribution_count":len(entries),"source_decision_equals_arrival_by_contract":True},tuple(entries)
