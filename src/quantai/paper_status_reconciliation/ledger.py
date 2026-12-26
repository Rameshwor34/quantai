"""Independent per-venue known-prefix accounting; no transfers or cross-venue netting."""
from __future__ import annotations

from collections import Counter

TERMINAL={"executed","cancel","reject","expire"}


def reconstruct(venue,events):
    orders={}
    cash=venue["initial_cash_cents"]
    holdings={s:0 for s in venue["symbols"]}
    principal_buy=principal_sell=fees=0
    for e in events:
        k=e["order_id"]
        kind=e["kind"]
        o=orders.get(k)
        if kind=="submit":
            if o is not None or e["symbol"] not in holdings:
                raise ValueError("duplicate or unknown instrument submit")
            if any(v["intent_id"]==e["intent_id"] for v in orders.values()):
                raise ValueError("duplicate logical intent within venue")
            orders[k]={"intent_id":e["intent_id"],"symbol":e["symbol"],"side":e["side"],
                       "requested":e["lots"],"limit":e["limit_cents"],"accepted":0,"filled":0,"state":"submit"}
            continue
        if o is None or o["state"] in TERMINAL:
            raise ValueError("venue lifecycle contradiction")
        if kind=="ack":
            if o["state"]!="submit":
                raise ValueError("ack out of lifecycle")
            o["accepted"]=o["requested"]
        elif kind=="reject":
            if o["state"]!="submit":
                raise ValueError("reject cannot follow acceptance")
        elif kind in {"cancel","expire"}:
            if o["state"] not in {"ack","partial"}:
                raise ValueError("terminal remainder not accepted")
        elif kind in {"partial","executed"}:
            if o["state"] not in {"ack","partial"}:
                raise ValueError("fill before acknowledgement")
            remaining=o["accepted"]-o["filled"]
            qty=e["lots"]
            if qty>remaining or (kind=="executed")!=(qty==remaining):
                raise ValueError("fill label/cumulative quantity contradicts acceptance")
            sym=o["symbol"]
            gross=e["gross_cents"]
            if gross!=qty*e["price_cents"]:
                raise ValueError("principal mismatch")
            fee=e["fee_cents"]
            if o["side"]=="buy":
                if e["price_cents"]>o["limit"] or cash<gross+fee:
                    raise ValueError("venue buy limit or isolated cash breached")
                cash-=gross+fee
                holdings[sym]+=qty
                principal_buy+=gross
            else:
                if e["price_cents"]<o["limit"] or holdings[sym]<qty or fee>gross:
                    raise ValueError("venue sell limit or inventory breached")
                cash+=gross-fee
                holdings[sym]-=qty
                principal_sell+=gross
            fees+=fee
            o["filled"]+=qty
        else:
            raise ValueError("unsupported venue lifecycle")
        o["state"]=kind
    requested=sum(o["requested"] for o in orders.values())
    accepted=sum(o["accepted"] for o in orders.values())
    filled=sum(o["filled"] for o in orders.values())
    unack=sum(o["requested"] for o in orders.values() if o["state"]=="submit")
    rejected=sum(o["requested"] for o in orders.values() if o["state"]=="reject")
    opened=sum(o["accepted"]-o["filled"] for o in orders.values() if o["state"] in {"ack","partial"})
    closed=sum(o["accepted"]-o["filled"] for o in orders.values() if o["state"] in {"cancel","expire"})
    if (requested!=accepted+unack+rejected or accepted!=filled+opened+closed
            or cash!=venue["initial_cash_cents"]-principal_buy+principal_sell-fees):
        raise ArithmeticError("independent venue ledger conservation failed")
    return {"requested_lots":requested,"accepted_lots":accepted,"filled_lots":filled,
            "unacknowledged_lots":unack,"rejected_lots":rejected,"open_residual_lots":opened,
            "closed_residual_lots":closed,"cash_cents":cash,"holdings_lots":holdings,
            "principal_buy_cents":principal_buy,"principal_sell_cents":principal_sell,"fees_cents":fees,
            "state_counts":dict(sorted(Counter(o["state"] for o in orders.values()).items()))},orders


def audit_prefix(venue,events,ledger):
    """Independent explicit event aggregation, separate from lifecycle state transitions."""
    if [e["sequence"] for e in events]!=list(range(1,len(events)+1)) or len({e["event_id"] for e in events})!=len(events):
        raise ArithmeticError("known prefix event identity or sequence duplicated")
    submits={e["order_id"]:e for e in events if e["kind"]=="submit"}
    ack={e["order_id"] for e in events if e["kind"]=="ack"}
    rejected={e["order_id"] for e in events if e["kind"]=="reject"}
    fills=[e for e in events if e["kind"] in {"partial","executed"}]
    positions=Counter({s:0 for s in venue["symbols"]})
    principal=Counter()
    for e in fills:
        original=submits[e["order_id"]]
        principal[original["side"]]+=e["gross_cents"]
        positions[original["symbol"]]+=e["lots"]*(1 if original["side"]=="buy" else -1)
    fee=sum(e["fee_cents"] for e in fills)
    expected={"requested_lots":sum(e["lots"] for e in submits.values()),
              "accepted_lots":sum(submits[k]["lots"] for k in ack),
              "rejected_lots":sum(submits[k]["lots"] for k in rejected),
              "filled_lots":sum(e["lots"] for e in fills),
              "principal_buy_cents":principal["buy"],"principal_sell_cents":principal["sell"],
              "fees_cents":fee,"cash_cents":venue["initial_cash_cents"]-principal["buy"]+principal["sell"]-fee,
              "holdings_lots":dict(positions)}
    if any(ledger[k]!=v for k,v in expected.items()):
        raise ArithmeticError("independent venue prefix quantity/cash/fee audit disagrees")
    return True
