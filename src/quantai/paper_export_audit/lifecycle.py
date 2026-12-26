"""Explicit sequence, idempotent source rows, lifecycle state and exact ledger."""
from __future__ import annotations

from collections import Counter

from quantai.quote_stream.model import clock, sha

from .model import parse_export

TERMINAL={"executed","cancelled","rejected","expired"}


def reconstruct(data):
    parse_export(data)
    seen_id={}
    seen_sequence={}
    unique=[]
    duplicate=0
    for row in data["rows"]:
        event_id,seq=row["event_id"],row["sequence"]
        if event_id in seen_id:
            if seen_id[event_id]!=row:
                raise ValueError("conflicting export event identifier")
            duplicate+=1
            continue
        if seq in seen_sequence:
            raise ValueError("conflicting source sequence")
        seen_id[event_id]=row
        seen_sequence[seq]=event_id
        unique.append(row)
    last_seq=last_at=None
    for row in unique:
        seq=row["sequence"]
        at=clock(row["source_at"])[0]
        if last_seq is not None and (seq<=last_seq or at<last_at):
            raise ValueError("nonmonotone source sequence or clock")
        last_seq,last_at=seq,at
    # Never reorder late records to repair a missing sequence. Keep only
    # exact contiguous known prefix and count the remainder as quarantined.
    known=[]
    for row in unique:
        if row["sequence"]!=len(known)+1:
            break
        known.append(row)
    complete=(data["coverage"]=="complete" and len(known)==data["last_expected_sequence"])
    orders={}
    cash=data["initial_cash_cents"]
    positions={k:0 for k in data["symbols"]}
    principal_buy=principal_sell=fees=0
    count=Counter()
    for row in known:
        kind=row["kind"]
        key=row["order_id"]
        order=orders.get(key)
        count[kind]+=1
        if kind=="submit":
            if order is not None:
                raise ValueError("duplicate order submit has distinct event identity")
            orders[key]={"symbol":row["symbol"],"side":row["side"],"requested":row["lots"],
                         "limit":row["limit_cents"],"accepted":0,"filled":0,"state":"submitted"}
            continue
        if order is None or order["state"] in TERMINAL:
            raise ValueError("lifecycle event lacks open known predecessor")
        if kind=="ack":
            if order["state"]!="submitted":
                raise ValueError("ack requires just-submitted order")
            order["accepted"]=order["requested"]
            order["state"]="acknowledged"
        elif kind=="reject":
            if order["state"]!="submitted":
                raise ValueError("reject requires unacknowledged order")
            order["state"]="rejected"
        elif kind in {"cancel","expire"}:
            if order["state"] not in {"acknowledged","partial"}:
                raise ValueError("terminal remainder event requires accepted order")
            order["state"]="cancelled" if kind=="cancel" else "expired"
        else:
            if order["state"] not in {"acknowledged","partial"}:
                raise ValueError("fill requires acknowledged order")
            quantity=row["lots"]
            remaining=order["accepted"]-order["filled"]
            if quantity>remaining or (kind=="executed")!=(quantity==remaining):
                raise ValueError("partial/executed label inconsistent with explicit remaining quantity")
            symbol,side=order["symbol"],order["side"]
            price,gross,fee=row["price_cents"],row["gross_cents"],row["fee_cents"]
            if side=="buy":
                if price>order["limit"] or gross+fee>cash:
                    raise ValueError("buy violates limit or available cash")
                cash-=gross+fee
                positions[symbol]+=quantity
                principal_buy+=gross
            else:
                if price<order["limit"] or quantity>positions[symbol] or fee>gross:
                    raise ValueError("sell violates limit, holdings or fee bound")
                cash+=gross-fee
                positions[symbol]-=quantity
                principal_sell+=gross
            fees+=fee
            order["filled"]+=quantity
            order["state"]=kind
    requested=sum(v["requested"] for v in orders.values())
    accepted=sum(v["accepted"] for v in orders.values())
    executed=sum(v["filled"] for v in orders.values())
    rejected=sum(v["requested"] for v in orders.values() if v["state"]=="rejected")
    pending=sum(v["requested"] for v in orders.values() if v["state"]=="submitted")
    closed=sum(v["accepted"]-v["filled"] for v in orders.values() if v["state"] in {"cancelled","expired"})
    opened=sum(v["accepted"]-v["filled"] for v in orders.values() if v["state"] in {"acknowledged","partial"})
    if requested!=accepted+rejected+pending or accepted!=executed+closed+opened:
        raise ArithmeticError("neutral quantity accounting mismatch")
    if cash!=data["initial_cash_cents"]-principal_buy+principal_sell-fees:
        raise ArithmeticError("neutral cash reconciliation mismatch")
    aggregate={"requested_lots":requested,"accepted_lots":accepted,"executed_lots":executed,
               "rejected_lots":rejected,"unacknowledged_lots":pending,"closed_unfilled_lots":closed,
               "open_accepted_unfilled_lots":opened,"cash_cents":cash,"holdings_lots":positions,
               "principal_buy_cents":principal_buy,"principal_sell_cents":principal_sell,"fees_cents":fees,
               "order_states":dict(sorted(Counter(v["state"] for v in orders.values()).items())),
               "explicit_event_counts":{k:count[k] for k in sorted(count)}}
    return {"raw_rows":len(data["rows"]),"unique_rows":len(unique),"idempotent_duplicate_rows":duplicate,
            "contiguous_prefix_rows":len(known),"quarantined_after_gap_rows":len(unique)-len(known),
            "first_missing_sequence":None if len(known)==data["last_expected_sequence"] else len(known)+1,
            "declared_complete":data["coverage"]=="complete","coverage_complete":complete,
            "known_prefix":aggregate,"full_export_totals":aggregate if complete else None,
            "contiguous_source_trace_sha256":sha(known)},tuple(known)
