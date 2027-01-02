"""Standalone typed unit view of the exact B44 real public archive report.

No modification of the original B44 report or frozen B45 future plan.
"""
from __future__ import annotations

import hashlib

from quantai.data import economic_units as units
from quantai.research import bls_release_gap_surprise as release
from quantai.research import external_strategy_validation as native

B44_BODY = "3c251b7e07e8a1258221ebd9d977ff75175daeee45a81830db06ae3b6ba72361"


def audit(raw24,raw25):
    r=release.audit(raw24,raw25)
    if r["body_sha256"]!=B44_BODY:
        raise ValueError("exact retrospective development body required")
    rows=[]
    for x in r["rows"]:
        period = 1 if x["status"]=="one_month_reported" else 2 if x["status"]=="two_month_only" else None
        value = x["headline_mom_bp"] if period==1 else x["headline_two_month_bp"] if period==2 else None
        metric=None if value is None else units.convert(
            kind="cpi_index_change",native_value=value,native_unit="change_bp",target_unit="change_percent",
            context={"reference_id":"bls_cpi_u_all_items_sa","period_months":period})
        rows.append({"reference_month":x["month"],"archive_status":x["status"],"metric":metric,
                     "documented_embargo_utc":x["documented_embargo_utc"],
                     "original_receipt_verified":False})
    result={"schema":"quantai-bls-archive-economic-unit-view-v1","source_body_sha256":B44_BODY,
            "source_transcription_pins":r["source_transcription_pins"],"rows":rows,
            "native_month_count":len(rows),"one_month_count":sum(x["archive_status"]=="one_month_reported" for x in rows),
            "two_month_count":sum(x["archive_status"]=="two_month_only" for x in rows),
            "unavailable_count":sum(x["metric"] is None for x in rows),
            "source":"U.S. Bureau of Labor Statistics","market_return_established":False,
            "prospective_plan_modified":False}
    return {**result,"body_sha256":hashlib.sha256(native.canonical_json(result)).hexdigest()}
