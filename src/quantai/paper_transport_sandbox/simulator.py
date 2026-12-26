"""In-memory client protocol state; receives explicit generated source receipts only."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy

from quantai.paper_export_audit.lifecycle import reconstruct
from quantai.quote_stream.model import clock, sha

from .model import MAX_SOURCE, parse_frame

TERMINAL={"executed","cancel","reject","expire"}


class Sandbox:
    """Records synthetic intents, never sends orders nor manufactures source results."""
    def __init__(self,export):
        source,known=reconstruct(export)
        if not source["coverage_complete"] or len(known)>MAX_SOURCE:
            raise ValueError("complete bounded independently pinned neutral source required")
        self.export=deepcopy(export)
        self.source=deepcopy(known)
        self.commands={}
        self.submission_ids={}
        self.cancel_ids={}
        self.orders={}
        self.received=[]
        self.clock_ns=None
        self.wire_sequence=0
        self.trace=[]

    def _source(self,ref,at):
        seq=ref["source_sequence"]
        if seq>len(self.source):
            return "unknown_source_sequence",None
        row=self.source[seq-1]
        if ref["source_sha256"]!=sha(row):
            return "source_digest_mismatch",None
        if clock(row["source_at"])[0]>at:
            return "source_not_yet_observable",None
        return None,row

    def _command(self,cmd,at):
        key=cmd["command_id"]
        old=self.commands.get(key)
        if old is not None:
            return "idempotent_command_retry" if old["command"]==cmd else "conflicting_command_id_refused"
        order=cmd["order_id"]
        if cmd["action"]=="submit":
            if order in self.submission_ids:
                return "distinct_submit_id_refused"
            self.submission_ids[order]=key
        else:
            if order not in self.orders or self.orders[order] not in {"ack","partial"}:
                return "cancel_without_known_open_order_refused"
            if order in self.cancel_ids:
                return "distinct_cancel_id_refused"
            self.cancel_ids[order]=key
        self.commands[key]={"command":deepcopy(cmd),"intent_delivery_ns":str(at),"state":"pending_source_evidence"}
        return "intent_recorded"

    def _timeout(self,key):
        cmd=self.commands.get(key)
        if cmd is None:
            return "unknown_timeout_command_refused"
        if cmd["state"] not in {"pending_source_evidence","timeout_ambiguous"}:
            return "timeout_after_observed_resolution_ignored"
        if cmd["state"]=="timeout_ambiguous":
            return "duplicate_timeout_retains_ambiguity"
        cmd["state"]="timeout_ambiguous"
        return "timeout_ambiguous_no_state_inference"

    def _stage_rows(self,rows):
        # Apply delivery atomically to copies; never partially adopt a
        # recovery batch if one source event violates the known contract.
        commands=deepcopy(self.commands)
        orders=deepcopy(self.orders)
        known=deepcopy(self.received)
        for row in rows:
            order=row["order_id"]
            kind=row["kind"]
            key=self.submission_ids.get(order)
            if key is None:
                return "source_without_known_submit_intent_refused"
            cmd=commands[key]
            if kind=="submit":
                if (order in orders or clock(row["source_at"])[0]<int(cmd["intent_delivery_ns"]) or any(row[k]!=cmd["command"][k] for k in
                                          ("symbol","side","lots","limit_cents","tif"))):
                    return "source_submit_intent_mismatch_refused"
            if kind in {"ack","reject"}:
                cmd["state"]="submit_ack_observed" if kind=="ack" else "submit_reject_observed"
            if kind in TERMINAL and order in self.cancel_ids:
                cancel=commands[self.cancel_ids[order]]
                # A terminal observation does not establish the attempted
                # cancellation caused it, or even that a provider saw it.
                cancel["state"]="terminal_observed_cause_unknown"
            orders[order]=kind
            known.append(row)
        candidate=deepcopy(self.export)
        candidate["rows"]=known
        candidate["coverage"]="complete" if len(known)==len(self.source) else "prefix"
        try:
            reconstruct(candidate)
        except ValueError:
            return "source_lifecycle_invalid_refused"
        self.commands,self.orders,self.received=commands,orders,known
        return None

    def _delivery(self,ref,at):
        error,row=self._source(ref,at)
        if error:
            return error
        seq=row["sequence"]
        if seq<=len(self.received):
            if self.received[seq-1]!=row:
                raise ArithmeticError("pinned source replay drift")
            return "idempotent_source_redelivery"
        if seq!=len(self.received)+1:
            return "out_of_order_source_refused_recovery_required"
        error=self._stage_rows([row])
        return error or "source_event_applied"

    def _recover(self,refs,at):
        rows=[]
        for i,ref in enumerate(refs,1):
            error,row=self._source(ref,at)
            if error:
                return error
            if row["sequence"]!=len(self.received)+i:
                return "noncontiguous_recovery_refused"
            rows.append(row)
        error=self._stage_rows(rows)
        return error or "contiguous_recovery_applied"

    def state_digest(self):
        return sha({"commands":self.commands,"orders":self.orders,"received":self.received,
                    "submission_ids":self.submission_ids,"cancel_ids":self.cancel_ids})

    def apply(self,frame):
        parse_frame(frame)
        at=clock(frame["delivery_at"])[0]
        if frame["wire_sequence"]!=self.wire_sequence+1 or (self.clock_ns is not None and at<self.clock_ns):
            raise ValueError("nonmonotone wire frame")
        previous=self.state_digest()
        kind=frame["kind"]
        if kind=="command":
            outcome=self._command(frame["command"],at)
        elif kind=="timeout":
            outcome=self._timeout(frame["command_id"])
        elif kind=="deliver":
            outcome=self._delivery(frame["reference"],at)
        else:
            outcome=self._recover(frame["references"],at)
        after=self.state_digest()
        if ("refused" in outcome or outcome in {"source_digest_mismatch","unknown_source_sequence",
                                              "source_not_yet_observable","idempotent_command_retry",
                                              "idempotent_source_redelivery","duplicate_timeout_retains_ambiguity",
                                              "timeout_after_observed_resolution_ignored"}) and after!=previous:
            raise ArithmeticError("refused/repeated frame mutated protocol state")
        self.wire_sequence=frame["wire_sequence"]
        self.clock_ns=at
        record={"wire_sequence":self.wire_sequence,"kind":kind,"outcome":outcome,
                "source_prefix_rows":len(self.received),"state_sha256":after}
        self.trace.append(record)
        return record

    def summary(self):
        states=Counter(v["state"] for v in self.commands.values())
        account=None
        if self.received:
            data=deepcopy(self.export)
            data["rows"]=self.received
            data["coverage"]="complete" if len(self.received)==len(self.source) else "prefix"
            account,_=reconstruct(data)
        return {"wire_frames":self.wire_sequence,"source_rows_known":len(self.received),
                "source_complete":len(self.received)==len(self.source),
                "recorded_intent_count":len(self.commands),"command_state_counts":dict(sorted(states.items())),
                "outcome_counts":dict(sorted(Counter(v["outcome"] for v in self.trace).items())),
                "known_order_state_counts":dict(sorted(Counter(self.orders.values()).items())),
                "ambiguous_command_count":states["timeout_ambiguous"],
                "known_prefix_ledger":None if account is None else account["known_prefix"],
                "full_ledger":None if account is None else account["full_export_totals"],
                "state_sha256":self.state_digest(),"wire_trace_sha256":sha(self.trace)}
