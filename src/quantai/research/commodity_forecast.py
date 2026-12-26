"""Source-pinned retrospective Brent commodity forecast research, not a trading signal.

Fixed study design. A month-"m" issue at UTC day 10 forecasts the log change
between the monthly quoted averages in month m and month m+1. Neither is
complete at the issue instant. All historical availability is explicitly proxy
timing on the single latest captured vintage, never an as-issued assertion.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np

from quantai.data.worldbank_commodity import (
    CAPTURE,
    CATALOG_URL,
    LICENSE_URL,
    RECEIPT_SHA256,
    SOURCE_SHA256,
    SOURCE_URL,
    SPECS,
    Observation,
    Pilot,
    available_at,
    load_pilot,
)

SCHEMA = "quantai-worldbank-brent-forecast-study-v1"
DELAYS = (0, 3, 7)
PRIMARY_DELAY = 3
ISSUE_DAY = 10
ALPHAS = (1.0, 10.0, 100.0)
BLOCK_LENGTH = 12
BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_SEED = 1729
COHORTS = (
    ("train", date(1985, 1, 1), date(2004, 9, 1)),
    ("tune", date(2005, 1, 1), date(2014, 9, 1)),
    ("holdout", date(2015, 1, 1), date(2025, 11, 1)),
)
FEATURE_NAMES = (
    "brent_1m_log_quoted_change",
    "brent_3m_log_quoted_change",
    "wti_1m_log_quoted_change",
    "gas_us_1m_log_quoted_change",
    "copper_1m_log_quoted_change",
    "brent_wti_same_unit_log_ratio",
)
DESIGN = {
    "target": "ln(Brent monthly average in m+1 / monthly average in m)",
    "issue": "00:00 UTC day 10 of month m",
    "cohorts_by_issue_month": {name: [first.isoformat(), last.isoformat()] for name, first, last in COHORTS},
    "features": list(FEATURE_NAMES),
    "latest_source_age_months": [1, 2],
    "proxy_delay_days": list(DELAYS),
    "primary_proxy_delay_days": PRIMARY_DELAY,
    "model": "ridge: sum squared error plus alpha times squared standardized slope norm; unpenalized intercept",
    "preprocessing": "train-only arithmetic mean and population standard deviation; unit scale for zero variance",
    "alpha_candidates": list(ALPHAS),
    "selection": "tune RMSE, tie lowest alpha; freeze then refit train+tune, no holdout selection",
    "baselines": ["zero_log_change", "prior_fit_sample_mean"],
    "primary_comparator": "zero_log_change",
    "comparison_support": "all planned rows must be present across all lag modes; fail closed otherwise",
    "uncertainty": {"metric": "ridge minus zero squared loss, row mean", "block_length_months": BLOCK_LENGTH,
                    "draws": BOOTSTRAP_DRAWS, "seed": BOOTSTRAP_SEED,
                    "method": "noncircular contiguous moving blocks of issue months, percentile sensitivity"},
}


@dataclass(frozen=True, slots=True)
class FeatureRow:
    issue: datetime
    source_month: date
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Sample:
    feature: FeatureRow
    target_month: date
    label_available_proxy: datetime
    label: float


@dataclass(frozen=True, slots=True)
class Ridge:
    center: np.ndarray
    scale: np.ndarray
    response_mean: float
    coefficients: np.ndarray

    def predict(self, data: tuple[FeatureRow, ...]) -> np.ndarray:
        x = _feature_array(data)
        return (x - self.center) / self.scale @ self.coefficients + self.response_mean


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def _digest(value) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _shift(month: date, delta: int) -> date:
    if month.day != 1:
        raise ValueError("expected calendar month")
    i = month.year * 12 + month.month - 1 + delta
    return date(i // 12, i % 12 + 1, 1)


def _issue(month: date) -> datetime:
    return datetime(month.year, month.month, ISSUE_DAY, tzinfo=UTC)


def _months(first: date, last: date) -> tuple[date, ...]:
    out = []
    month = first
    while month <= last:
        out.append(month)
        month = _shift(month, 1)
    return tuple(out)


def _price(pilot: Pilot, month: date, name: str) -> Decimal:
    value = pilot.rows.get(month, {}).get(name)
    if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
        raise ValueError("missing/nonpositive required adjacent commodity quotation")
    return value


def _available(month: date, delay: int | None) -> datetime:
    # Clock only: value does not affect availability in the native contract.
    observation = Observation(month, Decimal(1), CAPTURE)
    return available_at(observation, "capture_only" if delay is None else "release_proxy", delay)


def _source_month(issue_month: date, delay: int | None) -> date | None:
    issue = _issue(issue_month)
    for age in (1, 2):
        month = _shift(issue_month, -age)
        if _available(month, delay) <= issue:
            return month
    return None


def _log_change(pilot: Pilot, name: str, end: date, length: int, *,
                issue: datetime | None = None, delay: int | None = None) -> float:
    months = _months(_shift(end, -length), end)
    if any(month in SPECS[name].known_breaks for month in months[1:]):
        raise ValueError("known commodity definition break crossing")
    values = tuple(_price(pilot, month, name) for month in months)
    if issue is not None and any(_available(month, delay) > issue for month in months):
        raise ValueError("required feature quotation not available by proxy issue")
    return math.log(float(values[-1]) / float(values[0]))


def build_feature(pilot: Pilot, issue_month: date, delay: int | None) -> FeatureRow | None:
    """Form features from exact preceding contiguous months, never from labels."""
    if delay is not None and delay not in DELAYS:
        raise ValueError("unknown frozen release proxy lag")
    issue = _issue(issue_month)
    source = _source_month(issue_month, delay)
    if source is None:
        return None
    numbers = tuple(
        _log_change(pilot, name, source, length, issue=issue, delay=delay)
        for name, length in (("brent", 1), ("brent", 3), ("wti", 1), ("gas_us", 1), ("copper", 1))
    )
    if SPECS["brent"].units != SPECS["wti"].units:
        raise ValueError("incompatible Brent-WTI ratio units")
    ratio = math.log(float(_price(pilot, source, "brent")) / float(_price(pilot, source, "wti")))
    values = (*numbers, ratio)
    if not all(math.isfinite(v) for v in values):
        raise ValueError("nonfinite feature")
    return FeatureRow(issue, source, values)


def sample(pilot: Pilot, issue_month: date, delay: int) -> Sample | None:
    feature = build_feature(pilot, issue_month, delay)
    if feature is None:
        return None
    target = _shift(issue_month, 1)
    label = _log_change(pilot, "brent", target, 1)
    label_clock = max(_available(issue_month, delay), _available(target, delay))
    if label_clock <= feature.issue:
        raise ArithmeticError("forecast target label must be later than issue")
    return Sample(feature, target, label_clock, label)


def _feature_array(rows: tuple[FeatureRow, ...]) -> np.ndarray:
    if not rows:
        raise ValueError("nonempty model cohort required")
    x = np.asarray([r.values for r in rows], dtype=np.float64)
    if x.shape != (len(rows), len(FEATURE_NAMES)) or not np.isfinite(x).all():
        raise ValueError("invalid finite feature array")
    return x


def _arrays(rows: tuple[Sample, ...]) -> tuple[np.ndarray, np.ndarray]:
    x = _feature_array(tuple(r.feature for r in rows))
    y = np.asarray([r.label for r in rows], dtype=np.float64)
    if not np.isfinite(y).all():
        raise ValueError("invalid finite label array")
    return x, y


def fit_ridge(rows: tuple[Sample, ...], alpha: float) -> Ridge:
    if alpha not in ALPHAS:
        raise ValueError("non-prespecified ridge alpha")
    x, y = _arrays(rows)
    center, scale = x.mean(axis=0), x.std(axis=0, ddof=0)
    scale = np.where(scale > 1e-15, scale, 1.0)
    standardized = (x - center) / scale
    response_mean = float(y.mean())
    gram = standardized.T @ standardized + alpha * np.eye(x.shape[1])
    coefficients = np.linalg.solve(gram, standardized.T @ (y - response_mean))
    if not np.isfinite(coefficients).all():
        raise ValueError("nonfinite ridge coefficients")
    return Ridge(center, scale, response_mean, coefficients)


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    if actual.ndim != 1 or actual.shape != predicted.shape or not len(actual) or not np.isfinite(predicted).all():
        raise ValueError("misaligned prediction support")
    residuals = predicted - actual
    return {"count": len(actual), "rmse": math.sqrt(float(np.mean(residuals**2))),
            "mae": float(np.mean(np.abs(residuals)))}


def _finite_rounded(value: float) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("nonfinite aggregate number")
    return round(result, 12)


def _metric_record(actual: np.ndarray, predicted: np.ndarray) -> dict:
    result = _metrics(actual, predicted)
    return {"count": result["count"], "rmse": _finite_rounded(result["rmse"]), "mae": _finite_rounded(result["mae"])}


def _percentile(values: list[float], q: float) -> float:
    values = sorted(values)
    i = q * (len(values) - 1)
    lo = int(i)
    return values[lo] + (i - lo) * (values[min(lo + 1, len(values) - 1)] - values[lo])


def _block_sensitivity(loss_gap: tuple[float, ...], issues: tuple[date, ...]) -> dict:
    if len(loss_gap) != len(issues):
        raise ValueError("loss gap and issue support mismatch")
    n = len(issues)
    result = {"block_length_months": BLOCK_LENGTH, "seed": BOOTSTRAP_SEED,
              "planned_draws": BOOTSTRAP_DRAWS, "valid_draws": 0,
              "status": "withheld_insufficient_contiguous_support", "percentile_interval": None}
    if n < 4 * BLOCK_LENGTH or any(_shift(a, 1) != b for a, b in zip(issues, issues[1:])):
        return result
    rng = random.Random(BOOTSTRAP_SEED)
    means = []
    for _ in range(BOOTSTRAP_DRAWS):
        sample_gap = []
        while len(sample_gap) < n:
            start = rng.randrange(n - BLOCK_LENGTH + 1)
            sample_gap.extend(loss_gap[start:start + BLOCK_LENGTH])
        means.append(math.fsum(sample_gap[:n]) / n)
    return {**result, "valid_draws": len(means), "status": "descriptive_percentile_only",
            "percentile_interval": [_finite_rounded(_percentile(means, q)) for q in (0.025, 0.975)]}


def _chronology(before: tuple[Sample, ...], after: tuple[Sample, ...]) -> None:
    if not before or not after:
        raise ValueError("empty chronology cohort")
    if max(r.label_available_proxy for r in before) >= min(r.feature.issue for r in after):
        raise ValueError("earlier cohort label proxy availability reaches later issue")


def _study_mode(cohorts: dict[str, tuple[Sample, ...]]) -> dict:
    training, tuning, holdout = (cohorts[key] for key in ("train", "tune", "holdout"))
    _chronology(training, tuning)
    _chronology(training + tuning, holdout)
    _, tune_y = _arrays(tuning)
    _, train_y = _arrays(training)
    candidate = {}
    for alpha in ALPHAS:
        model = fit_ridge(training, alpha)
        candidate[alpha] = _metrics(tune_y, model.predict(tuple(r.feature for r in tuning)))["rmse"]
    chosen = min(ALPHAS, key=lambda alpha: (candidate[alpha], alpha))
    # Only after pre-holdout choice and refit do we evaluate the held-out rows.
    frozen = fit_ridge(training + tuning, chosen)
    _, actual = _arrays(holdout)
    predictions = {
        "ridge": frozen.predict(tuple(r.feature for r in holdout)),
        "zero_log_change": np.zeros_like(actual),
        "prior_fit_sample_mean": np.full_like(actual, frozen.response_mean),
    }
    loss_gap = tuple(float(v) for v in ((predictions["ridge"] - actual)**2 - actual**2))
    years = tuple(row.target_month.year for row in holdout)
    sensitivity = []
    for year in sorted(set(years)):
        retained = tuple(gap for gap, actual_year in zip(loss_gap, years, strict=True) if actual_year != year)
        sensitivity.append({"omitted_target_year": year, "retained_count": len(retained),
                            "ridge_minus_zero_mse": _finite_rounded(math.fsum(retained) / len(retained))}
                           if retained else {"omitted_target_year": year, "retained_count": 0, "ridge_minus_zero_mse": None})
    issues = tuple(row.feature.issue.date().replace(day=1) for row in holdout)
    return {
        "cohorts": {name: {"count": len(rows), "first_issue": rows[0].feature.issue.isoformat(),
                           "last_issue": rows[-1].feature.issue.isoformat(),
                           "last_label_availability_proxy": max(r.label_available_proxy for r in rows).isoformat(),
                           "latest_source_age_counts": dict(sorted(Counter(
                               str((r.feature.issue.year-r.feature.source_month.year)*12
                                   + r.feature.issue.month-r.feature.source_month.month) for r in rows
                           ).items()))} for name, rows in cohorts.items()},
        "tune_candidate_rmse": {str(int(alpha)): _finite_rounded(candidate[alpha]) for alpha in ALPHAS},
        "tune_zero": _metric_record(tune_y, np.zeros_like(tune_y)),
        "tune_prior_fit_mean": _metric_record(tune_y, np.full_like(tune_y, float(train_y.mean()))),
        "selected_alpha": chosen,
        "holdout_metrics": {name: _metric_record(actual, predicted) for name, predicted in predictions.items()},
        "ridge_minus_zero_mse": _finite_rounded(math.fsum(loss_gap) / len(loss_gap)),
        "paired_gap_block_sensitivity": _block_sensitivity(loss_gap, issues),
        "leave_one_target_year_out": sensitivity,
    }


def prepare_cohorts(pilot: Pilot) -> dict[int, dict[str, tuple[Sample, ...]]]:
    """Explicit common support gate before any fit; do not silently drop months."""
    if any(SPECS[name].known_breaks for name in ("brent", "wti", "gas_us", "copper")):
        # This frozen study's selected feature definitions were admitted with no
        # known-break declarations; a new specification needs review.
        raise ValueError("selected series known definition breaks require a new study")
    modes = {}
    for delay in DELAYS:
        cohorts = {}
        for name, first, last in COHORTS:
            expected = _months(first, last)
            rows = tuple(sample(pilot, month, delay) for month in expected)
            if any(row is None for row in rows):
                raise ValueError("incomplete prespecified common support")
            cohorts[name] = rows
        modes[delay] = cohorts
    for name, _, _ in COHORTS:
        primary = modes[PRIMARY_DELAY][name]
        for delay in DELAYS:
            other = modes[delay][name]
            if tuple((r.feature.issue, r.target_month, r.label) for r in other) != tuple(
                    (r.feature.issue, r.target_month, r.label) for r in primary):
                raise ValueError("lag modes differ on issue/target common support")
    return modes


def audit_commodity_forecast(root: Path) -> dict:
    pilot = load_pilot(root)
    cohorts = prepare_cohorts(pilot)
    modes = {str(delay): _study_mode(cohorts[delay]) for delay in DELAYS}
    capture_supported = sum(build_feature(pilot, month, None) is not None
                            for _, first, last in COHORTS for month in _months(first, last))
    expected = sum(len(_months(first, last)) for _, first, last in COHORTS)
    if capture_supported:
        raise ArithmeticError("historical capture-only access unexpectedly supported")
    body = {
        "schema": SCHEMA,
        "scope": "retrospective_vintage_fixed_research_only",
        "source": {"attribution": "World Bank Commodity Price Data (The Pink Sheet), 2 December 2026 edition",
                   "url": SOURCE_URL, "catalog": CATALOG_URL, "license_terms": LICENSE_URL, "sha256": SOURCE_SHA256,
                   "source_receipt_sha256": RECEIPT_SHA256, "capture_utc": CAPTURE.isoformat(),
                   "row_count": len(pilot.rows), "commercial_model_training_or_redistribution_cleared": False},
        "frozen_design": DESIGN,
        "design_sha256": _digest(DESIGN),
        "support": {"common_planned_rows_all_modes": expected, "excluded_rows": 0,
                    "capture_only_historical_feature_support": capture_supported,
                    "proxy_mode": "latest captured vintage, original release and revisions unknown"},
        "proxy_delay_results": modes,
        "limitations": {
            "timing": "Second Monday-Friday of following month, next UTC midnight plus declared delay; holidays/timezone not verified.",
            "model": "Research-only fitted in memory; no model weights, raw rows or individual predictions exported.",
            "selection": "Frozen separate commodity study; no historical registered QuantAI holdout opened or claim of prior public registration.",
            "forecast": "Monthly quoted-average log change, not tradable return, as-issued performance, alpha or recommendation.",
            "uncertainty": "Percentile block and leave-target-year sensitivity are descriptive; no confidence coverage or selection-adjusted claim.",
            "structure": "Selected known-break exclusions are not exhaustive; commodity source definitions and revisions remain uncertain.",
            "rights": "Dataset metadata CC BY 4.0; third-party terms and commercial rights require separate review.",
        },
        "numpy_version": np.__version__,
    }
    return {**body, "content_sha256": _digest(body)}
