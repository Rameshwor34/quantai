"""Explicit one-source-per-instrument mapping and shared generated paper policy."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from quantai.forward_paper.model import MAX_SIGNALS, Signal, pin, token
from quantai.paper.model import Policy, integer
from quantai.quote_stream.model import SOURCE, canonical, choice, exact_fields

MAX_MAPPINGS=3
MAX_FIXTURE_BYTES=1024*1024


@dataclass(frozen=True,slots=True)
class Mapping:
    strategy_id:str
    stream_id:str
    source:str
    schema:str
    feed:str
    wire_symbol:str
    paper_symbol:str

    def __post_init__(self):
        for key in self.__dataclass_fields__:
            token(getattr(self,key),key)
        if self.source!=SOURCE:
            raise ValueError("generated quote-source label required")

    def matches(self,signal:Signal):
        return all(getattr(self,k)==getattr(signal,k) for k in
                   ("strategy_id","stream_id","source","schema","feed","wire_symbol"))


@dataclass(frozen=True,slots=True)
class Fixture:
    quote_fixture_file_sha256:str
    quote_fixture_sha256:str
    mappings:tuple[Mapping,...]
    halt_authority_stream_id:str
    policy:Policy
    max_signal_age_seconds:int
    max_evidence_age_seconds:int
    signals:tuple[Signal,...]

    def __post_init__(self):
        pin(self.quote_fixture_file_sha256)
        pin(self.quote_fixture_sha256)
        if (type(self.mappings) is not tuple or not 2<=len(self.mappings)<=MAX_MAPPINGS
                or any(type(v) is not Mapping for v in self.mappings)):
            raise ValueError("two or three explicit instrument mappings required")
        # No two chosen feeds for one ticker or two mappings into one paper
        # instrument. Alternative feed rows can only remain unselected.
        for key in ("stream_id","wire_symbol","paper_symbol"):
            if len({getattr(v,key) for v in self.mappings})!=len(self.mappings):
                raise ValueError("duplicate mapped instrument/feed identity")
        if self.halt_authority_stream_id not in {v.stream_id for v in self.mappings}:
            raise ValueError("halt authority must be one chosen mapping")
        if type(self.policy) is not Policy:
            raise ValueError("strict shared paper policy required")
        integer(self.max_signal_age_seconds,"signal age",1,3600)
        integer(self.max_evidence_age_seconds,"evidence age",1,3600)
        if (type(self.signals) is not tuple or not 1<=len(self.signals)<=MAX_SIGNALS
                or any(type(v) is not Signal for v in self.signals)):
            raise ValueError("invalid bounded signal collection")

    def document(self):
        return {"schema_version":"quantai.multi-paper.fixture.v1","mode":"generated-offline-multi-paper",
                **asdict(self),"mappings":[asdict(v) for v in self.mappings],
                "signals":[asdict(v) for v in self.signals]}


def parse_fixture(value):
    fields=set(Fixture.__dataclass_fields__)|{"schema_version","mode"}
    exact_fields(value,fields)
    choice(value["schema_version"],{"quantai.multi-paper.fixture.v1"},"schema")
    choice(value["mode"],{"generated-offline-multi-paper"},"mode")
    if (type(value["mappings"]) is not list or not 2<=len(value["mappings"])<=MAX_MAPPINGS
            or type(value["signals"]) is not list or not 1<=len(value["signals"])<=MAX_SIGNALS):
        raise ValueError("invalid bounded mappings/signals")
    args={k:value[k] for k in fields-{"schema_version","mode","mappings","policy","signals"}}
    return Fixture(**args,mappings=tuple(Mapping(**exact_fields(v,Mapping.__dataclass_fields__))
                                        for v in value["mappings"]),
                   policy=Policy(**exact_fields(value["policy"],Policy.__dataclass_fields__)),
                   signals=tuple(Signal(**exact_fields(v,Signal.__dataclass_fields__)) for v in value["signals"]))


def fixture_bytes(fixture):
    return canonical(fixture.document())+b"\n"
