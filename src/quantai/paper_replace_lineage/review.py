"""Audit supplied non-atomic cancel/replace events; no matching or generated orders."""
from __future__ import annotations

import hashlib
from collections import Counter
from copy import deepcopy

from quantai.quote_stream.model import canonical, clock, sha

from .model import parse_fixture


def economic(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


class Review:
    def __init__(self):
        self.orders={}
        self.intents={}
        self.used={}
        self.seen={}
        self.tainted=set()
        self.unmatched=set()
        self.trace=[]

    def root_of(self,r):
        if r["kind"] in {"replace_reject","successor_ack"}:
            i=self.intents.get(r["intent_id"])
            return None if i is None else i["root"]
        return self.used.get(r["order_id"])

    def quarantine(self,root,identity,label):
        if root is None:
            self.unmatched.add(identity)
        else:
            self.tainted.add(root)
        return label

    def apply(self,r):
        root=self.root_of(r)
        old=self.seen.get(r["id"])
        raw=economic(r)
        if old is not None:
            if old==raw:
                outcome="idempotent_event_redelivery"
            else:
                self.quarantine(self.root_of(old),old["id"],"conflicting_event_identity")
                outcome=self.quarantine(root,r["id"],"conflicting_event_identity")
        elif root in self.tainted:
            self.seen[r["id"]]=raw
            outcome="quarantined_lineage_event_refused"
        else:
            self.seen[r["id"]]=raw
            outcome=self.transition(r,root)
        self.trace.append({"ordinal":r["ordinal"],"outcome":outcome,"state_sha256":sha(self.state())})
        return outcome

    def state(self):
        return {"orders":deepcopy(self.orders),"intents":deepcopy(self.intents),"used":deepcopy(self.used),
                "tainted_roots":sorted(self.tainted),"unmatched_refs":sorted(self.unmatched),"event_id_commitments":deepcopy(self.seen)}

    def transition(self,r,root):
        kind=r["kind"]
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        if kind=="root_submit":
            k=r["order_id"]
            if k in self.used:
                return self.quarantine(root,r["id"],"root_identity_reuse_unknown")
            self.used[k]=k
            self.orders[k]={"root":k,"parent":None,"generation":0,"requested":r["units"],"filled":0,
                            "transferred":0,"state":"unacknowledged","symbol":r["symbol"],"side":r["side"],
                            "last_source":str(source),"last_observed":str(observed),"accepted_at":None,"pending":None}
            return "supplied_root_identity_recorded"
        if kind in {"replace_reject","successor_ack"}:
            i=self.intents.get(r["intent_id"])
            if i is None:
                return self.quarantine(root,r["id"],"unknown_replace_intent")
            old=self.orders[i["predecessor"]]
            if (i["state"]!="pending" or old["pending"]!=r["intent_id"]
                    or source<=int(i["source"]) or observed<=int(i["observed"])):
                return self.quarantine(root,r["id"],"replace_response_clock_or_state_unknown")
            if kind=="replace_reject":
                i["state"]="rejected"
                old["pending"]=None
                old["last_source"]=str(max(source,int(old["last_source"])))
                old["last_observed"]=str(max(observed,int(old["last_observed"])))
                return "explicit_replace_rejection_no_predecessor_cancel"
            remaining=old["requested"]-old["filled"]
            if (old["state"]!="cancel_confirmed" or source<=int(old["last_source"]) or observed<=int(old["last_observed"])
                    or r["successor_id"]!=i["successor"] or r["successor_id"] in self.orders
                    or r["units"]!=i["units"] or r["units"]!=remaining or old["transferred"]):
                return self.quarantine(root,r["id"],"premature_or_stale_successor_ack_unknown")
            successor=r["successor_id"]
            self.orders[successor]={"root":root,"parent":i["predecessor"],"generation":old["generation"]+1,
                                    "requested":r["units"],"filled":0,"transferred":0,"state":"active",
                                    "symbol":old["symbol"],"side":old["side"],"last_source":str(source),
                                    "last_observed":str(observed),"accepted_at":str(source),"pending":None}
            old["transferred"]=remaining
            old["pending"]=None
            i["state"]="accepted"
            return "explicit_successor_ack_new_priority_clock_only"
        k=r["order_id"]
        o=self.orders.get(k)
        if o is None:
            return self.quarantine(root,r["id"],"unknown_order_or_unaccepted_successor")
        if source<=int(o["last_source"]) or observed<=int(o["last_observed"]):
            return self.quarantine(root,r["id"],"nonincreasing_order_source_or_observation_clock")
        remaining=o["requested"]-o["filled"]
        if kind=="root_ack":
            if o["state"]!="unacknowledged" or o["generation"]!=0:
                return self.quarantine(root,r["id"],"unexpected_root_ack_unknown")
            o["state"]="active"
            o["accepted_at"]=str(source)
            result="explicit_root_ack"
        elif kind=="fill":
            if o["state"]!="active" or r["units"]>remaining or source<=int(o["accepted_at"]):
                return self.quarantine(root,r["id"],"fill_without_active_acceptance_or_residual_unknown")
            o["filled"]+=r["units"]
            if o["filled"]==o["requested"]:
                o["state"]="filled"
            result="supplied_fill_claim_predecessor_replace_pending" if o["pending"] else "supplied_fill_claim_observed"
        elif kind=="replace_intent":
            if (o["state"]!="active" or o["pending"] is not None or r["successor_id"] in self.used
                    or r["units"]!=remaining):
                return self.quarantine(root,r["id"],"replace_intent_identity_or_residual_unknown")
            self.used[r["successor_id"]]=root
            self.intents[r["id"]]={"root":root,"predecessor":k,"successor":r["successor_id"],"units":r["units"],
                                   "source":str(source),"observed":str(observed),"state":"pending"}
            o["pending"]=r["id"]
            result="replace_intent_observed_predecessor_still_active"
        else:
            if o["state"]!="active" or r["residual_units"]!=remaining:
                return self.quarantine(root,r["id"],"cancel_terminal_residual_unknown")
            o["state"]="cancel_confirmed"
            result="explicit_cancel_terminal_residual_observed"
        o["last_source"]=str(source)
        o["last_observed"]=str(observed)
        return result

    def summary(self,coverage):
        roots=[]
        for key,o in sorted(self.orders.items()):
            if o["parent"] is not None:
                continue
            chain=[v for v in self.orders.values() if v["root"]==key]
            fills=sum(v["filled"] for v in chain)
            active=sum(v["requested"]-v["filled"] for v in chain if v["state"] in {"active","unacknowledged"})
            waiting=sum(v["requested"]-v["filled"] for v in chain if v["state"]=="cancel_confirmed" and v["pending"] is not None)
            closed=sum(v["requested"]-v["filled"]-v["transferred"] for v in chain
                       if v["state"]=="cancel_confirmed" and v["pending"] is None)
            if fills+active+waiting+closed!=o["requested"]:
                raise ArithmeticError("root lineage quantity conservation differs")
            if any(v["transferred"]>v["requested"]-v["filled"] for v in chain):
                raise ArithmeticError("transferred residual exceeds predecessor remainder")
            pending_intents=[i for i in self.intents.values() if i["root"]==key and i["state"]=="pending"]
            stale_pending=sum(i["units"]!=self.orders[i["predecessor"]]["requested"]-self.orders[i["predecessor"]]["filled"]
                              for i in pending_intents)
            known=(key not in self.tainted and not self.unmatched and coverage=="complete_generated_scope")
            roots.append({"root_lineage_commitment_sha256":sha(key),"original_requested_units":o["requested"],
                          "explicit_filled_units":fills,"active_or_unacknowledged_units":active,
                          "terminal_awaiting_successor_units":waiting,"closed_unfilled_units":closed,
                          "accepted_successor_count":len(chain)-1,"pending_replace_intent_count":len(pending_intents),
                          "stale_pending_replace_intent_count":stale_pending,"conditional_complete_lineage_known":known,
                          "conditional_lineage_summary":None if not known else {"filled_units":fills,"active_units":active,
                              "awaiting_successor_units":waiting,"closed_unfilled_units":closed},
                          "observed_acceptance_clocks_ns":sorted(str(v["accepted_at"]) for v in chain if v["accepted_at"] is not None),
                          "priority_inheritance_inferred":False})
        return {"roots":roots,"tainted_root_count":len(self.tainted),"unmatched_reference_count":len(self.unmatched),
                "reserved_identity_count":len(self.used),"registered_order_identity_count":len(self.orders),
                "acknowledged_order_identity_count":sum(v["accepted_at"] is not None for v in self.orders.values()),
                "outcome_counts":dict(sorted(Counter(r["outcome"] for r in self.trace).items())),
                "state_sha256":sha(self.state()),"trace_sha256":sha(self.trace)}


def study(data,fixture_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated lineage fixture differs")
    full=Review()
    for r in data["events"]:
        full.apply(r)
    windows=[]
    for w in data["reviews"]:
        prefix=Review()
        for r in data["events"][:w["through_ordinal"]]:
            prefix.apply(r)
        if prefix.trace!=full.trace[:w["through_ordinal"]]:
            raise ArithmeticError("independent generated prefix differs from full replay")
        windows.append({"review_id":w["id"],"review_at":clock(w["at"])[1],"through_ordinal":w["through_ordinal"],
                        "coverage":w["coverage"],**prefix.summary(w["coverage"])})
    body={"schema":"quantai.generated-replace-lineage.receipt.v1","scope":"generated supplied non-atomic cancel/replace claims only",
          "fixture_file_sha256":fixture_pin,"windows":windows,"full_trace_sha256":sha(full.trace),
          "independent_prefix_replay_verified":True,"actual_order_or_fill_generated":False,
          "actual_account_access":False,"actual_order_authorized":False,"queue_priority_or_execution_quality_inferred":False}
    return {**body,"receipt_sha256":sha(body)}
