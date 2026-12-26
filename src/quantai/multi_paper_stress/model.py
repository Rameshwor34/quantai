"""Pinned predeclared stress plan with explicit disruption and policy scopes."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from quantai.forward_paper.model import pin, token
from quantai.paper.model import integer
from quantai.quote_stream.model import canonical, choice, clock, exact_fields

MAX_CASES=12
MAX_PLAN_BYTES=64*1024


@dataclass(frozen=True,slots=True)
class Capacity:
    stream_id:str
    synthetic_limit_lots:int

    def __post_init__(self):
        token(self.stream_id,"capacity stream",identifier=True)
        integer(self.synthetic_limit_lots,"capacity cap",1,100000)


@dataclass(frozen=True,slots=True)
class QuoteDisruption:
    stream_id:str
    mode:str
    start_at:str
    end_at:str
    delay_seconds:int

    def __post_init__(self):
        token(self.stream_id,"disruption stream",identifier=True)
        choice(self.mode,{"drop","delay"},"quote disruption mode")
        if clock(self.start_at)[0]>clock(self.end_at)[0]:
            raise ValueError("invalid quote disruption window")
        integer(self.delay_seconds,"quote delay",0,600)
        if (self.mode=="drop")!=(self.delay_seconds==0):
            raise ValueError("drop requires zero delay; delay requires positive delay")


@dataclass(frozen=True,slots=True)
class SignalDelay:
    stream_id:str
    start_at:str
    end_at:str
    delay_seconds:int

    def __post_init__(self):
        token(self.stream_id,"signal delay stream",identifier=True)
        if clock(self.start_at)[0]>clock(self.end_at)[0]:
            raise ValueError("invalid signal delay window")
        integer(self.delay_seconds,"signal delay",1,600)


@dataclass(frozen=True,slots=True)
class Case:
    case_id:str
    fee_cents_per_lot:int|None
    max_gross_cents:int|None
    max_evidence_age_seconds:int|None
    capacity_overrides:tuple[Capacity,...]
    quote_disruption:QuoteDisruption|None
    signal_delay:SignalDelay|None

    def __post_init__(self):
        token(self.case_id,"case id",identifier=True)
        if self.fee_cents_per_lot is not None:
            integer(self.fee_cents_per_lot,"fee override",0,10**6)
        if self.max_gross_cents is not None:
            integer(self.max_gross_cents,"gross override",1)
        if self.max_evidence_age_seconds is not None:
            integer(self.max_evidence_age_seconds,"freshness override",1,3600)
        if (type(self.capacity_overrides) is not tuple or len(self.capacity_overrides)>3
                or any(type(v) is not Capacity for v in self.capacity_overrides)
                or len({v.stream_id for v in self.capacity_overrides})!=len(self.capacity_overrides)):
            raise ValueError("invalid bounded capacity overrides")
        if self.quote_disruption is not None and type(self.quote_disruption) is not QuoteDisruption:
            raise ValueError("invalid quote disruption")
        if self.signal_delay is not None and type(self.signal_delay) is not SignalDelay:
            raise ValueError("invalid signal delay")

    @property
    def ex_ante_changed(self):
        return bool(self.capacity_overrides or self.fee_cents_per_lot is not None
                    or self.max_gross_cents is not None or self.max_evidence_age_seconds is not None)

    @property
    def changed(self):
        return self.ex_ante_changed or self.quote_disruption is not None or self.signal_delay is not None

    def document(self):
        return {**asdict(self),"capacity_overrides":[asdict(v) for v in self.capacity_overrides]}


@dataclass(frozen=True,slots=True)
class Plan:
    signal_file_sha256:str
    quote_file_sha256:str
    cutoff_at:str
    cases:tuple[Case,...]

    def __post_init__(self):
        pin(self.signal_file_sha256)
        pin(self.quote_file_sha256)
        cut,_=clock(self.cutoff_at)
        if (type(self.cases) is not tuple or not 2<=len(self.cases)<=MAX_CASES
                or any(type(v) is not Case for v in self.cases)
                or len({v.case_id for v in self.cases})!=len(self.cases)):
            raise ValueError("invalid bounded stress case list")
        if self.cases[0].case_id!="BASE" or self.cases[0].changed or any(not v.changed for v in self.cases[1:]):
            raise ValueError("first unchanged BASE and distinct explicit stress cases required")
        definitions=[canonical({k:v for k,v in case.document().items() if k!="case_id"}) for case in self.cases]
        if len(set(definitions))!=len(definitions):
            raise ValueError("duplicate stress definitions")
        for case in self.cases:
            for change in (case.quote_disruption,case.signal_delay):
                if change is not None and clock(change.start_at)[0]<=cut:
                    raise ValueError("prospective disruptions must start strictly after cutoff")

    def document(self):
        return {"schema":"quantai.multi-paper.stress-plan.v1","mode":"generated-offline-stress",
                "signal_file_sha256":self.signal_file_sha256,"quote_file_sha256":self.quote_file_sha256,
                "cutoff_at":self.cutoff_at,"cases":[v.document() for v in self.cases]}


def parse_plan(value):
    exact_fields(value,{"schema","mode","signal_file_sha256","quote_file_sha256","cutoff_at","cases"})
    choice(value["schema"],{"quantai.multi-paper.stress-plan.v1"},"stress schema")
    choice(value["mode"],{"generated-offline-stress"},"stress mode")
    if type(value["cases"]) is not list or not 2<=len(value["cases"])<=MAX_CASES:
        raise ValueError("invalid bounded case list")
    cases=[]
    for row in value["cases"]:
        args=exact_fields(row,Case.__dataclass_fields__).copy()
        caps=args["capacity_overrides"]
        if type(caps) is not list or len(caps)>3:
            raise ValueError("invalid capacity list")
        args["capacity_overrides"]=tuple(Capacity(**exact_fields(v,Capacity.__dataclass_fields__)) for v in caps)
        for key,kind in (("quote_disruption",QuoteDisruption),("signal_delay",SignalDelay)):
            if args[key] is not None:
                args[key]=kind(**exact_fields(args[key],kind.__dataclass_fields__))
        cases.append(Case(**args))
    return Plan(value["signal_file_sha256"],value["quote_file_sha256"],value["cutoff_at"],tuple(cases))


def plan_bytes(plan):
    return canonical(plan.document())+b"\n"
