"""Audit supplied session/TIF claims; never infer expiry or generate fills."""
from __future__ import annotations

import hashlib
from collections import Counter
from copy import deepcopy

from quantai.quote_stream.model import NS, canonical, clock, sha

from .model import parse_fixture


def economic(r):
    return {k:v for k,v in r.items() if k not in {"ordinal","observed_at"}}


class Review:
    def __init__(self,sessions):
        self.sessions={s["id"]:{**s,"open_ns":clock(s["open_at"])[0],"close_ns":clock(s["close_at"])[0]} for s in sessions}
        self.orders={}
        self.seen={}
        self.tainted=set()
        self.trace=[]

    def state(self):
        return {"orders":deepcopy(self.orders),"source_id_commitments":deepcopy(self.seen),"tainted":sorted(self.tainted)}

    def in_session(self,venue,session,source):
        s=self.sessions[session]
        return s["venue"]==venue and s["open_ns"]<=source<s["close_ns"]

    def quarantine(self,key,label):
        self.tainted.add(key)
        return label

    def apply(self,r):
        key=r["order_id"]
        raw=economic(r)
        old=self.seen.get(r["id"])
        if old is not None:
            if old==raw:
                result="idempotent_event_redelivery"
            else:
                self.tainted.add(old["order_id"])
                result=self.quarantine(key,"conflicting_event_identity_unknown")
        elif key in self.tainted:
            self.seen[r["id"]]=raw
            result="quarantined_order_claim_refused"
        else:
            self.seen[r["id"]]=raw
            result=self.transition(r)
        self.trace.append({"ordinal":r["ordinal"],"outcome":result,"state_sha256":sha(self.state())})
        return result

    def transition(self,r):
        k=r["order_id"]
        kind=r["kind"]
        source=clock(r["source_at"])[0]
        observed=clock(r["observed_at"])[0]
        if kind=="submit":
            if k in self.orders:
                return self.quarantine(k,"duplicate_order_identity_unknown")
            self.orders[k]={"venue":r["venue"],"symbol":r["symbol"],"tif":r["tif"],"requested":r["units"],
                            "filled":0,"state":"unacknowledged","accepted_session":None,"deadline_ns":None,
                            "accepted_ns":None,"last_source_ns":str(source),"last_observed_ns":str(observed)}
            return "supplied_identity_observed_no_order_emitted"
        o=self.orders.get(k)
        if o is None:
            return self.quarantine(k,"unmatched_order_claim_unknown")
        if source<=int(o["last_source_ns"]) or observed<=int(o["last_observed_ns"]):
            return self.quarantine(k,"nonincreasing_claim_clock_unknown")
        remaining=o["requested"]-o["filled"]
        tif=o["tif"]
        if kind=="ack":
            if o["state"]!="unacknowledged" or not self.in_session(o["venue"],r["session_id"],source):
                return self.quarantine(k,"ack_without_open_declared_session_unknown")
            s=self.sessions[r["session_id"]]
            if tif in {"IOC","FOK"}:
                if r["immediate_deadline_at"] is None:
                    return self.quarantine(k,"missing_explicit_immediate_deadline_unknown")
                deadline=clock(r["immediate_deadline_at"])[0]
                # Fictional strict bounded decision window, never provider SLA.
                if not source<deadline<=min(s["close_ns"],source+5*NS):
                    return self.quarantine(k,"invalid_immediate_deadline_unknown")
            else:
                if r["immediate_deadline_at"] is not None:
                    return self.quarantine(k,"unexpected_immediate_deadline_unknown")
                deadline=s["close_ns"] if tif=="DAY" else None
            o.update(state="active",accepted_session=r["session_id"],accepted_ns=str(source),
                     deadline_ns=None if deadline is None else str(deadline))
            result="explicit_ack_with_declared_session"
        elif kind=="fill":
            if (o["state"]!="active" or source<=int(o["accepted_ns"]) or r["units"]>remaining
                    or not self.in_session(o["venue"],r["session_id"],source)
                    or (tif!="GTC" and r["session_id"]!=o["accepted_session"])
                    or (o["deadline_ns"] is not None and source>=int(o["deadline_ns"]))):
                return self.quarantine(k,"fill_outside_known_active_session_deadline_or_residual_unknown")
            if tif=="FOK" and r["units"]!=remaining:
                return self.quarantine(k,"partial_fok_claim_unknown")
            o["filled"]+=r["units"]
            if o["filled"]==o["requested"]:
                o["state"]="filled"
            result="supplied_fill_claim_observed"
        else:
            reason=r["reason"]
            if o["state"]!="active" or r["residual_units"]!=remaining:
                return self.quarantine(k,"terminal_residual_or_state_unknown")
            if reason=="day_expired":
                if tif!="DAY" or source<int(o["deadline_ns"]):
                    return self.quarantine(k,"day_expiry_before_session_deadline_unknown")
            elif reason=="immediate_done":
                if tif not in {"IOC","FOK"} or source<int(o["deadline_ns"]) or (tif=="FOK" and o["filled"]):
                    return self.quarantine(k,"immediate_terminal_inconsistent_unknown")
            elif tif in {"IOC","FOK"}:
                return self.quarantine(k,"unsupported_immediate_terminal_reason_unknown")
            o["state"]="explicit_terminal"
            result="explicit_terminal_claim_no_inferred_expiry"
        o["last_source_ns"]=str(source)
        o["last_observed_ns"]=str(observed)
        return result

    def summary(self,at,coverage):
        rows=[]
        for k,o in sorted(self.orders.items()):
            remaining=o["requested"]-o["filled"]
            closed=remaining if o["state"]=="explicit_terminal" else 0
            outstanding=0 if closed or o["state"]=="filled" else remaining
            deadline=o["deadline_ns"]
            overdue=bool(outstanding and deadline is not None and at>=int(deadline))
            # A GTC order's existence across a closed session does not prove
            # tradability in that session or permit automatic expiry.
            venue_open=any(s["venue"]==o["venue"] and s["open_ns"]<=at<s["close_ns"] for s in self.sessions.values())
            if o["requested"]!=o["filled"]+closed+outstanding:
                raise ArithmeticError("order quantity conservation differs")
            known=coverage=="complete_generated_scope" and k not in self.tainted and not (self.tainted-set(self.orders))
            if not known:
                label="unknown_conflict_or_scope"
            elif overdue:
                label="deadline_passed_terminal_observation_unknown"
            elif outstanding and not venue_open:
                label="outside_declared_open_session_no_expiry_inferred"
            else:
                label="supplied_state_observed_only"
            rows.append({"order_commitment_sha256":sha(k),"venue":o["venue"],"tif":o["tif"],"requested_units":o["requested"],
                         "supplied_filled_units":o["filled"],"explicit_terminal_residual_units":closed,
                         "outstanding_or_unknown_units":outstanding,"session_deadline_ns":deadline,
                         "venue_open_at_review":venue_open,"review_state":label,
                         "conditional_observed_order_state":o["state"] if known and not overdue else None,
                         "actual_order_authorized":False})
        return {"orders":rows,"tainted_order_or_reference_count":len(self.tainted),
                "outcome_counts":dict(sorted(Counter(r["outcome"] for r in self.trace).items())),
                "state_sha256":sha(self.state()),"trace_sha256":sha(self.trace)}


def study(data,fixture_pin):
    parse_fixture(data)
    if hashlib.sha256(canonical(data)+b"\n").hexdigest()!=fixture_pin:
        raise ValueError("independent generated session fixture differs")
    full=Review(data["sessions"])
    for r in data["events"]:
        full.apply(r)
    windows=[]
    for w in data["reviews"]:
        prefix=Review(data["sessions"])
        for r in data["events"][:w["through_ordinal"]]:
            prefix.apply(r)
        if prefix.trace!=full.trace[:w["through_ordinal"]]:
            raise ArithmeticError("independent session prefix differs")
        windows.append({"review_id":w["id"],"review_at":clock(w["at"])[1],"through_ordinal":w["through_ordinal"],
                        "coverage":w["coverage"],**prefix.summary(clock(w["at"])[0],w["coverage"])})
    body={"schema":"quantai.generated-session-tif-evidence.receipt.v1","scope":"fictional supplied session/TIF evidence only",
          "fixture_file_sha256":fixture_pin,"windows":windows,"full_trace_sha256":sha(full.trace),
          "independent_prefix_replay_verified":True,"automatic_expiry_or_fill_inferred":False,
          "actual_order_or_fill_generated":False,"actual_account_access":False,"actual_order_authorized":False}
    return {**body,"receipt_sha256":sha(body)}
