"""Bounded, pinned generated signal fixture; no model or live order source."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from quantai.paper.model import MAX_LOTS, MAX_PRICE_CENTS, Policy, clock, integer
from quantai.quote_stream.model import SOURCE, canonical, choice, exact_fields, sha
from quantai.quote_stream.model import clock as nanosecond_clock

MAX_SIGNALS=512
MAX_SIGNAL_BYTES=1024*1024
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
_TOKEN=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}\Z")
_HEX=re.compile(r"[0-9a-f]{64}\Z")


def token(value,name,*,identifier=False):
    pattern=_ID if identifier else _TOKEN
    if type(value) is not str or not pattern.fullmatch(value):
        raise ValueError(f"invalid bounded {name}")
    return value


def pin(value):
    if type(value) is not str or not _HEX.fullmatch(value):
        raise ValueError("exact lowercase SHA-256 required")
    return value


@dataclass(frozen=True,slots=True)
class Signal:
    signal_id:str
    strategy_id:str
    stream_id:str
    source:str
    schema:str
    feed:str
    wire_symbol:str
    issued_at:str
    available_at:str
    action:str
    side:str|None
    lots:int|None
    limit_cents:int|None
    tif:str|None
    evidence_sha256:str|None
    evidence_event_at:str|None
    evidence_observed_at:str|None

    def __post_init__(self):
        token(self.signal_id,"signal id",identifier=True)
        token(self.strategy_id,"strategy id",identifier=True)
        token(self.stream_id,"stream id",identifier=True)
        for name in ("source","schema","feed","wire_symbol"):
            token(getattr(self,name),name)
        clock(self.issued_at)
        clock(self.available_at)
        nanosecond_clock(self.issued_at)
        nanosecond_clock(self.available_at)
        choice(self.action,{"submit","halt"},"signal action")
        fields=(self.side,self.lots,self.limit_cents,self.tif,self.evidence_sha256,
                self.evidence_event_at,self.evidence_observed_at)
        if self.action=="halt":
            if any(v is not None for v in fields):
                raise ValueError("halt carries no order/evidence fields")
        else:
            choice(self.side,{"buy","sell"},"signal side")
            integer(self.lots,"signal lots",1,MAX_LOTS)
            integer(self.limit_cents,"signal limit",1,MAX_PRICE_CENTS)
            choice(self.tif,{"DAY","GTC"},"signal TIF")
            pin(self.evidence_sha256)
            clock(self.evidence_event_at)
            clock(self.evidence_observed_at)
            nanosecond_clock(self.evidence_event_at)
            nanosecond_clock(self.evidence_observed_at)

    @property
    def content_sha256(self):
        doc=asdict(self)
        # The same life-cycle instruction can be delivered again later, but
        # its issuance, attribution, evidence and intended order must match.
        del doc["available_at"]
        return sha(doc)


@dataclass(frozen=True,slots=True)
class Fixture:
    quote_fixture_file_sha256:str
    quote_fixture_sha256:str
    strategy_id:str
    stream_id:str
    source:str
    schema:str
    feed:str
    wire_symbol:str
    paper_symbol:str
    policy:Policy
    max_signal_age_seconds:int
    max_evidence_age_seconds:int
    signals:tuple[Signal,...]

    def __post_init__(self):
        pin(self.quote_fixture_file_sha256)
        pin(self.quote_fixture_sha256)
        for name in ("strategy_id","stream_id","source","schema","feed","wire_symbol","paper_symbol"):
            token(getattr(self,name),name)
        if self.source!=SOURCE:
            raise ValueError("generated-only source required")
        if type(self.policy) is not Policy:
            raise ValueError("strict existing paper policy required")
        integer(self.max_signal_age_seconds,"signal freshness",1,3600)
        integer(self.max_evidence_age_seconds,"evidence freshness",1,3600)
        if (type(self.signals) is not tuple or not 1<=len(self.signals)<=MAX_SIGNALS
                or any(type(v) is not Signal for v in self.signals)):
            raise ValueError("invalid bounded signal collection")

    def document(self):
        return {"schema_version":"quantai.forward-paper.fixture.v1","mode":"generated-offline-forward-paper",
                **asdict(self),"signals":[asdict(v) for v in self.signals]}


def parse_fixture(value):
    fields=set(Fixture.__dataclass_fields__)|{"schema_version","mode"}
    exact_fields(value,fields)
    choice(value["schema_version"],{"quantai.forward-paper.fixture.v1"},"signal schema")
    choice(value["mode"],{"generated-offline-forward-paper"},"fixture mode")
    if type(value["signals"]) is not list or not 1<=len(value["signals"])<=MAX_SIGNALS:
        raise ValueError("invalid bounded signal list")
    args={k:value[k] for k in fields-{"schema_version","mode","signals","policy"}}
    policy=Policy(**exact_fields(value["policy"],Policy.__dataclass_fields__))
    signals=tuple(Signal(**exact_fields(v,Signal.__dataclass_fields__)) for v in value["signals"])
    return Fixture(**args,policy=policy,signals=signals)


def fixture_bytes(fixture):
    return canonical(fixture.document())+b"\n"
