"""Deterministic per-source stream admission; no message-sequence inference."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .model import Envelope, Normalized, Stream, clock, normalize

ADMISSION_CODES=(
    "admitted","arrival_nonincreasing","malformed_payload","future_event",
    "duplicate_exact_wire","duplicate_semantic","timestamp_conflict","market_out_of_order",
    "stale_quote","zero_side","crossed_quote",
)


@dataclass(slots=True)
class Admission:
    stream:Stream
    last_arrival_ns:int|None=None
    market_highwater_ns:int|None=None
    # Store normalized identity even for nonfuture invalid/quarantined quotes;
    # don't let subsequent same-time messages silently replace them.
    seen:dict[int,tuple[str,str]]=field(default_factory=dict)
    counts:Counter=field(default_factory=Counter)

    def _result(self,status,quote=None):
        self.counts[status]+=1
        return status,quote

    def admit(self,envelope:Envelope)->tuple[str,Normalized|None]:
        if envelope.stream_id!=self.stream.stream_id:
            raise ValueError("wrong admission stream")
        arrival_ns,_=clock(envelope.arrival_at)
        if self.last_arrival_ns is not None and arrival_ns<=self.last_arrival_ns:
            return self._result("arrival_nonincreasing")
        self.last_arrival_ns=arrival_ns
        try:
            quote=normalize(self.stream,envelope)
        except (ValueError,ArithmeticError):
            return self._result("malformed_payload")
        if quote.event_ns>arrival_ns:
            # Future clock does not poison identity or event high-water mark.
            return self._result("future_event")
        identity=(quote.content_sha256,quote.wire_sha256)
        previous=self.seen.get(quote.event_ns)
        if previous is not None:
            if previous[0]!=identity[0]:
                return self._result("timestamp_conflict")
            return self._result("duplicate_exact_wire" if previous[1]==identity[1] else "duplicate_semantic")
        self.seen[quote.event_ns]=identity
        if self.market_highwater_ns is not None and quote.event_ns<=self.market_highwater_ns:
            return self._result("market_out_of_order")
        self.market_highwater_ns=quote.event_ns
        if arrival_ns-quote.event_ns>self.stream.max_age_ns:
            return self._result("stale_quote")
        if min(quote.bid,quote.ask,quote.bid_native_units,quote.ask_native_units)<=0:
            return self._result("zero_side")
        if quote.bid>quote.ask:
            return self._result("crossed_quote")
        return self._result("admitted",quote)
