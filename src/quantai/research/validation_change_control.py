"""Two-revision, aggregate-only private validation change control."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from quantai.paper.model import canonical
from quantai.research.dossier_v2_receipt_checks import verify_forecast
from quantai.research.external_strategy_validation import read_local, write_receipt
from quantai.research.local_evidence_dossier import _checked_json, verify_external

SCHEMA = "quantai-validation-change-revision-v1"
RECEIPT = "quantai-validation-change-control-v1"
MAX_MANIFEST = 16384
MAX_RECEIPT = 256 * 1024
FAMILIES = {
    "strategy": ("quantai-external-strategy-validation-v1", "descriptive_only",
                 "content_sha256", {"input", "declarations", "coverage", "strategy", "benchmark",
                                    "paired", "cost_sensitivity", "provenance", "limitations"}),
    "forecast": ("quantai-external-forecast-validation-v1", "descriptive_only",
                 "content_sha256", {"input", "declarations", "coverage", "model", "baseline",
                                    "paired", "uncertainty", "provenance", "limitations"}),
    "portfolio": ("quantai-private-portfolio-valuation-v1", "private_descriptive_fixed_basket_only",
                  "content_sha256", {"input", "declarations", "coverage", "complete_portfolio",
                                     "currency_exposures", "limitations"}),
    "ledger": ("quantai-executed-fill-reconciliation-v1", "private_offline_exact_arithmetic_only",
               "body_sha256", {"status", "input", "account_currency", "coverage", "cash", "inventory",
                               "cash_conservation", "arithmetic_units", "ordering", "limitations"}),
}
ISSUES = frozenset(("none", "changed_data", "changed_method", "changed_declarations", "coverage",
                    "reconciliation", "rights_unresolved", "unknown"))
RETEST = frozenset(("not_requested", "pending", "declared_completed"))
REVIEWER = frozenset(("not_declared", "declared_requested", "declared_ready"))
PIN = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}\.json\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])\Z", re.I)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def require(condition, message: str) -> None:
    if not condition:
        raise ValueError(message)


def pin(value) -> str:
    require(type(value) is str and PIN.fullmatch(value) is not None, "independent SHA-256 required")
    return value


def fields(value, names: set[str]) -> dict:
    require(type(value) is dict and set(value) == names, "unexpected exact fields")
    return value


def enum(value, allowed) -> str:
    require(type(value) is str and value in allowed, "unknown categorical declaration")
    return value


def filename(value) -> str:
    require(type(value) is str and NAME.fullmatch(value) is not None, "safe JSON basename required")
    require(DEVICE.fullmatch(value[:-5]) is None, "unsafe reserved filename")
    return value


def pinned_read(path: Path, sha: str, limit: int) -> bytes:
    expected = pin(sha)
    raw = read_local(path, limit=limit)
    require(digest(raw) == expected, "pinned local file mismatch")
    return raw


def bounded_json(raw: bytes) -> dict:
    try:
        result = _checked_json(raw)
        require(type(result) is dict, "JSON object required")
        return result
    except (RecursionError, OverflowError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError("invalid bounded strict JSON") from exc


def evidence(kind: str, raw: bytes, expected: str) -> dict:
    """Check pinned native envelope, selected summary identities, no source replay."""
    require(type(raw) is bytes and 0 < len(raw) <= MAX_RECEIPT, "invalid receipt size")
    require(digest(raw) == pin(expected), "independent receipt digest mismatch")
    schema, scope, checksum, names = FAMILIES[kind]
    body = fields(bounded_json(raw), names | {"schema", "scope", checksum}).copy()
    claimed = pin(body.pop(checksum))
    require(body["schema"] == schema and body["scope"] == scope, "native family or scope mismatch")
    require(digest(canonical(body)) == claimed, "native body digest mismatch")
    require(canonical({**body, checksum: claimed}) + b"\n" == raw, "noncanonical native receipt")
    inp = fields(body["input"], {"sha256", "bytes"})
    pin(inp["sha256"])
    require(type(inp["bytes"]) is int and 0 < inp["bytes"] <= 1024 * 1024, "invalid input byte count")
    require(type(body["coverage"]) is dict, "coverage object required")
    if kind == "strategy":
        verify_external(raw)
        native_status = "descriptive_support_present"
    elif kind == "forecast":
        verify_forecast(raw)
        count = body["paired"]["count"]
        require(type(count) is int and count >= 0, "invalid forecast paired support")
        native_status = "descriptive_support_present" if count else "support_withheld"
    elif kind == "portfolio":
        result = fields(body["complete_portfolio"], {
            "nav_complete", "nav_base_minor", "cash_base_minor", "position_base_minor",
            "nonbase_currency_value_fraction", "currency_value_hhi",
        })
        require(type(result["nav_complete"]) is bool, "invalid NAV completion")
        amounts = [v for k, v in result.items() if k != "nav_complete"]
        require(all(v is not None for v in amounts) if result["nav_complete"] else all(v is None for v in amounts),
                "inconsistent NAV withholding")
        native_status = "declared_snapshot_complete" if result["nav_complete"] else "support_withheld"
    else:
        status = enum(body["status"], {"matched_declared_snapshots", "snapshot_mismatch"})
        inventory = fields(body["inventory"], {"matching_count", "mismatch_count", "conservation"})
        mismatch = inventory["mismatch_count"]
        require(type(mismatch) is int and mismatch >= 0 and type(inventory["conservation"]) is bool
                and type(body["cash_conservation"]) is bool, "invalid ledger reconciliation summaries")
        cash = body["cash"]
        require(type(cash) is dict and type(cash.get("computed_minus_declared_closing")) is str,
                "ledger difference absent")
        matched = cash["computed_minus_declared_closing"] == "0" and mismatch == 0
        # This check only relates declared zero/mismatch to the native status.
        require(matched == (status == "matched_declared_snapshots"), "inconsistent ledger status")
        native_status = ("declared_snapshots_match" if matched and inventory["conservation"]
                         and body["cash_conservation"] else "reconciliation_blocked")
    declarations = (body["declarations"] if kind != "ledger" else
                    {k: body[k] for k in ("account_currency", "arithmetic_units", "ordering")})
    require(type(declarations) is dict, "invalid native declarations")
    return {"receipt_sha": expected, "input_sha": inp["sha256"],
            "declaration_sha": digest(canonical(declarations)), "support": native_status}


def load_revision(path: Path, expected: str, number: int, prior_sha: str | None) -> dict:
    raw = pinned_read(path, expected, MAX_MANIFEST)
    manifest = fields(bounded_json(raw), {"schema", "revision", "prior_revision_sha256", "families"})
    require(manifest["schema"] == SCHEMA and type(manifest["revision"]) is int
            and manifest["revision"] == number and manifest["prior_revision_sha256"] == prior_sha,
            "revision lineage mismatch")
    slots = fields(manifest["families"], set(FAMILIES))
    seen = {path.name.casefold()}
    seen_pins = set()
    result = {}
    for kind, row in slots.items():
        row = fields(row, {"evidence_file", "evidence_sha256", "issue", "retest", "reviewer"})
        issue = enum(row["issue"], ISSUES)
        retest = enum(row["retest"], RETEST)
        reviewer = enum(row["reviewer"], REVIEWER)
        if row["evidence_file"] is None:
            require(row["evidence_sha256"] is None and retest != "declared_completed",
                    "absent evidence cannot declare completed retest")
            facts = None
        else:
            name = filename(row["evidence_file"])
            sha = pin(row["evidence_sha256"])
            require(name.casefold() not in seen and sha not in seen_pins, "duplicate evidence identity")
            seen.add(name.casefold())
            seen_pins.add(sha)
            facts = evidence(kind, pinned_read(path.parent / name, sha, MAX_RECEIPT), sha)
        result[kind] = {"issue": issue, "retest": retest, "reviewer": reviewer, "facts": facts}
    return result


def classify(prior: dict | None, current: dict) -> dict:
    a = prior["facts"] if prior else None
    b = current["facts"]
    if prior is None:
        change = "initial_evidence" if b else "initial_absence"
    elif a is None:
        change = "added" if b else "still_absent"
    elif b is None:
        change = "removed"
    elif a["receipt_sha"] == b["receipt_sha"]:
        change = "identical_receipt"
    elif a["input_sha"] != b["input_sha"] and a["declaration_sha"] != b["declaration_sha"]:
        change = "input_and_declarations_changed"
    elif a["input_sha"] != b["input_sha"]:
        change = "input_changed"
    elif a["declaration_sha"] != b["declaration_sha"]:
        change = "declarations_changed"
    else:
        change = "receipt_only_changed"
    reasons = []
    if b is None:
        reasons.append("obtain_pinned_native_receipt")
        if change == "removed":
            reasons.append("review_removed_evidence")
    else:
        if b["support"] in ("support_withheld", "reconciliation_blocked"):
            reasons.append("resolve_native_support_or_reconciliation")
        if change == "receipt_only_changed":
            reasons.append("investigate_same_input_declaration_receipt_difference")
        if change in ("added", "input_changed", "declarations_changed", "input_and_declarations_changed",
                      "receipt_only_changed"):
            if current["issue"] == "none":
                reasons.append("declare_change_scope")
            if current["retest"] != "declared_completed":
                reasons.append("record_scoped_retest")
        if prior and prior["issue"] in ("rights_unresolved", "unknown"):
            reasons.append("prior_rights_or_unknown_issue_requires_independent_review")
        if current["issue"] in ("rights_unresolved", "unknown"):
            reasons.append("resolve_declared_rights_or_unknown_issue")
        elif current["issue"] != "none" and current["retest"] != "declared_completed":
            reasons.append("resolve_issue_and_record_retest")
        if current["retest"] == "pending":
            reasons.append("finish_pending_retest")
        if prior and change == "identical_receipt" and (
            prior["issue"] != "none" or prior["retest"] == "pending" or current["issue"] != "none"
        ):
            reasons.append("unchanged_receipt_cannot_demonstrate_remediation")
        if current["reviewer"] != "declared_ready":
            reasons.append("record_reviewer_readiness_declaration")
    status = ("unknown" if b is None and change != "removed" else
              "blocked" if reasons else "accepted_for_review")
    return {
        "family": "", "change": change, "decision": status, "required_actions": sorted(set(reasons)),
        "issue_declared": current["issue"], "retest_declared": current["retest"],
        "reviewer_declaration": current["reviewer"],
        "native_support_category": b["support"] if b else "not_supplied",
        "native_receipt_sha256": b["receipt_sha"] if b else None,
    }


def review(prior_path: Path, prior_sha: str, current_path: Path, current_sha: str) -> dict:
    require(pin(prior_sha) != pin(current_sha), "distinct revision identities required")
    prior = load_revision(prior_path, prior_sha, 1, None)
    current = load_revision(current_path, current_sha, 2, prior_sha)
    histories = []
    for kind in sorted(FAMILIES):
        first = classify(None, prior[kind])
        second = classify(prior[kind], current[kind])
        first["family"] = second["family"] = kind
        histories.append({"family": kind, "revision_1": first, "revision_2": second})
    body = {
        "schema": RECEIPT, "revision_1_sha256": prior_sha, "revision_2_sha256": current_sha,
        "family_histories": histories,
        "scope": "local_two_revision_native_aggregate_change_control_only",
        "assertions": {
            "actual_approval": False, "independent_reviewer_authenticated": False,
            "source_replayed": False, "commercial_rights_verified": False,
            "performance_validated": False, "customer_traction_inferred": False, "trading_authorized": False,
        },
        "limitations": [
            "Independent caller pins establish byte identity, not provenance or native computation authenticity.",
            "Portfolio and ledger checks are envelope and selected status consistency only.",
            "Retest and reviewer readiness are declarations, not evidence of independently executed retests or approval.",
            "Accepted for review means the local packaging categories are satisfied only; no pooled decision or score.",
            "Receipt and revision digests are potentially identifiable commitments; share deliberately.",
            "Two revisions are caller-pinned, not an authenticated timestamp, signature or append-only storage service.",
        ],
    }
    return {**body, "content_sha256": digest(canonical(body))}


def receipt_bytes(prior_path: Path, prior_sha: str, current_path: Path, current_sha: str) -> bytes:
    return canonical(review(prior_path, prior_sha, current_path, current_sha)) + b"\n"


def persist(path: Path, raw: bytes) -> None:
    write_receipt(path, raw)
