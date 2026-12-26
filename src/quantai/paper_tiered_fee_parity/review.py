"""Exact native witness checks and per-order cumulative fee fixed-fill attribution."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper.model import seconds
from quantai.paper.orders import OPEN_STATES
from quantai.paper.simulator import PaperEngine
from quantai.quote_stream.model import canonical, sha

from .model import project


def charge(gross,rule):
    if gross==0:
        return 0
    return max(rule["min_order_cents"],(gross*rule["rate_bps"]+9999)//10000)


def native_witness(data):
    fixture,by=project(data)
    engine=PaperEngine(fixture.instruments,fixture.policy)
    intents={}
    cumulative_units=Counter()
    trace=[]
    for row,event in zip(data["events"],fixture.events,strict=True):
        if row["kind"]=="submit":
            intents[row["order_id"]]=row
        result=engine.apply(event)
        used=Counter()
        for f in result["fills"]:
            intent=intents[f["order_id"]]
            symbol=f["symbol"]
            lot=by[symbol]["lot_units"]
            side=f["side"]
            units=f["lots"]*lot
            if (row["kind"]!="quote" or row["symbol"]!=symbol or intent["symbol"]!=symbol or intent["side"]!=side
                    or row["event_at"]<=intent["at"] or seconds(row["at"])-seconds(row["event_at"])>data["max_quote_age_seconds"]):
                raise ArithmeticError("native fill violates independent source scope/clock")
            bookprice=row["ask_unit_cents"] if side=="buy" else row["bid_unit_cents"]
            cap=row["ask_units"] if side=="buy" else row["bid_units"]
            used[side]+=units
            cumulative_units[f["order_id"]]+=units
            if cumulative_units[f["order_id"]]>intent["units"]:
                raise ArithmeticError("native cumulative source quantity exceeds requested units")
            if (f["price_cents"]!=bookprice*lot or f["gross_cents"]!=units*bookprice or used[side]>cap
                    or f["fee_cents"]!=0 or (side=="buy" and bookprice>intent["limit_unit_cents"])
                    or (side=="sell" and bookprice<intent["limit_unit_cents"])):
                raise ArithmeticError("native fill violates independent lot/tick/price/capacity arithmetic")
        if result["result"]=="stale_quote" and result["fills"]:
            raise ArithmeticError("stale generated quote filled")
        trace.append({"at":row["at"],"result":result,"active":{o.order_id:o.remaining for o in engine.orders.values()
                        if o.state in OPEN_STATES},"cash":engine.ledger.cash,"holdings":dict(engine.ledger.holdings)})
    return fixture,by,intents,trace,engine.summary()


def overlay(data,by,intents,trace,native,scenario):
    fee_by=scenario["fee_by_symbol_side"]
    cash=data["initial_cash_cents"]
    holdings=Counter({s:0 for s in by})
    gross=Counter()
    fees=Counter()
    sides=Counter()
    units=Counter()
    by_symbol={s:Counter() for s in by}
    violations=Counter()
    points=[]
    fill_fees=[]
    peak_reserved=0
    def reserve(active):
        total=0
        for k,remaining in active.items():
            i=intents[k]
            if i["side"]!="buy":
                continue
            notional=remaining*by[i["symbol"]]["lot_units"]*i["limit_unit_cents"]
            rule=fee_by[i["symbol"]]["buy"]
            total+=notional+charge(gross[k]+notional,rule)-fees[k]
        return total
    for row in trace:
        for f in row["result"]["fills"]:
            k,symbol,side=f["order_id"],f["symbol"],f["side"]
            unit=f["lots"]*by[symbol]["lot_units"]
            principal=f["gross_cents"]
            rule=fee_by[symbol][side]
            gross[k]+=principal
            fee=charge(gross[k],rule)-fees[k]
            if fee<0:
                raise ArithmeticError("negative cumulative fee increment")
            fees[k]+=fee
            sides[side]+=principal
            units[(symbol,side)]+=unit
            by_symbol[symbol][side+"_units"]+=unit
            by_symbol[symbol][side+"_principal_cents"]+=principal
            by_symbol[symbol][side+"_fee_cents"]+=fee
            holdings[symbol]+=unit if side=="buy" else -unit
            cash+=(-principal if side=="buy" else principal)-fee
            if side=="sell" and fee>principal:
                violations["incremental_sell_fee_exceeds_fill_principal"]+=1
            if cash<0:
                violations["negative_cash_after_fill"]+=1
            fill_fees.append({"at":row["at"],"symbol":symbol,"side":side,"units":unit,
                              "principal_cents":principal,"incremental_fee_cents":fee})
        reserve_total=reserve(row["active"])
        peak_reserved=max(peak_reserved,reserve_total)
        if cash<reserve_total:
            violations["insufficient_fee_adjusted_buy_reserve"]+=1
        sell_reserve=Counter()
        for key,remaining in row["active"].items():
            i=intents[key]
            if i["side"]=="sell":
                sell_reserve[i["symbol"]]+=remaining*by[i["symbol"]]["lot_units"]
        if any(v<0 for v in holdings.values()) or any(sell_reserve[s]>holdings[s] for s in by):
            violations["inventory_or_sell_reserve_breach"]+=1
        if (cash!=row["cash"]-sum(fees.values())
                or any(holdings[s]!=row["holdings"].get(s,0)*by[s]["lot_units"] for s in by)):
            raise ArithmeticError("fee and source-unit prefix conservation differs from native")
        points.append({"at":row["at"],"fee_adjusted_cash_cents":cash,"buy_reserve_cents":reserve_total,
                       "fee_total_cents":sum(fees.values())})
    total=sum(fees.values())
    if (sides["buy"]!=native["principal_buy_cents"] or sides["sell"]!=native["principal_sell_cents"]
            or cash!=data["initial_cash_cents"]-sides["buy"]+sides["sell"]-total
            or any(v!=charge(gross[k],fee_by[intents[k]["symbol"]][intents[k]["side"]]) for k,v in fees.items())):
        raise ArithmeticError("independent terminal fee/principal conservation differs")
    per_symbol=[{"symbol":k,**{field:by_symbol[k][field] for field in
                 ("buy_units","sell_units","buy_principal_cents","sell_principal_cents","buy_fee_cents","sell_fee_cents")}}
                for k in sorted(by)]
    if sum(x["buy_fee_cents"]+x["sell_fee_cents"] for x in per_symbol)!=total:
        raise ArithmeticError("per-symbol/side attribution differs")
    return {"scenario_id":scenario["id"],"total_cumulative_order_fee_cents":total,
            "filled_order_count":len(gross),"fees_on_unfilled_orders_cents":0,"mechanical_same_fill_cash_cents":cash,
            "peak_buy_reserve_cents":peak_reserved,"by_symbol_side":per_symbol,"incremental_fill_fee_trace":fill_fees,
            "exact_native_prefix_conservation":True,"fee_aware_same_fill_feasible":not violations,
            "fee_aware_ledger":None if violations else {"cash_cents":cash,"holdings_source_units":dict(sorted(holdings.items()))},
            "violation_counts":dict(sorted(violations.items())),"prefix_commitment_sha256":sha(points)}


def study(data,fixture_pin):
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent source fixture differs")
    fixture,by,intents,trace,native=native_witness(data)
    rows=[overlay(data,by,intents,trace,native,s) for s in data["fee_scenarios"]]
    body={"schema":"quantai.generated-tiered-fee-parity.receipt.v1","scope":"offline generated unit/lot parity and fixed-fill fee counterfactual",
          "fixture_file_sha256":fixture_pin,"native_fixture_sha256":sha(fixture.document()),"native_trace_sha256":sha(trace),
          "native_summary":native,"contract_specifications":data["instruments"],"fee_scenarios":rows,
          "stale_quote_no_fills_verified":native["stale_quotes"]>0,"recomputed_fee_aware_matching":False,
          "actual_execution_or_liquidity_inferred":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
