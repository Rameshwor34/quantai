"""Binding source declarations and information clocks to the finance replay.

Checks local input consistency and pinned source routing, not vendor
truth, proof of authorized acquisition, or actual historical availability.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pandas as pd

from quantai.research.commercial_sources import POLICY_SHA256, assess_lineage, load_policy

SHA = re.compile(r"[0-9a-f]{64}\Z")
BASE_ROLES = ("weights", "returns", "benchmark_returns", "benchmark_coverage", "risk_free_returns")
ROLE_FIELDS = {"lineage", "methodology_reference", "comparison_status", "comparison_receipt_sha256", "known_error_status", "records"}
QUARANTINE_FIELDS = {"excluded_source_receipt_sha256", "excluded_input_row_sha256", "review_receipt_sha256"}
ROW_FIELDS = {"event_at", "provider_published_at", "ingested_at", "revision_at", "row_sha256", "source_receipt_sha256"}
RIGHTS_FIELDS = {"acquisition", "local_analysis", "derived_output", "redistribution", "review_receipt_sha256"}


def content_sha256(value) -> str:
    """Stable canonical JSON digest for exactly the supplied logical content."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def _fields(value, expected, label):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError(f"{label} must contain the exact documented fields")


def _digest(value, label):
    if type(value) is not str or not SHA.fullmatch(value):
        raise ValueError(f"{label} needs a lowercase SHA-256 commitment")


def _stamp(value, label):
    # No local-machine timezone, date-only label or invented release instant.
    if type(value) is not str or "T" not in value or not (value.endswith("Z") or value.endswith("+00:00")):
        raise ValueError(f"{label} needs an explicit UTC timestamp, not a date label")
    t = pd.Timestamp(value)
    if pd.isna(t) or t.utcoffset() is None or t.utcoffset().total_seconds() != 0:
        raise ValueError(f"{label} must be a valid UTC timestamp")
    return t


def _row_digest(role, date, assets, row, currency_conversion=None, base_currency=None, cash_accrual_policy=None):
    # Include axes and role so rows cannot be reassigned between periods,
    # instruments or distinct series while keeping a matching digest.
    value = {"role": role, "date": date,
             "assets": assets if role in {"weights", "returns", "sigma", "adv", "eligible", "fx_open", "fx_close"} else None,
             "value": row}
    if currency_conversion is not None and role in {"returns", "fx_open", "fx_close", "adv", "sigma"}:
        value["currency_conversion"] = currency_conversion
        value["base_currency"] = base_currency
    if cash_accrual_policy is not None and role == "cash_annual_bps":
        value["cash_accrual_policy"] = cash_accrual_policy
    return content_sha256(value)


def _quarantine_declarations(contract, roles, version):
    """Caller-attested exclusions, shared across every operand; never source-truth proof."""
    bad_receipts, bad_rows = set(), set()
    per_role = {}
    for role in roles:
        info = contract["roles"][role]
        _fields(info, ROLE_FIELDS | ({"quarantine"} if version == 2 else set()), f"{role} source")
        status = info["known_error_status"]
        if type(status) is not str or status not in {"none_declared", "quarantined_declared"}:
            raise ValueError("unresolved source errors must be quarantined before replay")
        if version == 1:
            if status == "quarantined_declared":
                raise ValueError("known errors must be quarantined with an explicit v2 exclusion receipt; "
                                 "v1 declaration alone cannot verify exclusion")
            continue
        q = info["quarantine"]
        if status == "none_declared":
            if q is not None:
                raise ValueError("a quarantine exclusion requires quarantined_declared status")
            per_role[role] = {"excluded_source_receipts": 0, "excluded_input_rows": 0}
            continue
        _fields(q, QUARANTINE_FIELDS, "quarantine exclusion receipt")
        _digest(q["review_receipt_sha256"], "quarantine review receipt")
        groups = []
        for k in ("excluded_source_receipt_sha256", "excluded_input_row_sha256"):
            values = q[k]
            if type(values) is not list or len(values) > 10000:
                raise ValueError("bounded explicit quarantine digest list required")
            for item in values:
                _digest(item, "quarantine exclusion")
            if len(set(values)) != len(values):
                raise ValueError("duplicate quarantine exclusion digest")
            groups.append(set(values))
        receipts, rows = groups
        if not receipts and not rows:
            raise ValueError("declared quarantine requires at least one excluded receipt or row")
        bad_receipts.update(receipts)
        bad_rows.update(rows)
        per_role[role] = {"excluded_source_receipts": len(receipts), "excluded_input_rows": len(rows)}
    return bad_receipts, bad_rows, per_role


def review_source_contract(payload: dict, policy_path: Path) -> dict:
    """Admit a declared source contract; for real research it is mandatory.

    The date vector is the explicit, same-session end-of-period schedule.
    Weights are decisions at those instants. Static-weight cost inputs for
    bar t must be available by the preceding decision cutoff; cash-funded
    cost and eligibility inputs are indexed by the decision bar and must
    be available then. Return and rate outcomes
    may be ingested after the bar, but no later than the evaluation cutoff.
    This narrow contract does not represent cross-session market clocks.
    """
    scope = payload["data_scope"]
    contract = payload.get("source_contract")
    if contract is None:
        if scope != "synthetic":
            raise ValueError("real research requires a complete source contract before metrics can be produced")
        return {"status": "synthetic_no_source_claim", "input_canonical_sha256": content_sha256(payload),
                "rights_verified": False, "data_lineage_verified": False, "source_correctness_verified": False,
                "commercial_release_cleared": False}
    _fields(contract, {"schema", "evaluation_at", "roles", "rights"}, "source contract")
    schema = contract["schema"]
    if type(schema) is not str or schema not in {"quantai-finance-source-contract-v1", "quantai-finance-source-contract-v2"}:
        raise ValueError("unsupported source contract schema")
    version = 2 if schema.endswith("-v2") else 1
    roles = list(BASE_ROLES) + [role for role in ("sigma", "adv", "eligible", "fx_open", "fx_close", "cash_annual_bps") if role in payload]
    _fields(contract["roles"], roles, "source roles")
    bad_receipts, bad_rows, quarantine = _quarantine_declarations(contract, roles, version)
    if type(contract["rights"]) is not dict:
        raise ValueError("source rights must be explicit by registered source ID")
    policy = load_policy(policy_path)
    dates = [_stamp(s, "evaluation period end") for s in payload["dates"]]
    initial = _stamp(payload["initial_valuation_time"], "initial valuation")
    evaluation_at = _stamp(contract["evaluation_at"], "evaluation cutoff")
    if not dates or len(dates) > 10000 or not all(a < b for a, b in zip([initial, *dates[:-1]], dates, strict=True)) or evaluation_at < dates[-1]:
        raise ValueError("period ends must increase from initial valuation through evaluation cutoff")
    leaves = set()
    summaries = {}
    source_classes = set()
    for role in roles:
        info = contract["roles"][role]
        _fields(info["lineage"], {"nodes", "target"}, "declared lineage")
        if not isinstance(info["lineage"]["nodes"], dict) or not all(type(v) is list for v in info["lineage"]["nodes"].values()):
            raise ValueError("source lineage edges must be JSON lists")
        nodes = {k: tuple(v) for k, v in info["lineage"]["nodes"].items()}
        if info["lineage"]["target"] != "role-" + role.replace("_", "-"):
            raise ValueError("source lineage target must identify its operand")
        routing = assess_lineage(policy, nodes, info["lineage"]["target"])
        for source in routing["declared_sources"]:
            name, cls = source["source_id"], source["class"]
            if cls in {"unknown-source", "access-blocked"}:
                raise ValueError(f"{role} source {name} has no admitted local access; resolve source policy first")
            if (scope == "synthetic") != (cls == "synthetic-fixture"):
                raise ValueError("synthetic and real source lanes must not be mixed")
            leaves.add(name)
            source_classes.add(cls)
        if type(info["methodology_reference"]) is not str or not info["methodology_reference"].strip():
            raise ValueError("source-specific methodology reference required")
        if info["comparison_status"] == "declared_review":
            _digest(info["comparison_receipt_sha256"], "independent comparison receipt")
        elif info["comparison_status"] != "not_reviewed" or info["comparison_receipt_sha256"] is not None:
            raise ValueError("independent comparison must be declared with receipt or explicitly not reviewed")
        records = info["records"]
        if type(records) is not list or len(records) != len(dates) or len(payload[role]) != len(dates):
            raise ValueError(f"{role} needs one dated source receipt per declared row")
        counts = {"rows": len(records), "publication_unknown": 0, "revisions_declared": 0}
        for i, record in enumerate(records):
            _fields(record, ROW_FIELDS, f"{role} row receipt")
            event = _stamp(record["event_at"], "source event")
            ingest = _stamp(record["ingested_at"], "local ingest")
            publication = _stamp(record["provider_published_at"], "provider publication") if record["provider_published_at"] is not None else None
            revision = _stamp(record["revision_at"], "provider revision") if record["revision_at"] is not None else None
            if not (event <= ingest <= evaluation_at) or (publication is not None and not event <= publication <= ingest):
                raise ValueError(f"{role} row chronology is impossible or exceeds evaluation cutoff")
            if revision is not None and (publication is None or not publication <= revision <= ingest):
                raise ValueError(f"{role} revision cannot precede publication or follow ingestion")
            if role in {"sigma", "adv", "eligible"}:
                # Static replay uses execution-bar inputs; the cash-funded
                # engine instead consumes the preceding decision row.
                cash_funded = "execution_policy" in payload
                cutoff = dates[i] if cash_funded else (dates[i-1] if i else initial)
                if ingest > cutoff:
                    label = "declared decision cutoff" if cash_funded else "prior decision cutoff"
                    raise ValueError(f"{role} was unavailable at the {label}")
            elif role in {"fx_open", "cash_annual_bps"}:
                cutoff = dates[i-1] if i else initial
                if event != cutoff or ingest > cutoff:
                    raise ValueError("opening FX must be observed at the opening valuation cutoff" if role == "fx_open"
                                     else "cash annual quote must be observed at the opening valuation cutoff")
            elif role == "weights":
                if event != dates[i] or ingest > dates[i]:
                    raise ValueError("weights require a decision receipt available at that period end")
            elif event != dates[i]:
                raise ValueError(f"{role} event must match the return period end in this single-session lane")
            _digest(record["source_receipt_sha256"], "source receipt")
            _digest(record["row_sha256"], "input row")
            if record["source_receipt_sha256"] in bad_receipts or record["row_sha256"] in bad_rows:
                raise ValueError(f"{role} includes a quarantined source receipt or input row; replay withheld")
            if record["row_sha256"] != _row_digest(role, payload["dates"][i], payload["assets"], payload[role][i],
                                                         payload.get("currency_conversion"), payload["currency"],
                                                         payload.get("cash_accrual_policy")):
                raise ValueError(f"{role} input does not match its declared row receipt")
            counts["publication_unknown"] += publication is None
            counts["revisions_declared"] += revision is not None
        summaries[role] = {**counts, "comparison_status": info["comparison_status"],
                           "known_error_status": info["known_error_status"]}
        if version == 2:
            summaries[role]["quarantine_declarations"] = quarantine[role]
    _fields(contract["rights"], leaves, "per-source rights")
    for source, rights in contract["rights"].items():
        _fields(rights, RIGHTS_FIELDS, "local source rights")
        if rights["acquisition"] != "declared_authorized" or rights["local_analysis"] != "declared_authorized":
            raise ValueError(f"{source} lacks declared permission for acquisition or local research")
        if rights["derived_output"] not in {"private_only", "unreviewed", "declared_authorized"} or rights["redistribution"] not in {"not_authorized", "unreviewed", "declared_authorized"}:
            raise ValueError("derived output and redistribution rights require distinct declarations")
        _digest(rights["review_receipt_sha256"], "rights review receipt")
    result = {"status": "declared_contract_consistent_not_independently_verified", "input_canonical_sha256": content_sha256(payload),
            "source_policy_sha256": POLICY_SHA256, "source_count": len(leaves), "source_classes": sorted(source_classes),
            "role_support": summaries, "rights_verified": False, "data_lineage_verified": False,
            "source_correctness_verified": False, "commercial_release_cleared": False,
            "scope": "Caller-declared methodology, rights, source receipts and UTC clocks; no underlying source bytes or third-party review inspected."}
    if version == 2:
        result["quarantine"] = {"status": "declared_exclusions_absent_from_admitted_rows",
                                "excluded_source_receipts": len(bad_receipts),
                                "excluded_input_rows": len(bad_rows),
                                "all_known_errors_independently_identified": False,
                                "source_truth_verified": False}
    return result
