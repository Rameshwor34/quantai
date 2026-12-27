"""Offline issuer-level annual asset turnover, same-accession economic feature.

The SEC-tagged revenue numerator and beginning/end tagged Assets must be from
one matching report accession. Current aggregation and caller-declared capture
cannot establish original dissemination or historical as-issued facts.
"""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from fractions import Fraction
from pathlib import Path

from quantai.paper.journal import read_bounded
from quantai.research.sec_fundamentals_admission import (
    CAP,
    cik,
    day,
    eligible_time,
    exact_json,
    facts,
    hash_obj,
    instant,
    pin,
    source_url,
    submissions,
)

SCHEMA = "quantai-sec-annual-asset-turnover-manifest-v1"
TAGS = {"assets": "Assets", "revenue": "RevenueFromContractWithCustomerExcludingAssessedTax"}
FORMS = ("10-K", "10-K/A")
MAX_QUERIES = 8


def _manifest(raw):
    m = exact_json(raw)
    if (type(m) is not dict or set(m) != {"schema", "classification", "cik", "sources", "queries"}
            or m["schema"] != SCHEMA
            or m["classification"] not in ("generated_fixture", "user_supplied_unverified_SEC_export")
            or cik(m["cik"]) != m["cik"]):
        raise ValueError("fixed annual turnover manifest")
    if type(m["sources"]) is not dict or set(m["sources"]) != {"assets", "revenue", "submissions"}:
        raise ValueError("three distinct source roles")
    for role, s in m["sources"].items():
        url = source_url(m["cik"], TAGS.get(role, "Assets"), "submissions" if role == "submissions" else "concept")
        if (type(s) is not dict or set(s) != {"sha256", "bytes", "url", "captured_utc"}
                or type(s["bytes"]) is not int or not 0 < s["bytes"] <= CAP or s["url"] != url):
            raise ValueError("source descriptor")
        instant(s["captured_utc"])
    if type(m["queries"]) is not list or not 1 <= len(m["queries"]) <= MAX_QUERIES:
        raise ValueError("bounded annual queries")
    seen = set()
    for q in m["queries"]:
        if (type(q) is not dict or set(q) != {"period_start", "period_end", "cutoff_utc", "mode"}
                or q["mode"] not in ("capture_only", "retrospective_proxy")):
            raise ValueError("exact query shape")
        lo, hi = day(q["period_start"]), day(q["period_end"])
        day((lo - timedelta(days=1)).isoformat())
        if not 335 <= (hi - lo).days + 1 <= 395 or instant(q["cutoff_utc"]).date() < hi:
            raise ValueError("explicit annual duration and later cutoff")
        key = (q["period_start"], q["period_end"], q["cutoff_utc"], q["mode"])
        if key in seen:
            raise ValueError("duplicate query")
        seen.add(key)
    return m


def _concept_manifest(m, role):
    return {"cik": m["cik"], "taxonomy": "us-gaap", "tag": TAGS[role],
            "sources": {"concept": m["sources"][role], "submissions": m["sources"]["submissions"]}}


def _annual_submissions(obj, m):
    metadata, older = submissions(obj, _concept_manifest(m, "assets"))
    recent = obj["filings"]["recent"]
    if type(recent.get("reportDate")) is not list or len(recent["reportDate"]) != len(metadata):
        raise ValueError("explicit native reportDate array required")
    result = {}
    for a, date_label in zip(recent["accessionNumber"], recent["reportDate"], strict=True):
        filed, accepted, form = metadata[a]
        if form not in FORMS:
            continue
        # Unassigned annual amendments may affect the requested report; do not guess.
        report_day = None if date_label == "" else day(date_label)
        if report_day is not None and (report_day > filed or report_day > accepted.date()):
            raise ValueError("annual report date after filing/acceptance")
        result[a] = {"filed": filed, "accepted": accepted, "form": form, "report_day": report_day}
    return result, older


def _query(sub, revenue, assets, m, q):
    cutoff = instant(q["cutoff_utc"])
    period_end = day(q["period_end"])
    start_asset = (day(q["period_start"]) - timedelta(days=1)).isoformat()
    row = {"query": q, "status": None, "eligible_matching_report_accessions": 0,
           "eligible_unassigned_annual_accessions": 0, "selected_accession_commitment": None,
           "operand_commitments": None, "asset_turnover": None, "missing_roles": None}
    if q["mode"] == "capture_only" and max(instant(s["captured_utc"]) for s in m["sources"].values()) >= cutoff:
        return {**row, "status": "capture_not_strictly_prior"}
    eligible = [(a, f) for a, f in sub.items() if eligible_time(f["filed"], f["accepted"]) < cutoff]
    matching = [(a, f) for a, f in eligible if f["report_day"] == period_end]
    unassigned = [(a, f) for a, f in eligible if f["report_day"] is None and f["accepted"].date() >= period_end]
    row["eligible_matching_report_accessions"] = len(matching)
    row["eligible_unassigned_annual_accessions"] = len(unassigned)
    if not matching:
        return {**row, "status": "no_eligible_exact_report_accession"}
    newest = max(f["accepted"] for _, f in matching)
    if any(f["accepted"] >= newest for _, f in unassigned):
        return {**row, "status": "unassigned_recent_annual_filing_may_affect_report"}
    candidates = [(a, f) for a, f in matching if f["accepted"] == newest]
    if len(candidates) != 1:
        return {**row, "status": "ambiguous_latest_acceptance"}
    a, filing = candidates[0]
    row["selected_accession_commitment"] = hash_obj({"cik": m["cik"], "accession": a})
    # Require latest selected filing's own complete facts. No fallback to an older
    # filing when a known amendment lacks one or more operands.
    selected = {
        "annual_revenue": [f for f in revenue if f["accn"] == a and f["start"] == q["period_start"]
                           and f["end"] == q["period_end"]],
        "beginning_assets": [f for f in assets if f["accn"] == a and f["start"] is None and f["end"] == start_asset],
        "ending_assets": [f for f in assets if f["accn"] == a and f["start"] is None and f["end"] == q["period_end"]],
    }
    if any(len(v) > 1 for v in selected.values()):
        return {**row, "status": "ambiguous_same_accession_operands"}
    if any(f["filed"] != filing["filed"].isoformat() or f["form"] != filing["form"]
           for possible in selected.values() for f in possible):
        return {**row, "status": "fact_filing_metadata_conflict"}
    # A declared concept capture before the accession's acceptance cannot support
    # its own selected fact, even if its calendar filing date is the same day.
    if any(v and filing["accepted"] > instant(m["sources"]["revenue" if k == "annual_revenue" else "assets"]["captured_utc"])
           for k, v in selected.items()):
        return {**row, "status": "fact_acceptance_after_declared_concept_capture"}
    missing = sorted(k for k, v in selected.items() if not v)
    if missing:
        return {**row, "status": "latest_report_missing_operands_no_fallback", "missing_roles": missing}
    row["operand_commitments"] = {k: hash_obj(v[0]) for k, v in sorted(selected.items())}
    x = {k: Fraction(v[0]["value"]) for k, v in selected.items()}
    if x["annual_revenue"] < 0 or x["beginning_assets"] <= 0 or x["ending_assets"] <= 0:
        return {**row, "status": "nonpositive_assets_or_negative_tagged_revenue"}
    avg = (x["beginning_assets"] + x["ending_assets"]) / 2
    ratio = x["annual_revenue"] / avg
    return {**row, "status": "same_accession_feature_available_conditional",
            "asset_turnover": {"numerator": ratio.numerator, "denominator": ratio.denominator,
                               "unit": "USD/USD dimensionless annual tagged-revenue over average endpoint tagged assets"}}


def receipt(root: Path, expected_manifest_sha256: str) -> bytes:
    raw = read_bounded(root / "manifest.json", 32768)
    pin(raw, expected_manifest_sha256)
    m = _manifest(raw)
    payload = {}
    for role, desc in m["sources"].items():
        b = read_bounded(root / (role + ".json"), CAP)
        pin(b, desc["sha256"])
        if len(b) != desc["bytes"]:
            raise ValueError("source length mismatch")
        payload[role] = exact_json(b)
    sub, older = _annual_submissions(payload["submissions"], m)
    assets, assets_other = facts(payload["assets"], _concept_manifest(m, "assets"))
    revenue, revenue_other = facts(payload["revenue"], _concept_manifest(m, "revenue"))
    result = {"schema": "quantai-sec-annual-asset-turnover-report-v1", "classification": m["classification"],
              "input_manifest_sha256": expected_manifest_sha256,
              "source_pins": {k: v["sha256"] for k, v in m["sources"].items()},
              "issuer_commitment": hash_obj(m["cik"]),
              "scope": "prespecified explicit annual US-GAAP tagged fact feature, same report accession only; local/private",
              "coverage": {"recent_annual_accessions": len(sub), "older_references_not_loaded": older,
                           "native_assets_facts": len(assets), "native_revenue_facts": len(revenue),
                           "non_USD_groups_not_used": assets_other + revenue_other},
              "limitations": ["conservative retrospective acceptance/filed-date proxy is not first dissemination",
                              "later comparative facts in a different fiscal report not admitted; prior reports may be incomplete",
                              "scope is issuer-level tagged revenue, not total issuer revenue if taxonomy coverage differs",
                              "beginning asset date is exactly one calendar day before annual revenue start; no YTD or currency conversion",
                              "asset turnover is a descriptive accounting feature, not a security value or forecast",
                              "no historical as-issued, issuer-to-security mapping, acquisition authorization or commercial rights proof",
                              "reported ratio may be sensitive; real outputs private unless authorized"],
              "queries": [_query(sub, revenue, assets, m, q) for q in m["queries"]],
              "claims": {"actual_official_capture_verified": False, "historical_as_issued": False,
                         "commercial_clearance": False, "investment_signal": False, "raw_USD_values_exported": False}}
    return json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def receipt_sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()
