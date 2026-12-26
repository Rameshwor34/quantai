"""Generated scenario receipt with independently checked capacity and causal fills."""
from __future__ import annotations

import hashlib
from collections import Counter

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, sha, strict_json

from .engine import Engine
from .model import parse_fixture

MAX_RECEIPT=128*1024


def replay(data,limit=None):
    engine=Engine(data)
    for e in data["events"]:
        if limit is not None and e["at_ms"]>limit:
            break
        engine.apply(e)
    return engine


def check_fills(data,engine):
    quotes={e["at_ms"]:e for e in data["events"] if e["kind"]=="quote"}
    submits={e["order_id"]:e for e in data["events"] if e["kind"]=="submit"}
    streams={i["symbol"]:i["source"] for i in data["instruments"]}
    acknowledged={}
    ahead={k:v["queue_ahead_lots"] for k,v in submits.items()}
    terminal=set()
    filled=Counter()
    total=0
    waits=Counter()
    sides=Counter()
    records=0
    for row in engine.trace:
        at=row["at_ms"]
        if row["outcome"]=="acknowledged":
            key=row["order_id"]
            if at!=submits[key]["at_ms"]+submits[key]["ack_latency_ms"]:
                raise ArithmeticError("ack clock mismatch")
            acknowledged[key]=at
        if row["outcome"]=="cancel_effective":
            terminal.add(row["order_id"])
        if row["outcome"]!="quote_applied":
            continue
        quote=quotes[at]
        if quote["source"]!=streams[quote["symbol"]] or not 0<=at-quote["market_ms"]<=data["max_quote_age_ms"]:
            raise ArithmeticError("applied invalid/stale quote")
        # Independent closed-form allotment by acknowledgement time and
        # original submit time, using prior accepted state and explicit capacity.
        avail={"buy":quote["ask_capacity_lots"],"sell":quote["bid_capacity_lots"]}
        expected=[]
        expected_queue=0
        for key in sorted(acknowledged,key=lambda k:(acknowledged[k],submits[k]["at_ms"])):
            s=submits[key]
            side=s["side"]
            price=quote["ask_cents"] if side=="buy" else quote["bid_cents"]
            if (key in terminal or filled[key]==s["lots"] or s["symbol"]!=quote["symbol"]
                    or quote["market_ms"]<=acknowledged[key] or
                    (side=="buy" and price>s["limit_cents"]) or (side=="sell" and price<s["limit_cents"])):
                continue
            available=avail[side]
            consumed=min(available,ahead[key])
            ahead[key]-=consumed
            expected_queue+=consumed
            allocation=min(max(available-consumed,0),s["lots"]-filled[key])
            avail[side]=available-consumed-allocation
            if allocation:
                expected.append((key,allocation,price))
        actual=[(f["order_id"],f["lots"],f["price_cents"]) for f in row["filled"]]
        if (actual!=expected or expected_queue!=row["queue_consumed"]
                or quote["ask_capacity_lots"]-avail["buy"]!=row["buy_capacity_used"]
                or quote["bid_capacity_lots"]-avail["sell"]!=row["sell_capacity_used"]):
            raise ArithmeticError("independent FIFO/queue allocation disagrees")
        used=Counter()
        for f in row["filled"]:
            key=f["order_id"]
            s=submits[key]
            side=s["side"]
            if (key in terminal or f["symbol"]!=s["symbol"] or f["symbol"]!=quote["symbol"]
                    or f["side"]!=side or key not in acknowledged or f["ack_ms"]!=acknowledged[key]
                    or f["market_ms"]!=quote["market_ms"] or f["observed_ms"]!=at or f["market_ms"]<=f["ack_ms"]):
                raise ArithmeticError("noncausal, cross-symbol or terminal fill")
            price=quote["ask_cents"] if side=="buy" else quote["bid_cents"]
            if (price!=f["price_cents"] or (side=="buy" and price>s["limit_cents"])
                    or (side=="sell" and price<s["limit_cents"])):
                raise ArithmeticError("fill price/limit differs from declared capacity quote")
            used[side]+=f["lots"]
            filled[key]+=f["lots"]
            if filled[key]>s["lots"]:
                raise ArithmeticError("overfill")
            sides[side]+=f["lots"]
            waits["submit_to_ack_lot_ms"]+=(f["ack_ms"]-s["at_ms"])*f["lots"]
            waits["ack_to_market_lot_ms"]+=(f["market_ms"]-f["ack_ms"])*f["lots"]
            waits["market_to_observed_lot_ms"]+=(at-f["market_ms"])*f["lots"]
            total+=f["lots"]
            records+=1
        if (not used["buy"]<=row["buy_capacity_used"]<=quote["ask_capacity_lots"]
                or not used["sell"]<=row["sell_capacity_used"]<=quote["bid_capacity_lots"]
                or row["queue_consumed"]!=row["buy_capacity_used"]+row["sell_capacity_used"]-sum(used.values())):
            raise ArithmeticError("independent side capacity reconciliation fails")
    summary=engine.summary()
    if total!=summary["filled_lots"] or summary["queue_proxy_consumed_lots"]!=sum(
            r.get("queue_consumed",0) for r in engine.trace):
        raise ArithmeticError("independent fill/queue total mismatch")
    return {"explicit_fill_records":records,"buy_filled_lots":sides["buy"],"sell_filled_lots":sides["sell"],
            "quantity_weighted_ms":{k:waits[k] for k in ("submit_to_ack_lot_ms","ack_to_market_lot_ms","market_to_observed_lot_ms")},
            "causal_symbol_and_capacity_reconciled":True,"independent_fifo_queue_reconciled":True}


def study(data):
    parse_fixture(data)
    cut=data["cutoff_ms"]
    pre=replay(data,cut)
    whole=replay(data)
    pre_summary=pre.summary()
    full_summary=whole.summary()
    if pre.trace!=whole.trace[:len(pre.trace)]:
        raise ArithmeticError("future append changed earlier generated event trace")
    a,b=check_fills(data,pre),check_fills(data,whole)
    body={"schema":"quantai.paper-microstructure.receipt.v1","scope":"Standalone generated top-of-book capacity/queue proxy; no venue, actual orders, realistic fill probability, market impact, real fees or execution.",
          "fixture_sha256":sha(data),"cutoff_ms":cut,
          "clock_contract":"integer synthetic milliseconds; internal cancel effective before ack at ties, before external observation; source market event strictly after acknowledgement",
          "queue_contract":"hypothetical per-order queue-ahead lots consumed once against eligible arriving opposite-side capacity; FIFO acknowledgement priority; no reuse or real exchange claim",
          "cash_contract":"integer fictional cash and inventory, no actual fees; reserve buy limit notional and sell lots at ack",
          "prefix":pre_summary,"full":full_summary,"prefix_fill_audit":a,"full_fill_audit":b,
          "future_append_prefix_equal":True,"real_matching_engine_claimed":False,"actual_execution_implemented":False}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(data):
    raw=canonical(study(data))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("microstructure receipt exceeds bound")
    return raw


def verify_receipt(path,expected,data):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(data):
        raise ValueError("receipt pin or exact recomputation mismatch")
    return strict_json(raw,maximum=MAX_RECEIPT)
