"""Bounded offline binary forecast comparison with asserted issue/label clocks.

This is arithmetic over user-supplied data, not a proof of actual information availability,
causality, data rights, model skill in deployment, or fitness for trading.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Context, Decimal, InvalidOperation, localcontext

from quantai.research.external_strategy_validation import NUMBER_PATTERN, canonical_json

SCHEMA = "quantai-external-forecast-validation-v1"
HEADER = "instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability"
MAX_BYTES = 512 * 1024
MAX_ROWS = 4096
MAX_HORIZON_MINUTES = 10080
MAX_BLOCK_LENGTH = 32
EPSILON = 1e-6
LOG_LOSS_DECIMAL_PRECISION = 80
BIN_EDGES = tuple(i / 10 for i in range(11))
BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_SEED = 271828
MIN_ISSUE_CLUSTERS = 12
UTC_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
INSTRUMENT_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}\Z")


@dataclass(frozen=True, slots=True)
class ForecastRow:
    instrument: str
    issue: datetime
    target: datetime
    label_available: datetime | None
    label: int | None
    model: float | None
    baseline: float | None


def parse_utc(value: str) -> datetime:
    if type(value) is not str or not UTC_PATTERN.fullmatch(value):
        raise ValueError("expected canonical UTC second timestamp")
    try:
        result = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("invalid UTC timestamp") from exc
    if not 1900 <= result.year <= 2199:
        raise ValueError("UTC timestamp outside admitted range")
    return result


def _time_text(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _declarations(horizon_minutes: int, as_of: str, block_length: int) -> datetime:
    if type(horizon_minutes) is not int or not 1 <= horizon_minutes <= MAX_HORIZON_MINUTES:
        raise ValueError("explicit integer horizon_minutes outside allowed range")
    if type(block_length) is not int or not 1 <= block_length <= MAX_BLOCK_LENGTH:
        raise ValueError("explicit integer block_length outside allowed range")
    return parse_utc(as_of)


def _probability(cell: str) -> float | None:
    if not cell:
        return None
    if len(cell) > 48 or not NUMBER_PATTERN.fullmatch(cell):
        raise ValueError("invalid probability cell")
    try:
        exact = Decimal(cell)
    except InvalidOperation as exc:
        raise ValueError("invalid probability decimal") from exc
    if not 0 <= exact <= 1:
        raise ValueError("probability outside exact unit interval")
    p = float(cell)
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("probability outside finite unit interval")
    if p == 0 and any(c in "123456789" for c in re.split("[eE]", cell, maxsplit=1)[0]):
        raise ValueError("probability underflow")
    return 0.0 if p == 0 else p


def parse_forecast_csv(blob: bytes, *, horizon_minutes: int, as_of: str,
                       block_length: int) -> tuple[ForecastRow, ...]:
    """Parse strict, complete forecast keys and fail closed on timing contradictions."""
    cutoff = _declarations(horizon_minutes, as_of, block_length)
    if type(blob) is not bytes or not 0 < len(blob) <= MAX_BYTES:
        raise ValueError("forecast CSV outside byte bounds")
    try:
        content = blob.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("forecast CSV must use restricted ASCII UTF-8 subset") from exc
    if "\r" in content:
        if "\r" in content.replace("\r\n", "") or "\n" in content.replace("\r\n", ""):
            raise ValueError("forecast CSV must use consistent LF or CRLF")
        content = content.replace("\r\n", "\n")
    lines = content.split("\n")
    if lines[-1] == "":
        lines.pop()
    if not lines or lines[0] != HEADER:
        raise ValueError("unexpected forecast CSV header")
    if not 1 <= len(lines) - 1 <= MAX_ROWS:
        raise ValueError("forecast CSV row count outside bounds")
    rows: list[ForecastRow] = []
    horizon = timedelta(minutes=horizon_minutes)
    for line in lines[1:]:
        cells = line.split(",")
        if len(cells) != 7:
            raise ValueError("malformed forecast CSV row")
        instrument, issue_text, target_text, available_text, label_text, model, baseline = cells
        if not INSTRUMENT_PATTERN.fullmatch(instrument):
            raise ValueError("invalid instrument key")
        issue, target = parse_utc(issue_text), parse_utc(target_text)
        if issue > cutoff:
            raise ValueError("issue after declared evaluation cutoff")
        if target - issue != horizon:
            raise ValueError("target inconsistent with prespecified positive horizon")
        if rows and (issue, instrument) <= (rows[-1].issue, rows[-1].instrument):
            raise ValueError("forecast keys must be strictly ordered and unique")
        if bool(label_text) != bool(available_text):
            raise ValueError("label and availability must be both present or both empty")
        available = parse_utc(available_text) if available_text else None
        if available is not None and (available < target or available <= issue):
            raise ValueError("label availability precedes target or leaks into issue")
        if label_text and label_text not in ("0", "1"):
            raise ValueError("labels must be literal zero or one")
        rows.append(ForecastRow(instrument, issue, target, available,
                                int(label_text) if label_text else None,
                                _probability(model), _probability(baseline)))
    return tuple(rows)


def _observed(row: ForecastRow, cutoff: datetime) -> bool:
    return row.label is not None and row.label_available is not None and row.label_available <= cutoff


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _coverage(rows: tuple[ForecastRow, ...], cutoff: datetime) -> dict:
    issued = len(rows)
    eligible = tuple(row for row in rows if _observed(row, cutoff))
    matured = sum(row.target <= cutoff for row in rows)
    n = len(eligible)
    model_all = sum(row.model is not None for row in rows)
    baseline_all = sum(row.baseline is not None for row in rows)
    joint_all = sum(row.model is not None and row.baseline is not None for row in rows)
    model = sum(row.model is not None for row in eligible)
    baseline = sum(row.baseline is not None for row in eligible)
    joint = sum(row.model is not None and row.baseline is not None for row in eligible)
    return {
        "issued_rows": issued,
        "instrument_count": len({row.instrument for row in rows}),
        "issue_cluster_count": len({row.issue for row in rows}),
        "first_issue_utc": _time_text(rows[0].issue),
        "last_issue_utc": _time_text(rows[-1].issue),
        "matured_targets": matured,
        "future_targets": issued - matured,
        "label_observed_by_cutoff": n,
        "label_available_after_cutoff": sum(row.label_available is not None and row.label_available > cutoff
                                            for row in rows),
        "missing_label_and_availability": sum(row.label is None for row in rows),
        "matured_target_no_eligible_label": matured - n,
        "all_issued_support": {
            "model": model_all, "baseline": baseline_all, "joint": joint_all,
            "model_coverage": _ratio(model_all, issued),
            "baseline_coverage": _ratio(baseline_all, issued),
            "joint_coverage": _ratio(joint_all, issued),
        },
        "eligible_label_support": {
            "model": model, "baseline": baseline, "joint": joint,
            "model_only": model - joint, "baseline_only": baseline - joint,
            "both_abstain": n - model - baseline + joint,
            "model_coverage": _ratio(model, n),
            "baseline_coverage": _ratio(baseline, n),
            "joint_coverage": _ratio(joint, n),
        },
    }


def _loss(p: float, y: int) -> tuple[float, float, bool]:
    clipped = max(EPSILON, min(1.0 - EPSILON, p))
    brier = (p - y) * (p - y)
    # libm log1p can differ by an ULP across Windows and glibc; the
    # original clipped binary64 probability and Bernoulli loss are unchanged.
    # Evaluate the log of its exact decimal representation at fixed high
    # precision, then convert once to binary64. The explicit context is
    # independent of caller Decimal settings and avoids float 1-p cancellation.
    with localcontext(Context(prec=LOG_LOSS_DECIMAL_PRECISION, rounding=ROUND_HALF_EVEN)):
        probability = Decimal.from_float(clipped)
        log_loss = float(-(probability if y else Decimal(1) - probability).ln())
    return brier, log_loss, clipped != p


def _score(probabilities: tuple[float, ...], labels: tuple[int, ...]) -> tuple[dict, tuple, tuple]:
    losses = tuple(_loss(p, y) for p, y in zip(probabilities, labels, strict=True))
    brier = tuple(loss[0] for loss in losses)
    logs = tuple(loss[1] for loss in losses)
    n = len(losses)
    grouped = [[] for _ in range(10)]
    for p, y in zip(probabilities, labels, strict=True):
        # [lo,hi), except the final bin includes p=1.
        index = bisect_right(BIN_EDGES[1:-1], p)
        grouped[index].append((p, y))
    bins = []
    calibration_error = 0.0
    for i, values in enumerate(grouped):
        count = len(values)
        mean_p = math.fsum(p for p, _ in values) / count if count else None
        event = sum(y for _, y in values) / count if count else None
        if count:
            calibration_error += count * abs(mean_p - event)
        bins.append({"lower": BIN_EDGES[i], "upper": BIN_EDGES[i + 1],
                     "upper_inclusive": i == 9, "count": count,
                     "mean_probability": mean_p, "observed_frequency": event,
                     "small_sample": count < 20})
    return ({
        "paired_count": n,
        "brier": math.fsum(brier) / n if n else None,
        "clipped_log_loss": math.fsum(logs) / n if n else None,
        "clipped_probability_count": sum(loss[2] for loss in losses),
        "calibration_bins": bins,
        "calibration_ece_fixed_bins": calibration_error / n if n else None,
    }, brier, logs)


def _percentile(sorted_values: list[float], q: float) -> float:
    position = q * (len(sorted_values) - 1)
    k = math.floor(position)
    fraction = position - k
    if k + 1 == len(sorted_values):
        return sorted_values[k]
    return sorted_values[k] + fraction * (sorted_values[k + 1] - sorted_values[k])


def _bootstrap(clusters: tuple[tuple[int, float, float], ...], block_length: int) -> dict:
    """Moving noncircular issue-cluster blocks; rows weighted within each draw."""
    n = len(clusters)
    observed = sum(c[0] > 0 for c in clusters)
    result = {
        "method": "noncircular_moving_contiguous_issue_cluster_percentile",
        "seed": BOOTSTRAP_SEED,
        "planned_draws": BOOTSTRAP_DRAWS,
        "block_length_issue_clusters": block_length,
        "issue_clusters": n,
        "paired_issue_clusters": observed,
        "retains_zero_paired_issue_clusters": True,
        "valid_draws": 0,
        "status": "withheld_small_sample",
        "brier_gap_interval": None,
        "clipped_log_gap_interval": None,
    }
    if n < max(MIN_ISSUE_CLUSTERS, 4 * block_length) or observed < MIN_ISSUE_CLUSTERS:
        return result
    # Prefix sufficient statistics avoid resampling millions of individual labels.
    counts, briers, logs = [0], [0.0], [0.0]
    for count, brier, log in clusters:
        counts.append(counts[-1] + count)
        briers.append(briers[-1] + brier)
        logs.append(logs[-1] + log)
    rng = random.Random(BOOTSTRAP_SEED)
    brier_draws, log_draws = [], []
    for _ in range(BOOTSTRAP_DRAWS):
        count, brier, log = 0, 0.0, 0.0
        remaining = n
        while remaining:
            start = rng.randrange(n - block_length + 1)
            take = min(remaining, block_length)
            end = start + take
            count += counts[end] - counts[start]
            brier += briers[end] - briers[start]
            log += logs[end] - logs[start]
            remaining -= take
        if count:
            brier_draws.append(brier / count)
            log_draws.append(log / count)
    result["valid_draws"] = len(brier_draws)
    if len(brier_draws) < 0.95 * BOOTSTRAP_DRAWS:
        result["status"] = "withheld_insufficient_valid_draws"
        return result
    result["status"] = "descriptive_percentile_only"
    for field, values in (("brier_gap_interval", brier_draws), ("clipped_log_gap_interval", log_draws)):
        values.sort()
        result[field] = [_percentile(values, 0.025), _percentile(values, 0.975)]
    return result


def validate_forecasts(blob: bytes, *, horizon_minutes: int, as_of: str, block_length: int) -> dict:
    cutoff = _declarations(horizon_minutes, as_of, block_length)
    rows = parse_forecast_csv(blob, horizon_minutes=horizon_minutes, as_of=as_of, block_length=block_length)
    paired = tuple(row for row in rows if _observed(row, cutoff)
                   and row.model is not None and row.baseline is not None)
    # The paired gate above guarantees these values exist. Do not fill missing observations.
    labels = tuple(row.label for row in paired)
    model, model_brier, model_log = _score(tuple(row.model for row in paired), labels)
    baseline, base_brier, base_log = _score(tuple(row.baseline for row in paired), labels)
    brier_gap = tuple(m - b for m, b in zip(model_brier, base_brier, strict=True))
    log_gap = tuple(m - b for m, b in zip(model_log, base_log, strict=True))
    by_issue: dict[datetime, list] = {row.issue: [0, [], []] for row in rows}
    for row, brier, log in zip(paired, brier_gap, log_gap, strict=True):
        group = by_issue[row.issue]
        group[0] += 1
        group[1].append(brier)
        group[2].append(log)
    clusters = tuple((count, math.fsum(b), math.fsum(log)) for count, b, log in by_issue.values())
    n = len(paired)
    skill = None
    if not n:
        skill_status = "withheld_no_paired_support"
    elif baseline["brier"] <= 0:
        skill_status = "withheld_zero_or_rounded_zero_baseline"
    else:
        candidate = 1 - model["brier"] / baseline["brier"]
        if math.isfinite(candidate):
            skill, skill_status = candidate, "defined"
        else:
            skill_status = "withheld_nonfinite_ratio"
    body = {
        "schema": SCHEMA,
        "scope": "descriptive_only",
        "input": {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)},
        "declarations": {"horizon_minutes": horizon_minutes, "as_of_utc": as_of,
                         "block_length_issue_clusters": block_length, "probability_units": "binary_event_probability"},
        "coverage": _coverage(rows, cutoff),
        "model": model,
        "baseline": baseline,
        "paired": {
            "count": n,
            "positive_labels": sum(labels),
            "brier_gap_model_minus_baseline": math.fsum(brier_gap) / n if n else None,
            "brier_skill_over_baseline": skill,
            "brier_skill_status": skill_status,
            "clipped_log_gap_model_minus_baseline": math.fsum(log_gap) / n if n else None,
        },
        "uncertainty": _bootstrap(clusters, block_length),
        "provenance": {
            "timing_and_labels": "externally_asserted_not_independently_verified",
            "unknown": ["actual_issue_and_label_publication_clocks", "data_lineage_and_rights",
                        "target_definition_and_label_accuracy", "training_holdout_and_selection",
                        "missing_forecasts_and_label_selection_mechanism", "deployment_distribution"],
        },
        "limitations": {
            "numeric_semantics": "Binary64 arithmetic; tiny positive squared losses can round to zero. Nonfinite skill withheld.",
            "clipped_log_epsilon": EPSILON,
            "clipped_log_semantics": "Diagnostic on clipped probabilities; not full strict log score for original probabilities.",
            "abstention": "Scores only paired available forecasts and labels; omitted support may change ranking.",
            "calibration": "Fixed probability bins, descriptive ECE; small bins are not evidence of calibration.",
            "timing": "Logical clocks checked; input alone cannot establish real as-issued availability or prevent training leakage.",
            "bootstrap": "Contiguous supplied issue groups, not equal elapsed time; row-weighted percentile sensitivity, no coverage guarantee.",
            "prespecification": "Horizon, cutoff and block length declared by caller; prior registration is not established.",
            "decision": "No research certification, deployment guarantee, financial advice or trading instruction.",
        },
    }
    return {**body, "content_sha256": hashlib.sha256(canonical_json(body)).hexdigest()}


def receipt_bytes(blob: bytes, *, horizon_minutes: int, as_of: str, block_length: int) -> bytes:
    return canonical_json(validate_forecasts(blob, horizon_minutes=horizon_minutes,
                                             as_of=as_of, block_length=block_length)) + b"\n"


def verify_against_source(receipt: bytes, source: bytes, *, expected_sha256: str, horizon_minutes: int,
                          as_of: str, block_length: int) -> dict:
    if not re.fullmatch("[0-9a-f]{64}", expected_sha256) or hashlib.sha256(receipt).hexdigest() != expected_sha256:
        raise ValueError("independently pinned forecast receipt digest mismatch")
    if receipt_bytes(source, horizon_minutes=horizon_minutes, as_of=as_of, block_length=block_length) != receipt:
        raise ValueError("forecast receipt differs from recomputation")
    return {"verified": True, "receipt_sha256": expected_sha256, "scope": "byte_identity_and_descriptive_arithmetic"}
