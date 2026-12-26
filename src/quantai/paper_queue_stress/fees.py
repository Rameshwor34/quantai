"""Ex-post fixed-fill fictional fee overlay and independent feasibility audit."""
from __future__ import annotations

from collections import Counter

from quantai.quote_stream.model import sha


def audit_fees(data,engine,fee):
    """Do not modify native zero-fee fills. Flag if fee-aware feasibility fails."""
    intents={r["order_id"]:r for r in data["events"] if r["kind"]=="submit"}
    symbols=sorted(i["symbol"] for i in data["instruments"])
    holdings={s:0 for s in symbols}
    cash=data["initial_cash_cents"]
    active={}
    buy=sell=fee_total=0
    fee_buys=fee_sells=0
    by_symbol={s:Counter() for s in symbols}
    trace=[]
    violations=Counter()

    def reserve():
        return sum((intents[k]["limit_cents"]+fee)*remain for k,remain in active.items()
                   if intents[k]["side"]=="buy")

    for row in engine.trace:
        outcome=row["outcome"]
        point=[]
        if outcome=="acknowledged":
            key=row["order_id"]
            active[key]=intents[key]["lots"]
        elif outcome=="cancel_effective":
            key=row["order_id"]
            if active.get(key)!=row["cancelled_lots"]:
                raise ArithmeticError("native cancellation residual mismatch")
            del active[key]
        for f in row.get("filled",[]):
            key,symbol,side=f["order_id"],f["symbol"],f["side"]
            if key not in active or f["lots"]>active[key]:
                raise ArithmeticError("fill without known independent reservation")
            qty=f["lots"]
            total=qty*f["price_cents"]
            charge=qty*fee
            active[key]-=qty
            if active[key]==0:
                del active[key]
            if side=="buy":
                buy+=total
                fee_buys+=charge
                cash-=total+charge
                holdings[symbol]+=qty
            else:
                sell+=total
                fee_sells+=charge
                cash+=total-charge
                holdings[symbol]-=qty
                if charge>total:
                    point.append("sell_fee_exceeds_principal")
            fee_total+=charge
            by_symbol[symbol][side+"_lots"]+=qty
            by_symbol[symbol][side+"_principal_cents"]+=total
            by_symbol[symbol]["fee_cents"]+=charge
            if cash<0:
                point.append("negative_fee_adjusted_cash")
            if reserve()>cash:
                point.append("insufficient_fee_adjusted_buy_reserve")
            if holdings[symbol]<0:
                point.append("inventory_reserve_breach")
        reserved=reserve()
        sells=Counter()
        for key,remain in active.items():
            if intents[key]["side"]=="sell":
                sells[intents[key]["symbol"]]+=remain
        if cash<0:
            point.append("negative_fee_adjusted_cash")
        if reserved>cash:
            point.append("insufficient_fee_adjusted_buy_reserve")
        if any(holdings[k]<0 or sells[k]>holdings[k] for k in symbols):
            point.append("inventory_reserve_breach")
        labels=sorted(set(point))
        violations.update(labels)
        trace.append({"at_ms":row["at_ms"],"outcome":outcome,
                      "hypothetical_fee_cash_cents":cash,"fee_reserve_cents":reserved,"violations":labels})
    native=engine.summary()
    if (buy!=native["buy_principal_cents"] or sell!=native["sell_principal_cents"]
            or holdings!=native["holdings_lots"] or fee_total!=fee*native["filled_lots"]
            or cash!=native["cash_cents"]-fee_total or cash!=data["initial_cash_cents"]-buy+sell-fee_total):
        raise ArithmeticError("fee overlay differs from native principal/quantity conservation")
    if fee_buys+fee_sells!=fee_total:
        raise ArithmeticError("side fee sum mismatch")
    rows=[{"symbol":s,**{k:by_symbol[s][k] for k in ("buy_lots","sell_lots","buy_principal_cents","sell_principal_cents","fee_cents")}}
          for s in symbols]
    if (sum(r["fee_cents"] for r in rows)!=fee_total or
            any(r["buy_lots"]-r["sell_lots"]!=holdings[r["symbol"]] for r in rows)):
        raise ArithmeticError("per-instrument fee/quantity conservation mismatch")
    feasible=not violations
    return {"assumed_fee_cents_per_filled_lot":fee,"mechanical_fee_total_cents":fee_total,
            "buy_fees_cents":fee_buys,"sell_fees_cents":fee_sells,
            "mechanical_cash_if_same_fills_cents":cash,
            "fee_aware_feasible_on_same_trace":feasible,
            "fee_aware_ledger":({"cash_cents":cash,"holdings_lots":holdings,"buy_reserve_cents":reserve()}
                                if feasible else None),
            "violation_counts":dict(sorted(violations.items())),
            "first_violation_observation_ms":next((r["at_ms"] for r in trace if r["violations"]),None),
            "instrument_aggregate":rows,"fee_trace_sha256":sha(trace),"exact_conservation":True},tuple(trace)
