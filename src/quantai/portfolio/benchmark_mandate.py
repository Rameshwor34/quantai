"""Hypothetical long-only mandate targets; never a claim of real index weights or fills.

Targets minimize annualized absolute variance using only admitted prior returns.
Active risk is forecast tracking error, not realized tracking error. The
classification model is one declared sector, country and currency per asset;
currency classification is NOT look-through FX exposure or a hedge model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from numbers import Real

import cvxpy as cp
import numpy as np
import pandas as pd

from quantai.portfolio._inputs import aligned_weights, finite_returns, positive_integer
from quantai.portfolio.allocation import AllocationPlan
from quantai.portfolio.cvar import _validate, shrunk_covariance

_DIMENSIONS = ("sector", "country", "currency")
_TOL = 1e-8  # absolute weight or annualized volatility fraction


@dataclass(frozen=True)
class MandateSnapshot:
    """Explicit dated, complete claims for one decision, not forward-filled.

    Receipt hashes identify caller-supplied evidence; they do not authenticate it.
    Effective and observation clocks for weights and classifications are separate.
    """

    decision_at: pd.Timestamp
    benchmark_weights: pd.Series
    weights_effective_at: pd.Timestamp
    weights_observed_at: pd.Timestamp
    weights_receipt_sha256: str
    classifications: pd.DataFrame
    classifications_effective_at: pd.Timestamp
    classifications_observed_at: pd.Timestamp
    classifications_receipt_sha256: str


@dataclass(frozen=True)
class MandateLimits:
    """Weight fractions; annual tracking error is a return-volatility fraction.

    All observed classification groups need an explicit absolute and active
    limit. There is no default for an unnamed aggregate exposure.
    """

    bounds: tuple[float, float]
    max_name_active: float
    max_tracking_error: float
    periods_per_year: int
    base_currency: str
    group_min: pd.Series
    group_max: pd.Series
    group_max_active: pd.Series


def _utc(value, name: str) -> pd.Timestamp:
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be an explicit UTC timestamp") from exc
    if pd.isna(stamp) or stamp.tz is None or str(stamp.tz) != "UTC":
        raise ValueError(f"{name} must be an explicit UTC timestamp")
    return stamp


def _clocks(decision, effective, observed, receipt, name):
    effective = _utc(effective, f"{name} effective")
    observed = _utc(observed, f"{name} observed")
    if effective > decision or observed >= decision:
        raise ValueError(f"{name} must be effective by decision and observed strictly before it")
    if not isinstance(receipt, str) or not re.fullmatch(r"[0-9a-f]{64}", receipt):
        raise ValueError(f"{name} requires a source receipt SHA-256")


def _unit_fraction(value, name):
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
            or not np.isfinite(value) or not 0 <= value <= 1):
        raise ValueError(f"{name} must be a finite fraction in [0,1]")
    return float(value)


def _complete_groups(values, groups, name):
    if (not isinstance(values, pd.Series) or not values.index.is_unique
            or len(values) != len(groups) or not groups.isin(values.index).all()):
        raise ValueError(f"{name} must match every exposure group exactly")
    return np.array([_unit_fraction(v, name) for v in values.reindex(groups)], dtype=float)


def exposure_matrix(classifications: pd.DataFrame, assets: pd.Index) -> pd.DataFrame:
    """Build the explicit one-hot group × asset constraint matrix."""
    if (not isinstance(classifications, pd.DataFrame) or not classifications.index.is_unique
            or len(classifications) != len(assets) or not assets.isin(classifications.index).all()
            or not classifications.columns.is_unique or set(classifications.columns) != set(_DIMENSIONS)):
        raise ValueError("classifications must give exactly sector/country/currency for every asset")
    c = classifications.reindex(index=assets, columns=list(_DIMENSIONS))
    rows, labels = [], []
    for dimension in _DIMENSIONS:
        values = c[dimension]
        if not all(isinstance(v, str) and v.strip() == v and v and
                   v.casefold() not in {"unknown", "missing", "unclassified", "n/a"}
                   for v in values):
            raise ValueError("missing or unknown classification is not a supported exposure")
        for group in sorted(values.unique()):
            rows.append((values == group).to_numpy(dtype=float))
            labels.append((dimension, group))
    return pd.DataFrame(rows, index=pd.MultiIndex.from_tuples(labels, names=["dimension", "group"]),
                        columns=assets)


def solve_benchmark_mandate(
    training: pd.DataFrame, snapshot: MandateSnapshot, limits: MandateLimits, *,
    return_observed_at: pd.Series, expected_return_labels: pd.DatetimeIndex,
) -> dict:
    """Solve and independently check one hypothetical target.

    Return index denotes start of its observation; the separately supplied UTC
    observation clock must be after that label and strictly before decision.
    Inputs are declared common-base-currency simple total returns on a complete
    expected calendar. The annualization frequency assumes regular economic
    periods; these caller declarations do not verify source/calendar truth.
    """
    x = finite_returns(training, min_rows=3)
    if not isinstance(x.index, pd.DatetimeIndex) or str(x.index.tz) != "UTC":
        raise ValueError("training requires ordered UTC return labels")
    if not isinstance(expected_return_labels, pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("training labels must match the declared complete observation calendar")
    decision = _utc(snapshot.decision_at, "decision")
    if x.index[-1] >= decision:
        raise ValueError("training labels must be strictly prior to decision")
    if (not isinstance(return_observed_at, pd.Series)
            or not return_observed_at.index.equals(x.index)):
        raise ValueError("return observation clocks must match the entire training index")
    observed = pd.DatetimeIndex([_utc(v, "return observed") for v in return_observed_at])
    if (observed <= x.index).any() or (observed >= decision).any():
        raise ValueError("training returns must be observed after their start and strictly before decision")
    if (x.to_numpy() < -1).any():
        raise ValueError("simple returns cannot be below -100%")
    _clocks(decision, snapshot.weights_effective_at, snapshot.weights_observed_at,
            snapshot.weights_receipt_sha256, "benchmark weights")
    _clocks(decision, snapshot.classifications_effective_at, snapshot.classifications_observed_at,
            snapshot.classifications_receipt_sha256, "classifications")
    b = aligned_weights(snapshot.benchmark_weights, x.columns)
    if (b < 0).any():
        raise ValueError("benchmark must be long-only and fully invested; no renormalization")
    lo, hi = _validate(.95, limits.bounds, len(b))
    if lo < 0:
        raise ValueError("mandate requires long-only bounds")
    name_cap = _unit_fraction(limits.max_name_active, "name active cap")
    te_cap = _unit_fraction(limits.max_tracking_error, "annual tracking error cap")
    frequency = positive_integer(limits.periods_per_year, "periods_per_year")
    if not isinstance(limits.base_currency, str) or not re.fullmatch(r"[A-Z]{3}", limits.base_currency):
        raise ValueError("common return base currency must be explicitly declared")
    matrix = exposure_matrix(snapshot.classifications, x.columns)
    e = matrix.to_numpy()
    gmin = _complete_groups(limits.group_min, matrix.index, "group_min")
    gmax = _complete_groups(limits.group_max, matrix.index, "group_max")
    gac = _complete_groups(limits.group_max_active, matrix.index, "group_max_active")
    if (gmin > gmax).any():
        raise ValueError("group minimum is greater than maximum")

    c = shrunk_covariance(x).to_numpy(dtype=float) * frequency
    c = (c + c.T) / 2
    if not np.isfinite(c).all():
        raise ValueError("annual covariance is non-finite")
    eig, vec = np.linalg.eigh(c)
    if eig.min() < -1e-10 * max(float(np.max(np.abs(c))), 1e-18):
        raise ValueError("annual covariance is not positive semidefinite")
    root = np.sqrt(np.maximum(eig, 0))[:, None] * vec.T
    spectral = float(np.linalg.norm(root, ord=2))
    if not np.isfinite(spectral):
        raise ValueError("covariance spectral norm is non-finite")
    scale = spectral if spectral else 1.
    scaled_c = (c / scale) / scale

    w = cp.Variable(len(b))
    active = w - b
    constraints = [cp.sum(w) == 1, w >= lo, w <= hi, cp.abs(active) <= name_cap,
                   e @ w >= gmin, e @ w <= gmax, cp.abs(e @ active) <= gac]
    # Any two long-only unit portfolios differ by at most two in L1;
    # thus TE <= 2 * spectral. Omit only a mathematically redundant
    # constraint, avoiding ill-scaled RHS for zero/tiny covariance.
    if spectral and te_cap / 2 < spectral:
        constraints.append(cp.norm((root / scale) @ active, 2) <= te_cap / scale)
    problem = cp.Problem(cp.Minimize(cp.sum_squares((root / scale) @ w)), constraints)
    try:
        problem.solve(solver=cp.CLARABEL, tol_gap_abs=1e-10, tol_feas=1e-10, tol_gap_rel=1e-10)
    except cp.error.SolverError as exc:
        raise ValueError("mandate solver failed; no target emitted") from exc
    if problem.status != cp.OPTIMAL or w.value is None or not np.isfinite(problem.value):
        raise ValueError(f"mandate solver did not return an optimal target: {problem.status}")

    def diagnostics(candidate):
        a = candidate - b
        group = e @ candidate
        group_active = e @ a
        variance = max(float(candidate @ c @ candidate), 0.)
        te = np.sqrt(max(float(a @ c @ a), 0.))
        if not np.isfinite([variance, te]).all():
            raise ValueError("non-finite target risk")
        violation = max(
            abs(float(candidate.sum()) - 1), float(np.max(lo - candidate)),
            float(np.max(candidate - hi)), float(np.max(np.abs(a) - name_cap)),
            float(te - te_cap), float(np.max(gmin - group)), float(np.max(group - gmax)),
            float(np.max(np.abs(group_active) - gac)), 0.)
        return variance, float(te), group, group_active, violation

    candidate = np.asarray(w.value, dtype=float).reshape(-1)
    if not np.isfinite(candidate).all() or diagnostics(candidate)[-1] > _TOL:
        raise ValueError("solver candidate violates independently checked mandate limits")
    # Only remove floating-point negative zeros; check the entire mandate again.
    candidate = np.maximum(candidate, 0.)
    candidate /= candidate.sum()
    variance, te, group, group_active, violation = diagnostics(candidate)
    if violation > _TOL:
        raise ValueError("normalization would violate mandate constraints")
    # Check objective consistency and a known feasible benchmark comparator.
    scaled_objective = float(candidate @ scaled_c @ candidate)
    if not np.isfinite(scaled_objective) or abs(scaled_objective - float(problem.value)) > 1e-7:
        raise ValueError("solver objective does not reconcile with target variance")
    bvariance, _, _, _, bviolation = diagnostics(b)
    if bviolation <= _TOL and scaled_objective > float(b @ scaled_c @ b) + 1e-8:
        raise ValueError("target objective worse than feasible benchmark")
    return {
        "weights": pd.Series(candidate, index=x.columns),
        "benchmark_weights": pd.Series(b, index=x.columns),
        "active_weights": pd.Series(candidate - b, index=x.columns),
        "annual_covariance": pd.DataFrame(c, index=x.columns, columns=x.columns),
        "annual_variance": variance, "forecast_tracking_error": te,
        "tracking_error_cap": te_cap, "tracking_error_slack": te_cap - te,
        "exposure_matrix": matrix,
        "group_diagnostics": pd.DataFrame({
            "weight": group, "benchmark_weight": e @ b, "active_weight": group_active,
            "min_weight": gmin, "max_weight": gmax, "max_abs_active": gac,
        }, index=matrix.index),
        "benchmark_feasible": bviolation <= _TOL,
        "benchmark_annual_variance": bvariance,
        "max_constraint_violation": violation,
        "numerical_tolerance": _TOL,
        "latest_return_observed_at": observed.max(),
        "base_currency": limits.base_currency,
        "periods_per_year": frequency,
        "model_scope": "hypothetical_prior_only_target_not_execution",
    }


def benchmark_allocation_plan(
    returns: pd.DataFrame, *, return_observed_at: pd.Series, expected_return_labels: pd.DatetimeIndex,
    snapshots: list[MandateSnapshot], limits: MandateLimits, lookback: int,
    rebalance_every: int, evaluation_start,
) -> AllocationPlan:
    """Freeze a causal target sequence compatible with the existing cost replay.

    Each scheduled decision requires its own exact dated claims; no fallback
    to the preceding snapshot. The replay trades hypothetical targets and does
    not certify constraints on drifted holdings, realized tracking error or fills.
    """
    x = finite_returns(returns, min_rows=4)
    if not isinstance(x.index, pd.DatetimeIndex) or str(x.index.tz) != "UTC":
        raise ValueError("returns require ordered UTC observation starts")
    if not isinstance(expected_return_labels, pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("return labels must match the declared complete observation calendar")
    if (not isinstance(return_observed_at, pd.Series)
            or not return_observed_at.index.equals(x.index)):
        raise ValueError("all return observation clocks must align exactly")
    lookback = positive_integer(lookback, "lookback", minimum=3)
    cadence = positive_integer(rebalance_every, "rebalance_every")
    start = _utc(evaluation_start, "evaluation_start")
    if start not in x.index or x.index.get_loc(start) < lookback:
        raise ValueError("evaluation start requires a complete prior lookback")
    positions = list(range(x.index.get_loc(start), len(x), cadence))
    schedule = x.index[positions]
    lookup = {_utc(s.decision_at, "snapshot decision"): s for s in snapshots}
    if len(lookup) != len(snapshots) or set(lookup) != set(schedule):
        raise ValueError("one exact benchmark/classification snapshot per scheduled decision is required")
    targets, audits = [], []
    for i in positions:
        train = x.iloc[i-lookback:i]
        label = x.index[i]
        result = solve_benchmark_mandate(train, lookup[label], limits,
                                         return_observed_at=return_observed_at.iloc[i-lookback:i],
                                         expected_return_labels=expected_return_labels[i-lookback:i])
        targets.append(result["weights"].rename(label))
        audits.append({
            "train_start": train.index[0], "train_end": train.index[-1],
            "train_observations": lookback,
            "latest_return_observed_at": result["latest_return_observed_at"],
            "forecast_tracking_error": result["forecast_tracking_error"],
            "base_currency": result["base_currency"],
            "periods_per_year": result["periods_per_year"],
            "annual_variance": result["annual_variance"],
            "max_constraint_violation": result["max_constraint_violation"],
            "benchmark_weights": result["benchmark_weights"].to_dict(),
            "active_weights": result["active_weights"].to_dict(),
            "group_diagnostics": result["group_diagnostics"].to_dict(orient="index"),
            "weights_effective_at": _utc(lookup[label].weights_effective_at, "weights effective"),
            "weights_observed_at": _utc(lookup[label].weights_observed_at, "weights observed"),
            "weights_receipt_sha256": lookup[label].weights_receipt_sha256,
            "classifications_effective_at": _utc(lookup[label].classifications_effective_at, "class effective"),
            "classifications_observed_at": _utc(lookup[label].classifications_observed_at, "class observed"),
            "classifications_receipt_sha256": lookup[label].classifications_receipt_sha256,
            "benchmark_feasible": result["benchmark_feasible"],
        })
    t = pd.DataFrame(targets)
    t.index.name = "execution"
    return AllocationPlan(t, pd.DataFrame(audits, index=t.index), start,
                          "benchmark_min_variance", lookback, cadence, limits.bounds)
