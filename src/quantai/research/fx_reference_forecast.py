"""Separate latest-vintage ECB reference-quote forecast research, not trade prices.

A month-m issue forecasts the change between reference quotes on the last
jointly observed dates of months m and m+1, neither complete at issue.
Historical availability uses disclosed proxy timing only, never as-issued proof.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np

from quantai.data.ecb_reference_fx import (
    ARCHIVE_SHA,
    ECB_REFERENCE,
    ECB_TERMS,
    RECEIPT_SHA,
    SOURCE,
    Archive,
    ReferenceRow,
    available_at,
    cross_rate,
    load_archive,
)
from quantai.research.commodity_forecast import _block_sensitivity

SCHEMA = "quantai-ecb-reference-fx-forecast-study-v1"
PAIRS = ("USD", "JPY", "GBP", "CHF")
LAGS = (1, 2, 7)
PRIMARY_LAG = 2
ISSUE_DAY = 5
MAX_ENDPOINT_GAP_DAYS = 7
ALPHAS = (1.0, 10.0, 100.0)
COHORTS = (
    ("train", date(2000, 1, 1), date(2009, 9, 1)),
    ("tune", date(2010, 1, 1), date(2016, 9, 1)),
    ("holdout", date(2017, 1, 1), date(2025, 11, 1)),
)
FEATURES = ("own_1m", "own_3m", "other_three_mean_1m", "other_three_mean_3m",
            "other_three_population_dispersion_1m")
DESIGN = {
    "quote_direction": "foreign currency units per one EUR",
    "currencies": list(PAIRS),
    "monthly_endpoint": "last date jointly observed for all four reference quotes, at most seven calendar days before month end",
    "issue": "month m at UTC day 5 midnight",
    "target": "ln(Q[m+1,c]/Q[m,c]) on jointly observed endpoints",
    "features": list(FEATURES),
    "feature_source": "latest completed proxy-available month m-1 or m-2; exact adjacent four-month endpoint lookback",
    "cohorts": {name: [first.isoformat(), last.isoformat()] for name, first, last in COHORTS},
    "proxy_lag_days": list(LAGS),
    "primary_lag_days": PRIMARY_LAG,
    "model": "separate per-currency ridge, unpenalized intercept; summed squared error plus alpha times squared slopes",
    "preprocessing": "fit-only mean and population standard deviation, unit scale for degenerate variance",
    "alpha_candidates": list(ALPHAS),
    "selection": "per-currency minimum tune RMSE, ties lowest alpha; refit train+tune, no holdout selection",
    "baselines": ["zero_log_change", "prior_fit_sample_mean"],
    "comparison_support": "every planned month in every lag and currency; fail closed rather than silently drop rows",
    "group_aggregation": "equal currency weight per month; aggregate same-support RMSE and MAE, no currency-row independence",
    "uncertainty": "monthly mean ridge-minus-zero squared loss; fixed 12-month noncircular moving blocks, 1000 draws, seed1729",
}


@dataclass(frozen=True, slots=True)
class MonthFeatures:
    issue: datetime
    source_month: date
    values: tuple[tuple[float, ...], ...]


@dataclass(frozen=True, slots=True)
class MonthSample:
    feature: MonthFeatures
    target_month: date
    label_available_proxy: datetime
    labels: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Ridge:
    center: np.ndarray
    scale: np.ndarray
    response_mean: float
    slopes: np.ndarray
    currency_index: int

    def predict(self, rows: tuple[MonthFeatures, ...]) -> np.ndarray:
        x = _feature_array(rows, self.currency_index)
        return ((x - self.center) / self.scale) @ self.slopes + self.response_mean


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _shift(month: date, delta: int) -> date:
    if month.day != 1:
        raise ValueError("calendar month start required")
    i = month.year * 12 + month.month - 1 + delta
    return date(i // 12, i % 12 + 1, 1)


def _months(first: date, last: date) -> tuple[date, ...]:
    out = []
    current = first
    while current <= last:
        out.append(current)
        current = _shift(current, 1)
    return tuple(out)


def _issue(month: date) -> datetime:
    return datetime(month.year, month.month, ISSUE_DAY, tzinfo=UTC)


def _end_gap(month: date, row: ReferenceRow) -> int:
    return (_shift(month, 1) - timedelta(days=1) - row.day).days


def monthly_endpoints(history: Archive) -> tuple[dict[date, ReferenceRow], dict[date, date]]:
    """Last jointly observed row, plus last archive date of each completed month."""
    if not history.rows or history.capture.tzinfo is None or history.capture.utcoffset() != timedelta(0):
        raise ValueError("nonempty UTC-captured reference history required")
    endpoints, last_days = {}, {}
    prior = None
    for row in history.rows:
        if prior is not None and row.day <= prior:
            raise ValueError("unordered or duplicate reference-date stream")
        prior = row.day
        month = row.day.replace(day=1)
        if row.day > history.capture.date():
            raise ValueError("reference date after actual capture")
        if _shift(month, 1) > history.capture.date():
            continue  # no incomplete trailing source month
        last_days[month] = row.day
        if row.rates.get("EUR") != Fraction(1):
            raise ValueError("explicit EUR identity required")
        values = tuple(cross_rate(row, "EUR", quote) for quote in PAIRS)
        if any(v is not None and (not isinstance(v, Fraction) or v <= 0) for v in values):
            raise ValueError("invalid selected reference quote")
        if all(v is not None for v in values):
            endpoints[month] = row
    return endpoints, last_days


def _endpoint(endpoints: dict[date, ReferenceRow], month: date) -> ReferenceRow:
    row = endpoints.get(month)
    if row is None or not 0 <= _end_gap(month, row) <= MAX_ENDPOINT_GAP_DAYS:
        raise ValueError("missing or stale monthly joint endpoint")
    return row


def _available(row: ReferenceRow, history: Archive, lag: int | None) -> datetime:
    return available_at(row, history.capture, "capture_only" if lag is None else "retrospective_emulation",
                        1 if lag is None else lag)


def _change(a: ReferenceRow, b: ReferenceRow, quote: str) -> float:
    prev, curr = cross_rate(a, "EUR", quote), cross_rate(b, "EUR", quote)
    if prev is None or curr is None:
        raise ValueError("unpaired reference quote")
    value = math.log(float(curr / prev))
    if not math.isfinite(value):
        raise ValueError("nonfinite quoted change")
    return value


def build_features(history: Archive, endpoints: dict[date, ReferenceRow], month: date,
                   lag: int | None) -> MonthFeatures | None:
    if lag is not None and lag not in LAGS:
        raise ValueError("unknown frozen release proxy lag")
    issue = _issue(month)
    # In actual-capture-only mode nothing in an earlier historical issue is
    # available; do not infer eligibility merely from the reference day.
    if lag is None and history.capture > issue:
        return None
    source = None
    for age in (1, 2):
        candidate = _shift(month, -age)
        row = _endpoint(endpoints, candidate)
        if _available(row, history, lag) <= issue:
            source = candidate
            break
    if source is None:
        return None
    lookback = tuple(_endpoint(endpoints, day) for day in _months(_shift(source, -3), source))
    if len(lookback) != 4 or any(_available(row, history, lag) > issue for row in lookback):
        raise ValueError("required feature endpoint not available at issue")
    last = lookback[-1]
    one = tuple(_change(lookback[-2], last, quote) for quote in PAIRS)
    three = tuple(_change(lookback[0], last, quote) for quote in PAIRS)
    matrix = []
    for i in range(len(PAIRS)):
        others_one = tuple(value for j, value in enumerate(one) if i != j)
        others_three = tuple(value for j, value in enumerate(three) if i != j)
        mean_one = math.fsum(others_one) / 3
        mean_three = math.fsum(others_three) / 3
        sd = math.sqrt(math.fsum((v - mean_one)**2 for v in others_one) / 3)
        matrix.append((one[i], three[i], mean_one, mean_three, sd))
    return MonthFeatures(issue, source, tuple(matrix))


def sample(history: Archive, endpoints: dict[date, ReferenceRow], month: date, lag: int) -> MonthSample:
    features = build_features(history, endpoints, month, lag)
    if features is None:
        raise ValueError("incomplete prespecified common feature support")
    target = _shift(month, 1)
    first, last = _endpoint(endpoints, month), _endpoint(endpoints, target)
    # A final jointly observed monthly endpoint is not established before
    # calendar-month completion, even if its raw observation lag has elapsed.
    completed = _shift(target, 1)
    completion_clock = datetime(completed.year, completed.month, 1, tzinfo=UTC)
    label_time = max(_available(first, history, lag), _available(last, history, lag), completion_clock)
    if label_time <= features.issue:
        raise ArithmeticError("target quote labels not future of issue")
    return MonthSample(features, target, label_time, tuple(_change(first, last, quote) for quote in PAIRS))


def prepare_cohorts(history: Archive, endpoints: dict[date, ReferenceRow]) -> dict[int, dict[str, tuple[MonthSample, ...]]]:
    modes = {}
    for lag in LAGS:
        modes[lag] = {name: tuple(sample(history, endpoints, month, lag) for month in _months(first, last))
                      for name, first, last in COHORTS}
    for cohort, _, _ in COHORTS:
        primary = tuple((r.feature.issue, r.target_month, r.labels) for r in modes[PRIMARY_LAG][cohort])
        for lag in LAGS:
            if primary != tuple((r.feature.issue, r.target_month, r.labels) for r in modes[lag][cohort]):
                raise ValueError("mismatched paired month/currency support")
    return modes


def _feature_array(rows: tuple[MonthFeatures, ...], currency_index: int) -> np.ndarray:
    if not rows or type(currency_index) is not int or not 0 <= currency_index < len(PAIRS):
        raise ValueError("nonempty feature rows and known currency index required")
    x = np.asarray([row.values[currency_index] for row in rows], dtype=np.float64)
    if x.shape != (len(rows), len(FEATURES)) or not np.isfinite(x).all():
        raise ValueError("invalid finite feature array")
    return x


def _label_array(rows: tuple[MonthSample, ...], i: int) -> np.ndarray:
    values = np.asarray([r.labels[i] for r in rows], dtype=np.float64)
    if not len(values) or not np.isfinite(values).all():
        raise ValueError("invalid finite labels")
    return values


def fit_ridge(rows: tuple[MonthSample, ...], i: int, alpha: float) -> Ridge:
    if type(alpha) not in (int, float) or alpha not in ALPHAS:
        raise ValueError("non-prespecified ridge alpha")
    x = _feature_array(tuple(r.feature for r in rows), i)
    y = _label_array(rows, i)
    center = x.mean(axis=0)
    scale = x.std(axis=0, ddof=0)
    scale = np.where(scale > 1e-15, scale, 1.0)
    z = (x - center) / scale
    mean = float(y.mean())
    slopes = np.linalg.solve(z.T @ z + alpha * np.eye(x.shape[1]), z.T @ (y - mean))
    if not np.isfinite(slopes).all():
        raise ValueError("nonfinite fitted ridge")
    return Ridge(center, scale, mean, slopes, i)


def _rounded(value: float) -> float:
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("nonfinite aggregate")
    return round(n, 12)


def _errors(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float]:
    if actual.shape != predicted.shape or not actual.size or not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("invalid paired prediction support")
    residual = predicted - actual
    return math.sqrt(float(np.mean(residual**2))), float(np.mean(np.abs(residual)))


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    rmse, mae = _errors(actual, predicted)
    return {"paired_currency_rows": int(actual.size), "rmse": _rounded(rmse), "mae": _rounded(mae)}


def _chronology(before: tuple[MonthSample, ...], after: tuple[MonthSample, ...]) -> None:
    if not before or not after or max(r.label_available_proxy for r in before) >= min(r.feature.issue for r in after):
        raise ValueError("earlier fitted label availability reaches later issue")


def run_mode(cohorts: dict[str, tuple[MonthSample, ...]]) -> dict:
    train, tune, test = (cohorts[key] for key in ("train", "tune", "holdout"))
    _chronology(train, tune)
    _chronology(train+tune, test)
    actual_cols = []
    prediction_cols = {"ridge": [], "zero_log_change": [], "prior_fit_sample_mean": []}
    currency_results = {}
    for i, currency in enumerate(PAIRS):
        tune_y, train_y = _label_array(tune, i), _label_array(train, i)
        tuning_feature = tuple(row.feature for row in tune)
        candidates = {alpha: _errors(tune_y, fit_ridge(train, i, alpha).predict(tuning_feature))[0] for alpha in ALPHAS}
        chosen = min(ALPHAS, key=lambda alpha: (candidates[alpha], alpha))
        frozen = fit_ridge(train+tune, i, chosen)
        actual = _label_array(test, i)
        predictions = {"ridge": frozen.predict(tuple(row.feature for row in test)),
                       "zero_log_change": np.zeros_like(actual),
                       "prior_fit_sample_mean": np.full_like(actual, frozen.response_mean)}
        actual_cols.append(actual)
        for name, value in predictions.items():
            prediction_cols[name].append(value)
        currency_results[currency] = {
            "tune_candidate_rmse": {str(int(a)): _rounded(candidates[a]) for a in ALPHAS},
            "tune_zero": _metrics(tune_y, np.zeros_like(tune_y)),
            "tune_prior_mean": _metrics(tune_y, np.full_like(tune_y, float(train_y.mean()))),
            "selected_alpha": chosen,
            "holdout_metrics": {name: _metrics(actual, pred) for name, pred in predictions.items()},
            "ridge_minus_zero_mse": _rounded(np.mean((predictions["ridge"] - actual)**2 - actual**2)),
        }
    actual = np.column_stack(actual_cols)
    forecasts = {key: np.column_stack(cols) for key, cols in prediction_cols.items()}
    # Retain cross-currency dependence: one mean paired loss gap per *month*,
    # never resample individual currency rows as independent observations.
    monthly_gaps = tuple(float(v) for v in np.mean((forecasts["ridge"] - actual)**2 - actual**2, axis=1))
    issues = tuple(row.feature.issue.date().replace(day=1) for row in test)
    years = tuple(row.target_month.year for row in test)
    leave_year = []
    for year in sorted(set(years)):
        retained = tuple(gap for gap, y in zip(monthly_gaps, years, strict=True) if y != year)
        leave_year.append({"excluded_target_year": year, "retained_month_count": len(retained),
                           "ridge_minus_zero_mse": _rounded(math.fsum(retained) / len(retained)) if retained else None})
    return {
        "cohorts": {name: {
            "months": len(rows),
            "first_issue": rows[0].feature.issue.isoformat(),
            "last_issue": rows[-1].feature.issue.isoformat(),
            "last_label_availability_proxy": max(row.label_available_proxy for row in rows).isoformat(),
            "latest_source_age_counts": dict(sorted(Counter(
                str((row.feature.issue.year-row.feature.source_month.year)*12
                    + row.feature.issue.month-row.feature.source_month.month) for row in rows
            ).items())),
        } for name, rows in cohorts.items()},
        "currency_metrics": currency_results,
        "holdout_equal_currency_month_metrics": {name: _metrics(actual, pred) for name, pred in forecasts.items()},
        "holdout_month_clusters": len(monthly_gaps),
        "ridge_minus_zero_month_mean_mse": _rounded(math.fsum(monthly_gaps) / len(monthly_gaps)),
        "monthly_cluster_block_sensitivity": _block_sensitivity(monthly_gaps, issues),
        "leave_one_target_year_out": leave_year,
    }


def audit_fx_forecast(root: Path) -> dict:
    history = load_archive(root/"eurofxref-hist.zip", root/"ecb-source-receipt.json", ARCHIVE_SHA, RECEIPT_SHA)
    endpoints, last_days = monthly_endpoints(history)
    modes = prepare_cohorts(history, endpoints)
    planned = tuple(month for _, first, last in COHORTS for month in _months(first, last))
    capture_supported = sum(build_features(history, endpoints, month, None) is not None for month in planned)
    if capture_supported:
        raise ArithmeticError("historical capture-only access unexpectedly supported")
    used_months = set()
    for cohorts in modes.values():
        for rows in cohorts.values():
            for row in rows:
                used_months.update(_months(_shift(row.feature.source_month, -3), row.feature.source_month))
                used_months.update((_shift(row.target_month,-1), row.target_month))
    gaps = tuple(_end_gap(month, _endpoint(endpoints, month)) for month in used_months)
    body = {
        "schema": SCHEMA,
        "scope": "retrospective_latest_vintage_reference_quote_research_only",
        "source": {"attribution": "European Central Bank euro foreign exchange reference history",
                   "url": SOURCE, "reference": ECB_REFERENCE, "terms": ECB_TERMS,
                   "archive_sha256": history.zip_digest, "receipt_sha256": history.receipt_digest,
                   "csv_sha256": history.csv_digest, "capture_utc": history.capture.isoformat(),
                   "row_count": len(history.rows), "commercial_redistribution_or_training_cleared": False},
        "frozen_design": DESIGN,
        "design_sha256": digest(DESIGN),
        "support": {"common_planned_issue_months": len(planned), "excluded_months": 0,
                    "common_currency_rows_per_mode": len(planned)*len(PAIRS),
                    "capture_only_historical_supported_months": capture_supported,
                    "used_joint_endpoint_month_count": len(used_months),
                    "max_used_endpoint_gap_to_month_end_days": max(gaps),
                    "used_endpoints_before_last_archive_date_same_month": sum(
                        endpoints[month].day < last_days[month] for month in used_months)},
        "proxy_lag_results": {str(lag): run_mode(modes[lag]) for lag in LAGS},
        "limitations": {
            "timing": "Europe/Berlin local midnight plus proxy calendar-day lag, latest retrieved vintage; actual issue/revision timing unknown.",
            "endpoint": "Last jointly reported date is not a synchronized tradable month-end execution price.",
            "label_clock": "Conservative maximum of endpoint proxy availability and completed target calendar month.",
            "model": "Research fit in local memory only, no individual predictions, raw data or weights exported.",
            "selection": "Frozen separate FX study, no earlier registered QuantAI holdout or claim of prior public registration.",
            "dependence": "All currencies share EUR base and common dates; monthly clustered sensitivity, no currency-row independence.",
            "scope": "Quoted-reference log changes, not exchange-traded returns, recommendation, live orders, strategy P&L or proof of alpha.",
            "uncertainty": "Descriptive percentile and leave-target-year sensitivity; no coverage or multiple-selection claim.",
            "rights": "ECB reference/terms reviewed for source identity only; commercial use and third-party rights need separate clearance.",
        },
        "numpy_version": np.__version__,
    }
    return {**body, "content_sha256": digest(body)}
