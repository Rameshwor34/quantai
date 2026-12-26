"""Bounded source-pinned sensitivity plan and exact controlled transformations."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.paper_microstructure.model import MAX_LOTS, parse_fixture
from quantai.quote_stream.model import canonical, choice, exact_fields, strict_json

MAX_PLAN=64*1024
FIELDS={"schema","mode","fixture_file_sha256","expected_base_receipt_sha256","cases"}
CASE={"case_id","capacity_numerator","capacity_denominator","extra_queue_lots","ack_delay_ms",
      "cancel_delay_ms","fee_cents_per_lot","max_quote_age_ms"}


def parse_plan(plan):
    exact_fields(plan,FIELDS)
    choice(plan["schema"],{"quantai.paper-queue-stress.plan.v1"},"schema")
    choice(plan["mode"],{"fixed-generated-sensitivity-only"},"mode")
    pin(plan["fixture_file_sha256"])
    pin(plan["expected_base_receipt_sha256"])
    cases=plan["cases"]
    if type(cases) is not list or not 2<=len(cases)<=16:
        raise ValueError("bounded fixed sensitivity grid required")
    seen=set()
    for i,c in enumerate(cases):
        exact_fields(c,CASE)
        token(c["case_id"],"case label",identifier=True)
        if c["case_id"] in seen:
            raise ValueError("duplicate case label")
        seen.add(c["case_id"])
        den=integer(c["capacity_denominator"],"capacity denominator",1,100)
        num=integer(c["capacity_numerator"],"capacity numerator",0,den)
        for k in ("extra_queue_lots","ack_delay_ms","cancel_delay_ms","fee_cents_per_lot"):
            integer(c[k],k,0,1000)
        if c["max_quote_age_ms"] is not None:
            integer(c["max_quote_age_ms"],"maximum age",1,10000)
        change=num!=den or any(c[k] for k in ("extra_queue_lots","ack_delay_ms","cancel_delay_ms",
                                              "fee_cents_per_lot","max_quote_age_ms"))
        if (i==0 and (c["case_id"]!="BASE" or change)) or (i>0 and not change):
            raise ValueError("one unchanged BASE then explicit stress cases required")
    return plan


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_PLAN)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("queue stress plan pin mismatch")
    value=parse_plan(strict_json(raw,maximum=MAX_PLAN))
    if raw!=canonical(value)+b"\n":
        raise ValueError("plan must be exact canonical file")
    return value


def transform(data,case):
    transformed=copy.deepcopy(data)
    num,den=case["capacity_numerator"],case["capacity_denominator"]
    source_slots=changed_slots=discarded_numerator=0
    for row in transformed["events"]:
        if row["kind"]=="quote":
            for key in ("bid_capacity_lots","ask_capacity_lots"):
                old=row[key]
                new=old*num//den
                source_slots+=old
                row[key]=new
                changed_slots+=old-new
                discarded_numerator+=(old*num)%den
        elif row["kind"]=="submit":
            row["queue_ahead_lots"]+=case["extra_queue_lots"]
            if row["queue_ahead_lots"]>MAX_LOTS:
                raise ValueError("queue stress exceeds strict bound")
            row["ack_latency_ms"]+=case["ack_delay_ms"]
        else:
            row["cancel_latency_ms"]+=case["cancel_delay_ms"]
    age=case["max_quote_age_ms"]
    if age is not None:
        if age>=data["max_quote_age_ms"]:
            raise ValueError("freshness stress must strictly tighten")
        transformed["max_quote_age_ms"]=age
    parse_fixture(transformed)
    for old,new in zip(data["events"],transformed["events"],strict=True):
        mutable=({"bid_capacity_lots","ask_capacity_lots"} if old["kind"]=="quote" else
                 {"queue_ahead_lots","ack_latency_ms"} if old["kind"]=="submit" else {"cancel_latency_ms"})
        if any(old[k]!=new[k] for k in old.keys()-mutable):
            raise ArithmeticError("stress silently changed fixed observation or intent")
    return transformed,{"declared_capacity_original_lots":source_slots,"declared_capacity_removed_lots":changed_slots,
                        "declared_capacity_retained_lots":source_slots-changed_slots,
                        "floor_fraction_discarded_numerator":discarded_numerator,"floor_fraction_denominator":den,
                        "unchanged_price_intent_and_observation_clocks":True}
