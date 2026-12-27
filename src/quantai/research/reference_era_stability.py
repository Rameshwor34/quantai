"""Exploratory prior-only held-era reference change stability, not market P&L."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path

from quantai.data.treasury_macro import RECEIPT_SHA256, SOURCES, load_pinned_sources
from quantai.research import fed_h10_broad_reference as h10
from quantai.research.historical_joint_factor_review import (
    SCALE,
    _integer_point_change,
    _point,
    _valid_sources,
)

ERAS = (
    ("2006-2010", date(2006, 1, 2), date(2010, 12, 31)),
    ("2011-2015", date(2011, 1, 1), date(2015, 12, 31)),
    ("2016-2019", date(2016, 1, 1), date(2019, 12, 31)),
    ("2020-2021", date(2020, 1, 1), date(2021, 12, 31)),
    ("2022-2024", date(2022, 1, 1), date(2024, 12, 31)),
)
FEATURE_SCALE_BP = (10, 10, 100)
PENALTY = 10
MIN_TRAIN = 60
MIN_TEST = 30
DESIGN = {
    "eras": [(key, start.isoformat(), end.isoformat()) for key, start, end in ERAS],
    "features": "strictly earlier t-2 to t-1 2Y/10Y nominal yield and H10 reference index changes",
    "target": "later t to t+1 nominal broad-dollar reference index simple change bp",
    "axis": "four consecutive weekday date labels contained in one era, no missing bridge",
    "features_scaled_by_fixed_bp": list(FEATURE_SCALE_BP),
    "rounding_ticks_per_bp": SCALE,
    "ridge_penalty": PENALTY,
    "fit_arms": ["expanding_prior_only", "previous_era_only"],
    "comparators": ["zero_reference_change", "expanding_prior_mean", "previous_era_mean"],
    "min_train": MIN_TRAIN, "min_test": MIN_TEST,
    "scope": "exploratory_current_capture_reference_only_not_historical_preregistration",
}


def _hash(x):
    return hashlib.sha256(json.dumps(x, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


DESIGN_SHA256 = _hash(DESIGN)


@dataclass(frozen=True)
class Sample:
    issue_label: date
    target_end: date
    feature_ticks: tuple[int, int, int]
    target_ticks: int


def prepare(archive, panel, eras=ERAS):
    _valid_sources(archive, panel)
    output = []
    prior_end = None
    seen = set()
    for ident, start, end in eras:
        if (type(start) is not date or type(end) is not date or start >= end or ident in seen
                or (prior_end is not None and start <= prior_end)):
            raise ValueError("disjoint chronologically ordered reference eras required")
        prior_end = end
        seen.add(ident)
        rows = []
        candidates = 0
        withheld = 0
        for i in range(2, (end-start).days):
            issue = start+timedelta(days=i)
            labels = tuple(issue+timedelta(days=k) for k in (-2, -1, 0, 1))
            if any(d.weekday() >= 5 for d in labels):
                continue
            candidates += 1
            points = tuple(_point(archive, panel, d) for d in labels)
            if any(p is None for p in points):
                withheld += 1
                continue
            x = _integer_point_change(points[0], points[1])
            y = _integer_point_change(points[2], points[3])
            assert x is not None and y is not None
            rows.append(Sample(issue, labels[-1], x, y[2]))
        if len(rows)+withheld != candidates:
            raise ArithmeticError("candidate accounting mismatch")
        output.append((ident, start, end, tuple(rows), candidates, withheld))
    return output


def _x(row: Sample):
    return tuple(F(value, SCALE*scale) for value, scale in zip(row.feature_ticks, FEATURE_SCALE_BP, strict=True))


def _y(row: Sample):
    return F(row.target_ticks, SCALE)


def _solve(matrix, rhs):
    """Small exact rational Gauss-Jordan linear solve."""
    a = [list(row)+[value] for row, value in zip(matrix, rhs, strict=True)]
    n = len(a)
    for col in range(n):
        pivot = next((j for j in range(col, n) if a[j][col]), None)
        if pivot is None:
            raise ArithmeticError("singular exact normal equations")
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [v/scale for v in a[col]]
        for j in range(n):
            if j == col:
                continue
            multiplier = a[j][col]
            a[j] = [v-multiplier*w for v,w in zip(a[j], a[col], strict=True)]
    solution = tuple(row[-1] for row in a)
    if any(sum(v*w for v,w in zip(row, solution, strict=True)) != target
           for row, target in zip(matrix, rhs, strict=True)):
        raise ArithmeticError("exact normal equations failed")
    return solution


@dataclass(frozen=True)
class Ridge:
    center: tuple[F, F, F]
    mean: F
    slopes: tuple[F, F, F]
    last_target: date

    def predict(self, issue_label: date, feature_ticks: tuple[int, int, int]) -> F:
        if issue_label <= self.last_target:
            raise ValueError("prior fitted labels must end strictly before held issue")
        features = tuple(F(v, SCALE*s) for v,s in zip(feature_ticks, FEATURE_SCALE_BP, strict=True))
        return self.mean + sum(coef*(x-center) for coef,x,center in zip(self.slopes, features, self.center, strict=True))


def fit(rows: tuple[Sample, ...]):
    if len(rows) < MIN_TRAIN or any(s.issue_label >= s.target_end for s in rows):
        raise ValueError("sufficient earlier training sample required")
    x = tuple(_x(row) for row in rows)
    y = tuple(_y(row) for row in rows)
    n = len(rows)
    center = tuple(sum(row[j] for row in x)/n for j in range(3))
    mean = sum(y)/n
    cov = [[sum((row[i]-center[i])*(row[j]-center[j]) for row in x)+F(PENALTY if i==j else 0)
            for j in range(3)] for i in range(3)]
    rhs = [sum((row[i]-center[i])*(target-mean) for row,target in zip(x,y, strict=True))
           for i in range(3)]
    return Ridge(center, mean, _solve(cov, rhs), max(row.target_end for row in rows))


def score(rows, forecasts):
    if not rows or len(rows) != len(forecasts):
        raise ValueError("matched held-era predictions required")
    residuals = tuple(pred-_y(row) for row,pred in zip(rows, forecasts, strict=True))
    return {
        "mean_squared_error_bp2": str(sum(r*r for r in residuals)/len(rows)),
        "mean_absolute_error_bp": str(sum(abs(r) for r in residuals)/len(rows)),
        "bias_prediction_minus_target_bp": str(sum(residuals)/len(rows)),
    }


def assess(archive, panel, eras=ERAS):
    prepared = prepare(archive, panel, eras)
    all_prior = ()
    previous = ()
    results = []
    for ident, start, end, rows, candidates, missing in prepared:
        result = {"era": ident, "first_label": start.isoformat(), "last_label": end.isoformat(),
                  "candidate_issues": candidates, "complete_issues": len(rows), "withheld_missing": missing,
                  "expanding_prior_complete": len(all_prior), "previous_era_complete": len(previous),
                  "fit_status": "withheld_insufficient_prior_or_held_support", "metrics": None,
                  "expanding_ridge_minus_zero_mse_bp2": None, "previous_ridge_minus_zero_mse_bp2": None}
        if len(rows) >= MIN_TEST and len(previous) >= MIN_TRAIN and len(all_prior) >= MIN_TRAIN:
            exp, prev = fit(all_prior), fit(previous)
            if max(exp.last_target, prev.last_target) >= rows[0].issue_label:
                raise ValueError("training label crosses held-era issue")
            predictions = {
                "zero_reference_change": [F(0)]*len(rows),
                "expanding_prior_mean": [exp.mean]*len(rows),
                "previous_era_mean": [prev.mean]*len(rows),
                "expanding_prior_ridge": [exp.predict(row.issue_label, row.feature_ticks) for row in rows],
                "previous_era_ridge": [prev.predict(row.issue_label, row.feature_ticks) for row in rows],
            }
            metrics = {key: score(rows, vals) for key, vals in predictions.items()}
            zero = F(metrics["zero_reference_change"]["mean_squared_error_bp2"])
            result.update(fit_status="retrospective_complete_held_era",
                          metrics=metrics,
                          expanding_ridge_minus_zero_mse_bp2=str(F(metrics["expanding_prior_ridge"]["mean_squared_error_bp2"])-zero),
                          previous_ridge_minus_zero_mse_bp2=str(F(metrics["previous_era_ridge"]["mean_squared_error_bp2"])-zero))
        results.append(result)
        all_prior += rows
        previous = rows
    return results


def audit(source_dir: Path, h10_dir: Path | None = None):
    archives = load_pinned_sources(source_dir)
    panel, info = h10.load(source_dir/"fed-h10-broad" if h10_dir is None else h10_dir)
    rebase = h10.rebase(panel)
    body = {
        "schema": "quantai-private-reference-era-stability-v1",
        "scope": "Retrospective current-capture reference-price research; no historical as-issued timing, actual market returns, real trading, or causal/regulatory claim.",
        "design": DESIGN, "design_sha256": DESIGN_SHA256,
        "treasury_receipt_sha256": RECEIPT_SHA256,
        "treasury_source_sha256": {s.key:s.sha256 for s in SOURCES},
        "h10_receipt_sha256": h10.RECEIPT_SHA, "h10_data_sha256": h10.DATA_SHA,
        "treasury_capture_utc": archives["nominal"].captured_at.isoformat(),
        "h10_capture_utc": info["response_complete_utc"],
        "h10_rebase_check": rebase["consistent_with_rebased_monthly_average_at_display_precision"],
        "era_results": assess(archives["nominal"], panel),
        "historical_as_issued_verified": False, "prospective_registered_trial": False,
    }
    return {**body, "receipt_sha256": _hash(body)}
