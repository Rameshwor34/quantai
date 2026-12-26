"""Deterministic generated capacity FIFO proxy, independent paper accounting."""
from __future__ import annotations

import heapq
from collections import Counter
from copy import deepcopy

from quantai.quote_stream.model import sha

ACTIVE={"open","partial"}


class Engine:
    def __init__(self,data):
        self.instruments={v["symbol"]:v for v in data["instruments"]}
        self.age=data["max_quote_age_ms"]
        self.initial=data["initial_cash_cents"]
        self.cash=self.initial
        self.positions={s:0 for s in sorted(self.instruments)}
        self.orders={}
        self.latest={}
        self.market_high={}
        self.market_identity={}
        self.pending=[]
        self.trace=[]
        self.counts=Counter()
        self.clock=None
        self.buy=self.sell=self.filled=0
        self.queue_consumed=0
        self.capacity_seen=0
        self.ack_serial=0

    def _reserved(self):
        cash=0
        sells=Counter()
        for order in self.orders.values():
            if order["state"] in ACTIVE:
                remain=order["requested"]-order["filled"]
                if order["side"]=="buy":
                    cash+=remain*order["limit"]
                else:
                    sells[order["symbol"]]+=remain
        return cash,sells

    def _fresh(self,symbol,at):
        q=self.latest.get(symbol)
        return q is not None and 0<=at-q["market_ms"]<=self.age

    def _open(self,order):
        return order["state"] in ACTIVE

    def _record(self,at,kind,outcome,**values):
        self.counts[outcome]+=1
        self.trace.append({"at_ms":at,"kind":kind,"outcome":outcome,**values})

    def _internal(self,at,kind,order_id):
        order=self.orders[order_id]
        if kind=="ack":
            if order["state"]!="pending":
                raise ArithmeticError("unexpected pending acknowledgement")
            symbol=order["symbol"]
            reserved,sells=self._reserved()
            why=None
            if not self._fresh(symbol,at):
                why="ack_rejected_missing_or_stale_mark"
            elif order["side"]=="buy" and order["requested"]*order["limit"]>self.cash-reserved:
                why="ack_rejected_cash"
            elif order["side"]=="sell" and order["requested"]>self.positions[symbol]-sells[symbol]:
                why="ack_rejected_inventory"
            if why is not None:
                order["state"]="rejected"
                self._record(at,kind,why,order_id=order_id)
                return
            self.ack_serial+=1
            order.update(state="open",ack_ms=at,priority=self.ack_serial)
            self._record(at,kind,"acknowledged",order_id=order_id)
        else:
            if self._open(order):
                order["state"]="cancelled"
                self._record(at,kind,"cancel_effective",order_id=order_id,
                             cancelled_lots=order["requested"]-order["filled"])
            else:
                self._record(at,kind,"cancel_race_already_terminal",order_id=order_id)

    def _advance(self,at):
        while self.pending and self.pending[0][0]<=at:
            when,_,_,kind,order_id=heapq.heappop(self.pending)
            self._internal(when,kind,order_id)
            self._check()
        self.clock=at

    def _check(self):
        reserve,sells=self._reserved()
        if (not 0<=reserve<=self.cash or any(v<0 for v in self.positions.values())
                or any(sells[k]>self.positions[k] for k in sells)
                or self.cash!=self.initial-self.buy+self.sell):
            raise ArithmeticError("paper proxy accounting or reservation invariant failed")
        if self.filled!=sum(o["filled"] for o in self.orders.values()):
            raise ArithmeticError("fill quantity does not reconcile")

    def _quote(self,e):
        symbol=e["symbol"]
        at=e["at_ms"]
        market=e["market_ms"]
        if e["source"]!=self.instruments[symbol]["source"]:
            self._record(at,"quote","wrong_source_ignored")
            return
        if market>at:
            self.latest[symbol]=None
            self._record(at,"quote","future_quote_quarantined")
            return
        identity=sha({k:v for k,v in e.items() if k!="at_ms"})
        key=(symbol,market)
        if key in self.market_identity:
            if self.market_identity[key]==identity:
                self._record(at,"quote","duplicate_quote_ignored")
            else:
                self.latest[symbol]=None
                self._record(at,"quote","conflicting_quote_quarantined")
            return
        if market<=self.market_high.get(symbol,-1):
            self.latest[symbol]=None
            self._record(at,"quote","out_of_order_quote_quarantined")
            return
        self.market_identity[key]=identity
        self.market_high[symbol]=market
        if e["bid_cents"]>e["ask_cents"] or at-market>self.age:
            self.latest[symbol]=None
            self._record(at,"quote","crossed_or_stale_quote_quarantined")
            return
        self.latest[symbol]=deepcopy(e)
        used={"buy":0,"sell":0}
        ahead={"buy":0,"sell":0}
        caps={"buy":e["ask_capacity_lots"],"sell":e["bid_capacity_lots"]}
        self.capacity_seen+=sum(caps.values())
        fills=[]
        for order in sorted((o for o in self.orders.values() if self._open(o)),key=lambda o:o["priority"]):
            if order["symbol"]!=symbol or market<=order["ack_ms"]:
                continue
            side=order["side"]
            price=e["ask_cents"] if side=="buy" else e["bid_cents"]
            if (side=="buy" and price>order["limit"]) or (side=="sell" and price<order["limit"]):
                continue
            waiting=min(caps[side],order["ahead_remaining"])
            order["ahead_remaining"]-=waiting
            caps[side]-=waiting
            ahead[side]+=waiting
            self.queue_consumed+=waiting
            qty=min(caps[side],order["requested"]-order["filled"])
            if not qty:
                continue
            if order["ahead_remaining"] or market<=order["ack_ms"]:
                raise ArithmeticError("queue or clock eligibility violation")
            gross=qty*price
            if side=="buy":
                self.cash-=gross
                self.positions[symbol]+=qty
                self.buy+=gross
            else:
                self.cash+=gross
                self.positions[symbol]-=qty
                self.sell+=gross
            self.filled+=qty
            order["filled"]+=qty
            order["state"]="filled" if order["filled"]==order["requested"] else "partial"
            caps[side]-=qty
            used[side]+=qty
            fills.append({"order_id":order["id"],"symbol":symbol,"side":side,"lots":qty,"price_cents":price,
                          "market_ms":market,"ack_ms":order["ack_ms"],"observed_ms":at})
        if used["buy"]+ahead["buy"]>e["ask_capacity_lots"] or used["sell"]+ahead["sell"]>e["bid_capacity_lots"]:
            raise ArithmeticError("side capacity reused")
        self._record(at,"quote","quote_applied",filled=fills,queue_consumed=sum(ahead.values()),
                     buy_capacity_used=used["buy"]+ahead["buy"],sell_capacity_used=used["sell"]+ahead["sell"])

    def apply(self,e):
        at=e["at_ms"]
        if self.clock is not None and at<=self.clock:
            raise ValueError("external observation clock must increase")
        self._advance(at)
        kind=e["kind"]
        if kind=="quote":
            self._quote(e)
        elif kind=="submit":
            if e["order_id"] in self.orders:
                raise ValueError("duplicate submit")
            order={"id":e["order_id"],"symbol":e["symbol"],"side":e["side"],"requested":e["lots"],
                   "limit":e["limit_cents"],"filled":0,"state":"pending","ahead_remaining":e["queue_ahead_lots"],
                   "cancel_requested":False}
            self.orders[e["order_id"]]=order
            heapq.heappush(self.pending,(at+e["ack_latency_ms"],1,len(self.orders),"ack",e["order_id"]))
            self._record(at,kind,"submit_pending_ack",order_id=e["order_id"])
        else:
            o=self.orders.get(e["order_id"])
            if o is None or not self._open(o) or o["cancel_requested"]:
                self._record(at,kind,"cancel_request_refused")
            else:
                o["cancel_requested"]=True
                heapq.heappush(self.pending,(at+e["cancel_latency_ms"],0,len(self.trace),"cancel",e["order_id"]))
                self._record(at,kind,"cancel_pending_effective",order_id=e["order_id"])
        self._check()

    def summary(self):
        cash,sells=self._reserved()
        states=Counter(o["state"] for o in self.orders.values())
        requested=sum(o["requested"] for o in self.orders.values())
        pending=sum(o["requested"] for o in self.orders.values() if o["state"]=="pending")
        rejected=sum(o["requested"] for o in self.orders.values() if o["state"]=="rejected")
        closed=sum(o["requested"]-o["filled"] for o in self.orders.values() if o["state"]=="cancelled")
        opened=sum(o["requested"]-o["filled"] for o in self.orders.values() if self._open(o))
        if requested!=pending+rejected+closed+opened+self.filled:
            raise ArithmeticError("order flow reconciliation failed")
        return {"requested_lots":requested,"pending_ack_lots":pending,"rejected_lots":rejected,
                "filled_lots":self.filled,"cancelled_unfilled_lots":closed,"open_unfilled_lots":opened,
                "cash_cents":self.cash,"holdings_lots":self.positions,"buy_principal_cents":self.buy,
                "sell_principal_cents":self.sell,"reserved_cash_cents":cash,"reserved_sell_lots":sum(sells.values()),
                "queue_proxy_consumed_lots":self.queue_consumed,"applied_capacity_total_lots":self.capacity_seen,
                "order_states":dict(sorted(states.items())),"outcome_counts":dict(sorted(self.counts.items())),
                "trace_sha256":sha(self.trace),"trace_rows":len(self.trace),"pending_internal_events":len(self.pending)}
