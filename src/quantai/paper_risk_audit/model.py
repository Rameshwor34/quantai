"""Policy manifest with external source pins, strict fixed scenario and witness."""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path

from quantai.forward_paper.model import pin
from quantai.paper.journal import read_bounded
from quantai.quote_stream.model import canonical, choice, clock, exact_fields, strict_json

from .breaker import Limits

MAX_POLICY=16*1024


@dataclass(frozen=True,slots=True)
class Plan:
    signal_file_sha256:str
    quote_file_sha256:str
    cutoff_at:str
    limits:Limits

    def __post_init__(self):
        pin(self.signal_file_sha256)
        pin(self.quote_file_sha256)
        clock(self.cutoff_at)
        if type(self.limits) is not Limits:
            raise ValueError("strict risk limits required")

    def document(self):
        return {"schema":"quantai.paper-risk-audit.plan.v1","mode":"offline-generated-shadow-audit",**asdict(self)}


def parse_plan(value):
    exact_fields(value,{"schema","mode",*Plan.__dataclass_fields__})
    choice(value["schema"],{"quantai.paper-risk-audit.plan.v1"},"schema")
    choice(value["mode"],{"offline-generated-shadow-audit"},"mode")
    return Plan(value["signal_file_sha256"],value["quote_file_sha256"],value["cutoff_at"],
                Limits(**exact_fields(value["limits"],Limits.__dataclass_fields__)))


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_POLICY)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("risk plan differs from independent SHA-256 pin")
    plan=parse_plan(strict_json(raw,maximum=MAX_POLICY))
    if raw!=canonical(plan.document())+b"\n":
        raise ValueError("risk plan must be canonical")
    return plan
