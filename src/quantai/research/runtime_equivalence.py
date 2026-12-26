"""Policy-pinned, local aggregate receipt equivalence; never replaces evidence."""
from __future__ import annotations

import math
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path

from quantai.paper.journal import _checked_local_path
from quantai.paper.model import canonical
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.validation_change_control import (
    FAMILIES,
    MAX_RECEIPT,
    bounded_json,
    digest,
    evidence,
    fields,
    pin,
    pinned_read,
    require,
)

POLICY = "quantai-runtime-equivalence-policy-v1"
RECEIPT = "quantai-runtime-equivalence-review-v1"
NORM = "symmetric_absolute_plus_relative_max"
MAX_POLICY = 8192
SERIES = ("total_return", "annual_mean_return", "annual_volatility", "sharpe_zero_rf", "max_drawdown")
PAIRED = ("annual_mean_difference", "annual_tracking_error", "information_ratio")
PATHS = {
    "strategy": {
        "return_metrics": {f"{side}.{metric}" for side in ("strategy", "benchmark") for metric in SERIES}
        | {f"paired.{metric}" for metric in PAIRED},
        "cost_metrics": {f"cost_sensitivity.scenarios.*.strategy.{metric}" for metric in SERIES}
        | {f"cost_sensitivity.scenarios.*.paired.{metric}" for metric in PAIRED},
    },
    "forecast": {
        "score_metrics": {f"{side}.{metric}" for side in ("model", "baseline")
                          for metric in ("brier", "clipped_log_loss", "calibration_ece_fixed_bins")}
        | {f"paired.{metric}" for metric in ("brier_gap_model_minus_baseline", "brier_skill_over_baseline",
                                            "clipped_log_gap_model_minus_baseline")},
        "calibration_mean_probability": {
            f"{side}.calibration_bins.*.mean_probability" for side in ("model", "baseline")
        },
        "interval_endpoints": {"uncertainty.brier_gap_interval.*", "uncertainty.clipped_log_gap_interval.*"},
    },
    "portfolio": {},
    "ledger": {},
}
# No tolerance for coverage, observed-frequency/count identities, bin bounds,
# risk-free constants, rational strings/objects, integer fields or nullness.
DECIMAL = re.compile(r"(?:0|0\.[0-9]{1,18})\Z")
MAX_TOLERANCE = Fraction(1, 10_000_000)


def _tolerance(text) -> Fraction:
    require(type(text) is str and DECIMAL.fullmatch(text) is not None, "exact decimal tolerance string required")
    result = Fraction(text)
    require(0 <= result <= MAX_TOLERANCE, "tolerance exceeds conservative supported ceiling")
    return result


def read_policy(raw: bytes, expected: str, family: str) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_POLICY and digest(raw) == pin(expected),
            "independently pinned bounded policy required")
    doc = fields(bounded_json(raw), {"schema", "family", "norm", "tolerances"})
    require(doc["schema"] == POLICY and doc["family"] == family and doc["norm"] == NORM,
            "unsupported policy family or norm")
    tol = fields(doc["tolerances"], set(PATHS[family]))
    return {
        group: (_tolerance(fields(value, {"absolute", "relative"})["absolute"]),
                _tolerance(value["relative"])) for group, value in tol.items()
    }


def _native(kind: str, raw: bytes, expected: str) -> dict:
    evidence(kind, raw, expected)
    body = bounded_json(raw).copy()
    # Each original envelope is validated independently. Its checksum is not a
    # semantic output field; the caller's independent receipt pins are retained.
    body.pop(FAMILIES[kind][2])
    return body


def _same(a, b) -> bool:
    # JSON canonical bytes retain number types and distinguish negative zero;
    # Python equality alone would incorrectly equate booleans and integers.
    return canonical(a) == canonical(b)


def _group(kind: str, path: tuple[str, ...]) -> str | None:
    p = ".".join(path)
    return next((name for name, allowed in PATHS[kind].items() if p in allowed), None)


def _exact_category(kind: str, path: tuple[str, ...], a, b) -> str:
    if path and path[0] in {"input", "declarations", "coverage", "scope", "schema"}:
        return {"input": "input_identity_changed", "declarations": "declarations_changed",
                "coverage": "reported_support_changed",
                "scope": "semantic_contract_changed", "schema": "semantic_contract_changed"}[path[0]]
    if path and (path[0] in {"provenance", "limitations", "arithmetic_units", "ordering", "account_currency"}):
        return "semantic_contract_changed"
    if a is None or b is None or type(a) is not type(b):
        return "support_or_type_changed"
    if path and any(k in {"status", "paired_count", "count", "positive_labels", "clipped_probability_count",
                         "small_sample", "upper_inclusive", "valid_draws", "planned_draws", "seed", "method",
                         "issue_clusters", "paired_issue_clusters", "block_length_issue_clusters",
                         "retains_zero_paired_issue_clusters", "brier_skill_status", "cost_bps", "lower", "upper",
                         "observed_frequency", "nav_complete", "matching_count", "mismatch_count",
                         "conservation", "cash_conservation", "currency", "minor_digits", "active", "fx_route",
                         "fx_uses_reciprocal", "fx_anchor_alternate_disagrees", "position_count",
                         "absent_mark_count", "stale_mark_count"} for k in path):
        return "reported_support_or_configuration_changed"
    if kind in ("portfolio", "ledger"):
        return "exact_financial_or_rational_fields_changed"
    return "other_exact_fields_changed"


def compare(family: str, left: bytes, left_pin: str, right: bytes, right_pin: str,
            policy: bytes, policy_pin: str) -> dict:
    require(type(family) is str and family in PATHS, "explicit supported native family required")
    tolerances = read_policy(policy, policy_pin, family)
    a, b = _native(family, left, left_pin), _native(family, right, right_pin)
    counts = {name: Counter({"equal": 0, "within": 0, "outside": 0}) for name in tolerances}
    exact = Counter()
    structure_mismatches = 0
    floating = []

    def visit(x, y, path=()):
        nonlocal structure_mismatches
        if type(x) is dict and type(y) is dict:
            if set(x) != set(y):
                structure_mismatches += 1
            for k in sorted(set(x) & set(y)):
                visit(x[k], y[k], (*path, k))
            return
        if type(x) is list and type(y) is list:
            if len(x) != len(y):
                structure_mismatches += 1
            for p, q in zip(x, y, strict=False):
                visit(p, q, (*path, "*"))
            return
        group = _group(family, path)
        # Both values must be binary64 floats; integers and rationals never
        # enter tolerance, even if represented by an allowed metric key.
        if group is not None and type(x) is float and type(y) is float:
            floating.append((group, x, y))
        elif not _same(x, y):
            exact[_exact_category(family, path, x, y)] += 1

    visit(a, b)
    incompatible = structure_mismatches > 0 or any(exact[k] > 0 for k in (
        "input_identity_changed", "declarations_changed", "reported_support_changed", "semantic_contract_changed",
        "support_or_type_changed", "reported_support_or_configuration_changed",
    ))
    # Do not characterize numerical similarity when exact support/declarations
    # differ. Withhold metric comparison counts entirely in that case.
    if incompatible:
        decision = "unknown_incompatible_receipts"
        groups = None
    else:
        for group, x, y in floating:
            require(math.isfinite(x) and math.isfinite(y), "nonfinite float")
            if _same(x, y):
                counts[group]["equal"] += 1
                continue
            # Never hide a sign or exact-zero transition within a tolerance.
            if x == 0 or y == 0 or (x < 0) != (y < 0):
                counts[group]["outside"] += 1
                continue
            # Exact rational arithmetic on binary64 values and declared decimal
            # tolerances avoids subtraction overflow and rounded comparisons.
            xx, yy = Fraction.from_float(x), Fraction.from_float(y)
            atol, rtol = tolerances[group]
            accepted = abs(xx-yy) <= atol + rtol*max(abs(xx), abs(yy))
            counts[group]["within" if accepted else "outside"] += 1
        groups = {name: dict(counts[name]) for name in sorted(counts)}
        if exact:
            decision = "not_equivalent_exact_fields"
        elif any(c["outside"] for c in counts.values()):
            decision = "not_equivalent_outside_tolerance"
        elif left == right:
            decision = "exact_receipt_bytes_identical"
        elif any(c["within"] for c in counts.values()):
            decision = "within_predeclared_float_tolerance_only"
        else:
            # Canonical successor frames with equal body fields must have equal
            # checksums/bytes. Do not silently admit impossible framing drift.
            decision = "not_equivalent_unclassified_difference"
    body = {
        "schema": RECEIPT, "family": family, "policy_sha256": policy_pin,
        "left_receipt_sha256": left_pin, "right_receipt_sha256": right_pin,
        "decision": decision, "norm": NORM, "exact_difference_categories": dict(sorted(exact.items())),
        "structure_mismatch_count": structure_mismatches, "float_group_counts": groups,
        "assertions": {
            "source_recomputed": False, "independent_runtime_execution_verified": False,
            "pre_registration_verified": False, "performance_validated": False,
            "source_rights_verified": False, "trade_authorized": False,
        },
        "limitations": [
            "Both native envelopes and independent caller pins are checked; selected native summary checks are not source replay.",
            "Exact input, support, configuration and null/type identity are prerequisites; incompatible numeric comparisons are withheld.",
            "Only explicitly whitelisted finite binary64 metric fields are tolerance-eligible; exact rational, integer, sign and zero transitions are never tolerated.",
            "Policy pin identifies supplied bytes but cannot establish pre-registration time or cross-runtime provenance.",
            "No original receipt mutation, resealing, metric disclosure, approval, performance, investment or trading inference.",
        ],
    }
    return {**body, "content_sha256": digest(canonical(body))}


def review_bytes(family: str, left: Path, left_pin: str, right: Path, right_pin: str,
                 policy: Path, policy_pin: str) -> bytes:
    result = compare(family, pinned_read(_checked_local_path(left, exists=True), left_pin, MAX_RECEIPT), left_pin,
                     pinned_read(_checked_local_path(right, exists=True), right_pin, MAX_RECEIPT), right_pin,
                     pinned_read(_checked_local_path(policy, exists=True), policy_pin, MAX_POLICY), policy_pin)
    return canonical(result) + b"\n"


def persist(path: Path, raw: bytes) -> None:
    write_receipt(_checked_local_path(path, exists=False), raw)
