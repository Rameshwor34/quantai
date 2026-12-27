"""Prior-only covariance-regime and estimation-window sensitivity.

All comparisons use one common decision calendar, an explicit long-only
box and declared common-currency simple total returns. Stress matrices
are stipulated PSD constructions or reweighted prior observations, not
probability models, future regime labels, or execution recommendations.
"""
from __future__ import annotations

import re
from itertools import combinations
from numbers import Real

import numpy as np
import pandas as pd

from quantai.portfolio._inputs import (
    admitted_prior_returns,
    aligned_weights,
    finite_returns,
    positive_integer,
    utc_timestamp,
)
from quantai.portfolio.covariance_stability import (
    covariance_diagnostics,
    covariance_estimates,
    scaled_certified_minimum_variance,
    scaled_covariance,
)
from quantai.portfolio.cvar import _validate, shrunk_covariance
from quantai.portfolio.robust_allocation import empirical_stress_reweight

DEFAULT_WINDOWS = (60, 120, 252)
_WEIGHT_TOL = 1e-8


def _window_grid(windows) -> tuple[int, ...]:
    if not isinstance(windows, (list, tuple)) or not 2 <= len(windows) <= 12:
        raise ValueError("declare 2 to 12 distinct increasing estimation windows")
    result = tuple(positive_integer(n, "estimation window", minimum=3) for n in windows)
    if result != tuple(sorted(set(result))) or result[-1] < 6:
        raise ValueError("windows must be distinct increasing, with at least six observations in longest")
    return result


def _bounded_number(value, name, *, lower, upper=None, strict=False):
    if (isinstance(value, (bool, np.bool_)) or not isinstance(value, Real)
            or not np.isfinite(value) or (value <= lower if strict else value < lower)
            or (upper is not None and value > upper)):
        raise ValueError(f"invalid {name}")
    return float(value)


def correlation_stress_matrix(
    covariance: pd.DataFrame, *, blend: float, volatility_multiplier: float = 1.,
) -> pd.DataFrame:
    """PSD blend toward perfect positive dependence with stipulated vol scale.

    C_stress = multiplier²[(1-blend) C + blend diag(sigma) 11' diag(sigma)].
    With multiplier=1 the original marginal variances are preserved. This
    is a scenario construction, not a claim that future correlations equal
    the stressed matrix.
    """
    blend = _bounded_number(blend, "correlation blend", lower=0., upper=1.)
    mult = _bounded_number(volatility_multiplier, "volatility multiplier", lower=1.)
    c, _, scale = scaled_covariance(covariance)
    diagonal = np.diag(c)
    if (diagonal < 0).any():
        raise ValueError("covariance marginal variances must be nonnegative")
    sigma = np.sqrt(diagonal)
    # Convex combination of PSD matrices, followed by a positive scalar.
    normal = (1.-blend)*c + blend*np.outer(sigma, sigma)
    with np.errstate(over="ignore", under="ignore"):
        stressed = (normal * scale) * mult * mult
    if not np.isfinite(stressed).all():
        raise ValueError("stress matrix exceeds numerical range")
    frame = pd.DataFrame(stressed, index=covariance.index, columns=covariance.columns)
    scaled_covariance(frame)
    return frame


def _annual_covariance(c: pd.DataFrame, frequency: int) -> pd.DataFrame:
    with np.errstate(over="ignore", under="ignore"):
        annual = c * frequency
    scaled_covariance(annual)
    return annual


def _risk(weights: pd.Series, covariance: pd.DataFrame) -> dict:
    normal, eigen, scale = scaled_covariance(covariance)
    w = aligned_weights(weights, covariance.index)
    if (w < 0).any():
        raise ValueError("risk sensitivity requires long-only full-investment weights")
    variance = float(w @ normal @ w)
    tolerance = 32*np.finfo(float).eps*float(eigen.max())*float(w @ w)
    if variance < -tolerance:
        raise ArithmeticError("PSD covariance produced negative portfolio risk")
    annual = max(variance, 0.)*scale
    if not np.isfinite(annual) or (variance > tolerance and annual == 0.):
        raise ValueError("portfolio variance is outside its numerical range")
    return {"annual_variance": float(annual), "annual_volatility": float(np.sqrt(annual))}


def _conditioning(covariance: pd.DataFrame) -> dict:
    normal, _, scale = scaled_covariance(covariance)
    d = covariance_diagnostics(pd.DataFrame(normal, index=covariance.index, columns=covariance.columns))
    for k in ("trace", "min_eigenvalue", "max_eigenvalue", "frobenius_norm"):
        d[k] *= scale
        if not np.isfinite(d[k]):
            raise ValueError("covariance diagnostic outside numerical range")
    return d


def _matrix_distance(a: pd.DataFrame, reference: pd.DataFrame) -> dict:
    if not a.index.equals(reference.index) or not a.columns.equals(reference.columns):
        raise ValueError("matrix difference requires identical asset labels")
    a0, _, a_scale = scaled_covariance(a)
    b0, _, b_scale = scaled_covariance(reference)
    scale = max(a_scale, b_scale)
    if not scale:
        return {"frobenius_distance": 0., "relative_frobenius_distance": None}
    x, y = a0*(a_scale/scale), b0*(b_scale/scale)
    norm = float(np.linalg.norm(y, "fro"))
    distance = float(np.linalg.norm(x-y, "fro"))
    absolute = distance * scale
    if not np.isfinite(absolute):
        raise ValueError("covariance distance outside numerical range")
    relative = distance/norm if norm else None
    if relative is not None and not np.isfinite(relative):
        raise ValueError("relative covariance distance outside numerical range")
    return {"frobenius_distance": float(absolute), "relative_frobenius_distance": relative}


def target_distance(left: pd.Series, right: pd.Series) -> dict:
    """Hypothetical target distance, not realized turnover or trade cost."""
    a = aligned_weights(left, left.index)
    b = aligned_weights(right, left.index)
    if (a < 0).any() or (b < 0).any():
        raise ValueError("target distance requires long-only full-investment weights")
    delta = np.abs(a-b)
    return {"half_l1_target_distance": float(delta.sum()/2),
            "max_name_weight_change": float(delta.max()),
            "weight_overlap": float(np.minimum(a,b).sum())}


def _target(c: pd.DataFrame, bounds) -> tuple[pd.Series, dict]:
    w, certificate = scaled_certified_minimum_variance(c, bounds=bounds)
    lo, hi = bounds
    a = aligned_weights(w, c.index)
    residual = max(float(lo-a.min()), float(a.max()-hi), 0.)
    if (a < 0).any() or residual > _WEIGHT_TOL:
        raise ValueError("sensitivity target fails declared long-only weight bounds")
    independently_evaluated = _risk(w, c)["annual_variance"]
    _, eigen, scale = scaled_covariance(c)
    roundoff = 64*np.finfo(float).eps*float(eigen.max())*scale
    if not np.isclose(independently_evaluated, certificate["variance"], rtol=1e-8, atol=roundoff):
        raise ArithmeticError("sensitivity target variance disagrees with certificate")
    return w, certificate


def covariance_window_review(
    training: pd.DataFrame, *, decision_at, expected_return_labels: pd.DatetimeIndex,
    return_observed_at: pd.Series, bounds: tuple[float, float], periods_per_year: int,
    base_currency: str, windows=DEFAULT_WINDOWS, correlation_blend: float = .5,
    volatility_multiplier: float = 1.25, stress_fraction: float = .2,
    eigenfloor_fraction: float = .01, reference_weights: pd.Series | None = None,
) -> dict:
    """Compare fixed horizon targets and evaluate a fixed reference across prior matrices.

    All window estimates end at the same label before decision. Every
    window is a nested trailing suffix of the same admitted longest prior
    sample; no horizon is selected by a realized performance criterion.
    The longest-window Ledoit-Wolf matrix is the common risk reference
    for the horizon targets. Stress/regime matrices are constructed only
    from that same longest training window.
    """
    horizons = _window_grid(windows)
    decision = utc_timestamp(decision_at, "decision")
    x, observed = admitted_prior_returns(
        training, decision_at=decision, expected_return_labels=expected_return_labels,
        return_observed_at=return_observed_at, min_rows=horizons[-1],
    )
    if len(x) != horizons[-1]:
        raise ValueError("training must be exactly the declared longest window")
    if not isinstance(base_currency, str) or not re.fullmatch(r"[A-Z]{3}", base_currency):
        raise ValueError("common return base currency must be explicitly declared")
    frequency = positive_integer(periods_per_year, "periods_per_year")
    lo, hi = _validate(.95, bounds, len(x.columns))
    if lo < 0:
        raise ValueError("sensitivity requires long-only bounds")
    box = (lo, hi)
    blend = _bounded_number(correlation_blend, "correlation blend", lower=0., upper=1.)
    mult = _bounded_number(volatility_multiplier, "volatility multiplier", lower=1.)
    fraction = _bounded_number(stress_fraction, "empirical stress fraction", lower=0., strict=True)
    if not fraction < 1:
        raise ValueError("empirical stress fraction must be less than one")
    floor = _bounded_number(eigenfloor_fraction, "eigenfloor fraction", lower=0., upper=1., strict=True)

    longest = _annual_covariance(shrunk_covariance(x), frequency)
    baseline_weights, baseline_certificate = _target(longest, box)
    fixed_reference = baseline_weights if reference_weights is None else pd.Series(
        aligned_weights(reference_weights, x.columns), index=x.columns, name="weight"
    )
    reference_risk = _risk(fixed_reference, longest)
    ref_array = aligned_weights(fixed_reference, x.columns)
    reference_violation = max(float(lo-ref_array.min()), float(ref_array.max()-hi), 0.)
    horizon_records = {}
    for length in horizons:
        win = x.iloc[-length:]
        c = longest if length == horizons[-1] else _annual_covariance(shrunk_covariance(win), frequency)
        w, cert = (baseline_weights, baseline_certificate) if length == horizons[-1] else _target(c, box)
        horizon_records[length] = {
            "training_start": win.index[0], "training_end": win.index[-1],
            "training_observations": length, "latest_return_observed_at": observed[-length:].max(),
            "annual_covariance": c, "conditioning": _conditioning(c),
            "target_weights": w, "certificate": cert,
            "target_risk_in_own_matrix": _risk(w, c),
            "target_risk_in_longest_reference_matrix": _risk(w, longest),
            "fixed_reference_risk_in_window_matrix": _risk(fixed_reference, c),
            "matrix_change_vs_longest": _matrix_distance(c, longest),
            "target_change_vs_longest": target_distance(w, baseline_weights),
        }
    pairs = []
    for i, j in combinations(horizons, 2):
        a, b = horizon_records[i], horizon_records[j]
        pairs.append({"window_a": i, "window_b": j,
                      **target_distance(a["target_weights"], b["target_weights"]),
                      "common_matrix_volatility_b_minus_a":
                          b["target_risk_in_longest_reference_matrix"]["annual_volatility"]
                          - a["target_risk_in_longest_reference_matrix"]["annual_volatility"]})

    # Reuse the already implemented four covariance estimators. The
    # baseline is exactly the longest-window Ledoit-Wolf estimate.
    estimates = covariance_estimates(x, floor_fraction=floor)
    matrices = {k: _annual_covariance(v, frequency) for k,v in estimates.items()}
    matrices["ledoit_wolf"] = longest
    half = len(x)//2
    early, late = x.iloc[:half], x.iloc[-half:]
    matrices["early_half_ledoit_wolf"] = _annual_covariance(shrunk_covariance(early), frequency)
    matrices["late_half_ledoit_wolf"] = _annual_covariance(shrunk_covariance(late), frequency)
    tail = empirical_stress_reweight(x, stress_fraction=fraction)
    matrices["prior_tail_reweighted_ledoit_wolf"] = _annual_covariance(shrunk_covariance(tail), frequency)
    matrices["stipulated_correlation_blend"] = correlation_stress_matrix(longest, blend=blend)
    matrices["stipulated_joint_vol_correlation"] = correlation_stress_matrix(
        longest, blend=blend, volatility_multiplier=mult,
    )
    scenario_records = {}
    for name, c in matrices.items():
        fixed = _risk(fixed_reference, c)
        multiple = (fixed["annual_volatility"] / reference_risk["annual_volatility"]
                    if reference_risk["annual_volatility"] > 0 else None)
        if multiple is not None and not np.isfinite(multiple):
            raise ValueError("relative volatility outside numerical range")
        entry = {
            "annual_covariance": c, "conditioning": _conditioning(c),
            "fixed_reference_risk": fixed, "matrix_change_vs_reference": _matrix_distance(c, longest),
            "reference_volatility_change": fixed["annual_volatility"] - reference_risk["annual_volatility"],
            "reference_volatility_multiple": multiple,
        }
        try:
            w, cert = (baseline_weights, baseline_certificate) if name == "ledoit_wolf" else _target(c, box)
        except (ValueError, ArithmeticError) as exc:
            entry.update(diagnostic_target_status="withheld_solver_or_numerical_failure",
                         diagnostic_target_weights=None, reason=str(exc))
        else:
            entry.update(
                diagnostic_target_status="feasible_hypothetical_target", diagnostic_target_weights=w,
                diagnostic_certificate=cert, diagnostic_target_risk_in_own_matrix=_risk(w, c),
                diagnostic_target_risk_in_reference_matrix=_risk(w, longest),
                diagnostic_target_change_vs_lw=target_distance(w, baseline_weights),
            )
        scenario_records[name] = entry
    return {
        "scope": "prior_only_covariance_and_weight_sensitivity_not_realized_performance",
        "decision_at": decision, "training_start": x.index[0], "training_end": x.index[-1],
        "training_observations": len(x), "latest_return_observed_at": observed.max(),
        "base_currency": base_currency, "periods_per_year": frequency, "bounds": box,
        "windows": horizons, "window_records": horizon_records, "window_pairwise": pairs,
        "reference_weights": fixed_reference, "reference_kind": ("longest_lw_min_variance"
                                                                  if reference_weights is None else "supplied_reference"),
        "reference_box_feasible": reference_violation <= _WEIGHT_TOL,
        "reference_box_violation": reference_violation, "reference_risk": reference_risk,
        "scenario_assumptions": {
            "eigenfloor_fraction_of_mean_sample_eigenvalue": floor,
            "half_sample_observations_each": half,
            "early_start": early.index[0], "early_end": early.index[-1],
            "late_start": late.index[0], "late_end": late.index[-1],
            "omitted_middle_observations": len(x)-2*half,
            "prior_tail_stress_fraction": fraction, "tail_reweighted_rows": len(tail),
            "duplicated_prior_rows_not_new_observations": len(tail)-len(x),
            "stipulated_correlation_blend": blend, "stipulated_volatility_multiplier": mult,
        },
        "regime_and_stress_records": scenario_records,
        "early_late_matrix_change": _matrix_distance(matrices["late_half_ledoit_wolf"],
                                                     matrices["early_half_ledoit_wolf"]),
    }


def rolling_covariance_reviews(
    returns: pd.DataFrame, *, return_observed_at: pd.Series,
    expected_return_labels: pd.DatetimeIndex, bounds: tuple[float,float], periods_per_year: int,
    base_currency: str, evaluation_start, rebalance_every: int, windows=DEFAULT_WINDOWS, **scenario_kwargs,
) -> list[dict]:
    """Generate an explicitly fixed common-decision comparison grid.

    The return on the decision label and any later observation is not
    used by that review. No future realized performance is calculated.
    """
    horizons = _window_grid(windows)
    x = finite_returns(returns, min_rows=horizons[-1]+1)
    if not isinstance(x.index, pd.DatetimeIndex) or str(x.index.tz) != "UTC":
        raise ValueError("returns require ordered UTC observation starts")
    if not isinstance(expected_return_labels, pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("return labels must match the declared complete observation calendar")
    if not isinstance(return_observed_at, pd.Series) or not return_observed_at.index.equals(x.index):
        raise ValueError("all return observation clocks must align exactly")
    start = utc_timestamp(evaluation_start, "evaluation_start")
    if start not in x.index or x.index.get_loc(start) < horizons[-1]:
        raise ValueError("evaluation start requires the longest complete prior lookback")
    cadence = positive_integer(rebalance_every, "rebalance_every")
    records = []
    for i in range(x.index.get_loc(start), len(x), cadence):
        prior = slice(i-horizons[-1], i)
        records.append(covariance_window_review(
            x.iloc[prior], decision_at=x.index[i], expected_return_labels=expected_return_labels[prior],
            return_observed_at=return_observed_at.iloc[prior], bounds=bounds,
            windows=horizons, periods_per_year=periods_per_year, base_currency=base_currency, **scenario_kwargs,
        ))
    return records
