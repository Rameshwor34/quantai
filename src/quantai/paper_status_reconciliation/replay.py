"""Per-venue reconciliation, contradiction quarantine and review-only failover."""
from __future__ import annotations

import hashlib
from collections import Counter
from copy import deepcopy

from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import NS, canonical, clock, sha, strict_json

from .ledger import TERMINAL, audit_prefix, reconstruct
from .model import parse_fixture

MAX_RECEIPT=256*1024


class Venue:
    def __init__(self,config):
        self.config=deepcopy(config)
        self.known=[]
        self.by_sequence={}
        self.by_event={}
        self.high=0
        self.tainted=False
        self.watermark=None
        self.counts=Counter()
        self.ledger,self.orders=reconstruct(config,[])

    def _result(self,label):
        self.counts[label]+=1
        return label

    def apply(self,frame):
        at=clock(frame["observed_at"])[0]
        if frame["epoch"]!=self.config["epoch"]:
            self.tainted=True
            return self._result("epoch_mismatch_quarantine")
        if self.tainted:
            return self._result("venue_contradiction_quarantine")
        if frame["kind"]=="watermark":
            ns=clock(frame["source_at"])[0]
            last=clock(self.known[-1]["source_at"])[0] if self.known else None
            if (ns>at or (last is not None and ns<last) or frame["through_sequence"]!=len(self.known)
                    or self.high>len(self.known) or (self.watermark is not None and ns<self.watermark)):
                return self._result("watermark_refused_incomplete_or_inconsistent")
            self.watermark=ns
            return self._result("watermark_observed")
        rows=[frame["event"]] if frame["kind"]=="status" else frame["events"]
        # Remember exact claims even when out of order; a contradiction in
        # the same declared source epoch is never silently repaired later.
        staged_seq=deepcopy(self.by_sequence)
        staged_id=deepcopy(self.by_event)
        for row in rows:
            seq=row["sequence"]
            eid=row["event_id"]
            if ((seq in staged_seq and staged_seq[seq]!=row) or (eid in staged_id and staged_id[eid]!=row)):
                self.tainted=True
                return self._result("conflicting_source_claim_quarantine")
            staged_seq[seq]=row
            staged_id[eid]=row
        self.by_sequence,self.by_event=staged_seq,staged_id
        self.high=max(self.high,max(r["sequence"] for r in rows))
        if any(clock(r["source_at"])[0]>at for r in rows):
            return self._result("future_source_claim_refused")
        if len(rows)==1 and frame["kind"]=="status" and rows[0]["sequence"]<=len(self.known):
            return self._result("idempotent_source_redelivery")
        if any(r["sequence"]!=len(self.known)+i for i,r in enumerate(rows,1)):
            return self._result("noncontiguous_source_refused")
        times=[clock(r["source_at"])[0] for r in rows]
        if self.watermark is not None and times[0]<=self.watermark:
            self.tainted=True
            return self._result("source_claim_contradicts_watermark_quarantine")
        if ((self.known and times[0]<clock(self.known[-1]["source_at"])[0])
                or any(a>b for a,b in zip(times,times[1:],strict=False))):
            self.tainted=True
            return self._result("reversed_source_clock_quarantine")
        candidate=self.known+deepcopy(rows)
        try:
            ledger,orders=reconstruct(self.config,candidate)
        except ValueError:
            self.tainted=True
            return self._result("lifecycle_or_ledger_contradiction_quarantine")
        self.known,self.ledger,self.orders=candidate,ledger,orders
        self.watermark=None
        return self._result("contiguous_recovery_applied" if frame["kind"]=="recover" else "source_event_applied")

    def complete_at(self,at,age):
        return (not self.tainted and self.high==len(self.known) and self.watermark is not None
                and 0<=at-self.watermark<=age)

    def summary(self,at,age):
        complete=self.complete_at(at,age)
        return {"known_source_rows":len(self.known),"highest_claim_sequence":self.high,
                "unreconciled_highwater":max(self.high-len(self.known),0),"contradiction_quarantine":self.tainted,
                "fresh_complete_watermark":complete,"known_prefix_ledger":deepcopy(self.ledger),
                "independent_event_and_ledger_audit":audit_prefix(self.config,self.known,self.ledger),
                "ledger_at_fresh_watermark":deepcopy(self.ledger) if complete else None,
                "outcome_counts":dict(sorted(self.counts.items())),"source_prefix_sha256":sha(self.known)}


def review(frame,venues,at,age):
    source=venues[frame["source_venue"]]
    target=venues[frame["target_venue"]]
    intent=frame["intent_id"]
    matches=[o for o in source.orders.values() if o["intent_id"]==intent]
    other=[o for key,v in venues.items() if key!=frame["source_venue"] for o in v.orders.values() if o["intent_id"]==intent]
    source_certain=source.complete_at(at,age)
    target_certain=target.complete_at(at,age)
    known=matches[0] if len(matches)==1 else None
    # A terminal word in incomplete/contradictory source coverage does not
    # establish cancelled status; do not expose a residual as certain.
    state=("unknown_or_unconfirmed" if not source_certain or known is None else
           "confirmed_terminal" if known["state"] in TERMINAL else "known_nonterminal")
    remaining=known["requested"]-known["filled"] if state=="confirmed_terminal" else None
    conditions={"source_fresh_complete":source_certain,"target_fresh_complete":target_certain,
                "source_terminal_confirmed":state=="confirmed_terminal",
                "logical_intent_unique_across_venues":known is not None and not other,
                "target_no_unacknowledged_or_open_residual":target_certain and
                    target.ledger["unacknowledged_lots"]==target.ledger["open_residual_lots"]==0,
                "target_supports_instrument":known is not None and known["symbol"] in target.config["symbols"]}
    resources=None
    if remaining is not None and target_certain and conditions["target_supports_instrument"]:
        resources=(target.ledger["cash_cents"]>=remaining*known["limit"] if known["side"]=="buy" else
                   target.ledger["holdings_lots"][known["symbol"]]>=remaining)
    conditions["target_isolated_principal_or_inventory_sufficient"]=resources is True
    blocked=[k for k,v in conditions.items() if not v]
    if blocked:
        decision="hold_unknown_or_unmet_review_conditions"
    elif remaining==0:
        decision="no_remaining_intent"
    else:
        decision="eligible_for_manual_review_only"
    return {"wire_sequence":frame["wire_sequence"],"source_status":state,
            "confirmed_terminal_kind":known["state"] if state=="confirmed_terminal" else None,
            "confirmed_requested_residual_lots":remaining,"conditions":conditions,"unmet_conditions":blocked,
            "decision":decision,"actual_reroute_authorized":False,"actual_order_performed":False}


def replay(data,limit=None):
    venues={v["venue"]:Venue(v) for v in data["venues"]}
    age=data["watermark_max_age_seconds"]*NS
    trace=[]
    reviews=[]
    at=0
    for f in data["frames"]:
        if limit is not None and f["wire_sequence"]>limit:
            break
        at=clock(f["observed_at"])[0]
        if f["kind"]=="review":
            result=review(f,venues,at,age)
            reviews.append(result)
            trace.append({"wire_sequence":f["wire_sequence"],"decision":result["decision"],
                          "review_sha256":sha(result)})
        else:
            v=venues[f["venue"]]
            result=v.apply(f)
            trace.append({"wire_sequence":f["wire_sequence"],"venue":f["venue"],"outcome":result,
                          "venue_prefix_sha256":sha(v.known),"contradiction":v.tainted})
    summaries={k:v.summary(at,age) for k,v in sorted(venues.items())}
    return {"wire_rows":len(trace),"venue_summaries":summaries,"failover_reviews":reviews,
            "trace_sha256":sha(trace),"no_cross_venue_netting":True},tuple(trace)


def study(data):
    parse_fixture(data)
    prefix,pt=replay(data,data["cutoff_wire_sequence"])
    full,ft=replay(data)
    if pt!=ft[:len(pt)] or prefix["failover_reviews"]!=full["failover_reviews"][:len(prefix["failover_reviews"])]:
        raise ArithmeticError("future suffix changed earlier venue/status review")
    body={"schema":"quantai.paper-status-reconciliation.receipt.v1",
          "scope":"Generated multi-venue evidence reconciliation and hypothetical manual-review boundaries only; no real venue, routing, account, actual trade or fill.",
          "fixture_sha256":sha(data),"prefix":prefix,"full":full,"exact_prefix_invariant":True,
          "source_resolution_contract":"independent venue/epoch sequence, contiguous known prefix, fresh explicit watermark, contradiction quarantine",
          "routing_contract":"never reroutes; confirmed source terminal residual and independent target evidence are prerequisites, not permission",
          "transport_implemented":False,"actual_execution_implemented":False}
    return {**body,"receipt_sha256":sha(body)}


def receipt_bytes(data):
    raw=canonical(study(data))+b"\n"
    if len(raw)>MAX_RECEIPT:
        raise ValueError("venue status receipt byte bound exceeded")
    return raw


def verify_receipt(path,expected,data):
    raw=read_bounded(path,MAX_RECEIPT)
    if hashlib.sha256(raw).hexdigest()!=expected or raw!=receipt_bytes(data):
        raise ValueError("receipt pin or exact recomputation differs")
    return strict_json(raw,maximum=MAX_RECEIPT)
