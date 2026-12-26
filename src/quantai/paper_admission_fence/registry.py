"""Replay a local identity-only registry; never emit a simulated or real order."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy

from quantai.quote_stream.model import NS, clock, sha

TERMINAL={"terminal_rejected","terminal_canceled","terminal_filled"}


class Registry:
    def __init__(self,max_age):
        self.max_age=max_age
        self.epoch=0
        self.rows={}
        self.logical={}
        self.tainted=set()
        self.coverage=None
        self.ordinal=0
        self.trace=[]

    def document(self):
        return {"epoch":self.epoch,"rows":deepcopy(self.rows),"logical":deepcopy(self.logical),
                "tainted":sorted(self.tainted),"coverage":deepcopy(self.coverage),"ordinal":self.ordinal}

    @classmethod
    def reconstruct(cls,document,max_age):
        obj=cls(max_age)
        obj.epoch=document["epoch"]
        obj.rows=deepcopy(document["rows"])
        obj.logical=deepcopy(document["logical"])
        obj.tainted=set(document["tainted"])
        obj.coverage=deepcopy(document["coverage"])
        obj.ordinal=document["ordinal"]
        return obj

    def _fresh(self,at):
        v=self.coverage
        return (v is not None and v["complete"] and v["epoch"]==self.epoch
                and v["identities"]==sorted(self.rows) and 0<=at-int(v["source_ns"])<=self.max_age*NS)

    def _gates(self,e,at):
        return {"writer_epoch_current":e["epoch"]==self.epoch and self.epoch>0,
                "client_identifier_never_reserved":e["client_id"] not in self.rows,
                "logical_identifier_never_reserved":e["logical_id"] not in self.logical,
                "complete_fresh_current_epoch_coverage":self._fresh(at),
                "no_unknown_pending_or_open_identity":all(r["reported_state"] in TERMINAL for r in self.rows.values()),
                "no_conflicting_identity":not self.tainted}

    def _takeover(self,e):
        if self.epoch==0 and e["epoch"]==1 and e["previous_checkpoint_sha256"] is None:
            self.epoch=1
            return "initial_writer_epoch"
        if e["epoch"]!=self.epoch+1 or e["previous_checkpoint_sha256"]!=sha(self.document()):
            return "takeover_refused_checkpoint_or_epoch"
        self.epoch=e["epoch"]
        self.coverage=None
        return "writer_epoch_advanced_old_writer_fenced"

    def _reserve(self,e,at):
        if e["epoch"]!=self.epoch or self.epoch==0:
            return "stale_writer_refused"
        key=e["client_id"]
        old=self.rows.get(key)
        if old is not None:
            if (old["logical_id"],old["payload_sha256"])==(e["logical_id"],e["payload_sha256"]):
                return "idempotent_existing_identity_no_new_reservation"
            self.tainted.add(key)
            self.coverage=None
            return "conflicting_client_identity_quarantined"
        if e["logical_id"] in self.logical:
            return "alternate_client_for_existing_logical_intent_refused"
        if not all(self._gates(e,at).values()):
            return "new_identity_reservation_withheld_local_evidence"
        self.rows[key]={"logical_id":e["logical_id"],"payload_sha256":e["payload_sha256"],
                        "created_epoch":self.epoch,"created_at":clock(e["observed_at"])[1],
                        "reported_state":"reserved_unknown","source_version":0,"source_at":None,"source_digest":None,
                        "source_versions":{}}
        self.logical[e["logical_id"]]=key
        self.coverage=None
        return "generated_identity_reserved_no_order"

    def _source(self,e):
        key=e["client_id"]
        row=self.rows.get(key)
        if row is None:
            # An unmatched delayed acknowledgement is itself a reason to
            # withhold local review. Do not create a registered identity.
            self.tainted.add(key)
            self.coverage=None
            return "unmatched_source_identity_quarantined"
        digest=sha({k:e[k] for k in ("client_id","payload_sha256","source_version","source_at","reported_state")})
        if key in self.tainted:
            return "quarantined_source_refused"
        if (e["payload_sha256"]==row["payload_sha256"]
                and digest==row["source_versions"].get(str(e["source_version"]))):
            return "idempotent_source_redelivery"
        if (e["payload_sha256"]!=row["payload_sha256"] or e["source_version"]!=row["source_version"]+1
                or clock(e["source_at"])[0]<clock(row["created_at"])[0]
                or (row["source_at"] is not None and clock(e["source_at"])[0]<clock(row["source_at"])[0])
                or row["reported_state"] in TERMINAL):
            self.tainted.add(key)
            self.coverage=None
            return "source_version_payload_or_terminal_conflict_quarantined"
        row["source_versions"][str(e["source_version"])]=digest
        row.update(reported_state=e["reported_state"],source_version=e["source_version"],
                   source_at=clock(e["source_at"])[1],source_digest=digest)
        self.coverage=None
        return "delayed_source_evidence_admitted_without_writer_authority"

    def _coverage(self,e,at):
        if e["epoch"]!=self.epoch or self.epoch==0:
            return "stale_writer_coverage_refused"
        source=clock(e["source_at"])[0]
        if (self.coverage is not None and source<int(self.coverage["source_ns"])):
            self.coverage=None
            return "regressed_coverage_withheld"
        if (not e["complete_registry_scope"] or e["identities"]!=sorted(self.rows)
                or any(row["source_at"] is None or clock(row["source_at"])[0]>source for row in self.rows.values())
                or at-source>self.max_age*NS):
            self.coverage=None
            return "incomplete_or_stale_coverage_withheld"
        self.coverage={"epoch":self.epoch,"source_ns":str(source),"identities":e["identities"],"complete":True}
        return "explicit_current_epoch_registry_coverage"

    def apply(self,e):
        if e["ordinal"]!=self.ordinal+1:
            raise ValueError("registry local event ordinal differs")
        at=clock(e["observed_at"])[0]
        kind=e["kind"]
        gates=None
        if kind=="takeover":
            result=self._takeover(e)
        elif kind=="reserve":
            result=self._reserve(e,at)
        elif kind=="source":
            result=self._source(e)
        elif kind=="coverage":
            result=self._coverage(e,at)
        elif kind=="timeout":
            row=self.rows.get(e["client_id"])
            if e["epoch"]!=self.epoch or row is None:
                result="stale_writer_or_unknown_timeout_refused"
            elif row["reported_state"] in TERMINAL:
                result="timeout_after_terminal_observation_ignored"
            elif row["reported_state"]=="ack_open":
                result="timeout_retains_observed_open_identity"
            else:
                row["reported_state"]="timeout_unknown"
                self.coverage=None
                result="timeout_retains_identity_and_unknown_state"
        else:
            gates=self._gates(e,at)
            result="local_identity_review_conditions_met_only" if all(gates.values()) else "local_identity_review_withheld"
        self.ordinal=e["ordinal"]
        record={"ordinal":self.ordinal,"observed_at":clock(e["observed_at"])[1],"outcome":result,
                "state_sha256":sha(self.document()),"gates":gates,"actual_order_authorized":False}
        self.trace.append(record)
        return record

    def summary(self):
        return {"writer_epoch":self.epoch,"immutable_reserved_client_count":len(self.rows),
                "immutable_reserved_logical_count":len(self.logical),"quarantined_identity_count":len(self.tainted),
                "reported_state_counts":dict(sorted(Counter(r["reported_state"] for r in self.rows.values()).items())),
                "coverage_present":self.coverage is not None,"state_sha256":sha(self.document())}
