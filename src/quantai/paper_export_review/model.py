"""Bounded immutable-by-pin scenario declaration and exact synthetic alterations."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from quantai.forward_paper.model import pin, token
from quantai.paper.journal import read_bounded
from quantai.paper.model import integer
from quantai.quote_stream.model import canonical, choice, exact_fields, strict_json

MAX_PLAN=64*1024
FIELDS={"schema","mode","export_file_sha256","signal_file_sha256","quote_file_sha256",
        "expected_paper_receipt_sha256","cases"}
CASE_FIELDS={"case_id","patches","drop_sequences","coverage"}
PATCH_FIELDS={"sequence","field","before","after"}
PATCHABLE={"kind","source_at","order_id","symbol","side","lots","limit_cents","tif",
           "price_cents","gross_cents","fee_cents","reason"}


def parse_plan(value):
    exact_fields(value,FIELDS)
    choice(value["schema"],{"quantai.paper-export-review.plan.v1"},"schema")
    choice(value["mode"],{"synthetic-fixed-review-only"},"mode")
    for name in FIELDS-{"schema","mode","cases"}:
        pin(value[name])
    cases=value["cases"]
    if type(cases) is not list or not 2<=len(cases)<=16:
        raise ValueError("bounded fixed case grid required")
    ids=set()
    for i,case in enumerate(cases):
        exact_fields(case,CASE_FIELDS)
        token(case["case_id"],"review case id",identifier=True)
        if case["case_id"] in ids:
            raise ValueError("duplicate review case")
        ids.add(case["case_id"])
        if case["coverage"] is not None:
            choice(case["coverage"],{"prefix"},"coverage override")
        drops=case["drop_sequences"]
        patches=case["patches"]
        if type(drops) is not list or len(drops)>32 or type(patches) is not list or len(patches)>32:
            raise ValueError("bounded synthetic alterations required")
        for sequence in drops:
            integer(sequence,"dropped sequence",1,10000)
        if drops!=sorted(set(drops)):
            raise ValueError("unique sorted dropped sequences required")
        keys=set()
        for change in patches:
            exact_fields(change,PATCH_FIELDS)
            integer(change["sequence"],"changed sequence",1,10000)
            choice(change["field"],PATCHABLE,"patchable field")
            key=(change["sequence"],change["field"])
            if key in keys or change["sequence"] in drops:
                raise ValueError("ambiguous synthetic alteration")
            keys.add(key)
            for name in ("before","after"):
                v=change[name]
                if type(v) is int:
                    integer(v,"integer patch",0,10**12)
                elif type(v) is str:
                    token(v,"bounded patch")
                else:
                    raise ValueError("patch must be a bounded scalar")
            if type(change["before"]) is not type(change["after"]) or change["before"]==change["after"]:
                raise ValueError("patch must change value without type coercion")
        changed=bool(drops or patches or case["coverage"])
        if (i==0 and (case["case_id"]!="BASE" or changed)) or (i>0 and not changed):
            raise ValueError("one unchanged baseline followed by explicit altered cases required")
    return value


def load_plan(path:Path,expected):
    raw=read_bounded(path,MAX_PLAN)
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("review plan differs from independent pin")
    value=parse_plan(strict_json(raw,maximum=MAX_PLAN))
    if raw!=canonical(value)+b"\n":
        raise ValueError("review plan must be canonical")
    return value


def transform(data,case):
    """Copy input; exact prior value and all duplicate redeliveries must agree."""
    new=copy.deepcopy(data)
    for change in case["patches"]:
        rows=[r for r in new["rows"] if r["sequence"]==change["sequence"]]
        field=change["field"]
        if not rows or any(field not in r or r[field]!=change["before"] for r in rows):
            raise ValueError("fixed alteration precondition does not match pinned export")
        for row in rows:
            row[field]=change["after"]
    present={r["sequence"] for r in new["rows"]}
    if not set(case["drop_sequences"])<=present:
        raise ValueError("drop sequence missing from original source")
    new["rows"]=[r for r in new["rows"] if r["sequence"] not in case["drop_sequences"]]
    if case["coverage"] is not None:
        if case["coverage"]==new["coverage"]:
            raise ValueError("coverage declaration did not change")
        new["coverage"]=case["coverage"]
    return new
