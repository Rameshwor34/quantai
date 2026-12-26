"""Strict independent receipt pins and preregistered acceptance criteria."""
from __future__ import annotations

import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.quote_stream.model import canonical, choice, exact_fields, strict_json

MAX_PLAN=64*1024
REQUIRED=("source_status_fresh","target_status_fresh","confirmed_terminal_residual",
          "logical_intent_unique","target_status_resource_conditions","independent_ledger_evidence",
          "exposure_source_fresh","comparable_mark_coverage","venue_gross_limits",
          "venue_obligation_limits","currency_gross_limits","currency_obligation_limits",
          "isolated_cash_feasibility","no_execution_authority")
MODES={"gap","recovered","logical_collision","stale_watermark","contradiction_new_intent","contradiction_prior_intent"}
PIN_FIELDS={"status_fixture_file_sha256","status_receipt_sha256","exposure_plan_file_sha256","exposure_receipt_sha256"}
FIELDS={"schema","mode","required_criteria","cases",*PIN_FIELDS}
STATUS={"hold_unknown_or_unmet_review_conditions","eligible_for_manual_review_only","no_remaining_intent"}
EXPOSURE={"hold_unknown_or_limit_condition","eligible_for_manual_exposure_review_only","not_available"}


def parse_plan(p):
    exact_fields(p,FIELDS)
    choice(p["schema"],{"quantai.paper-operational-acceptance.plan.v1"},"schema")
    choice(p["mode"],{"generated-fixed-review-only"},"mode")
    for k in PIN_FIELDS:
        pin(p[k])
    if p["required_criteria"]!=list(REQUIRED):
        raise ValueError("preregistered criteria cannot be weakened, removed or reordered")
    cases=p["cases"]
    if type(cases) is not list or len(cases)!=len(MODES):
        raise ValueError("exact fixed interruption modes required")
    modes=set()
    ids=set()
    previous=0
    for c in cases:
        exact_fields(c,{"case_id","mode","wire_sequence","expected_status_review","expected_exposure_review"})
        token(c["case_id"],"case label",identifier=True)
        choice(c["mode"],MODES,"interruption mode")
        choice(c["expected_status_review"],STATUS,"expected status review")
        choice(c["expected_exposure_review"],EXPOSURE,"expected exposure review")
        wire=integer(c["wire_sequence"],"wire sequence",1,512)
        if wire<=previous or c["case_id"] in ids or c["mode"] in modes:
            raise ValueError("unique sorted interruption cases required")
        previous=wire
        ids.add(c["case_id"])
        modes.add(c["mode"])
    return p


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_PLAN)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("independent acceptance plan pin differs")
    value=parse_plan(strict_json(raw,maximum=MAX_PLAN))
    if raw!=canonical(value)+b"\n":
        raise ValueError("acceptance plan must be exact canonical")
    return value
