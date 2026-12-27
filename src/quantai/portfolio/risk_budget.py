"""Model-only review of explicit investor risk-share targets.

Financial risk shares are Euler contributions to portfolio volatility,
equivalently component variance divided by total variance. They are signed:
a long-only asset can reduce portfolio risk. A declared risk budget is not
a capital allocation, a guarantee of future risk, or an actual mandate.
"""
from __future__ import annotations

import re

import cvxpy as cp
import numpy as np
import pandas as pd

from quantai.portfolio._inputs import (
    admitted_prior_returns,
    aligned_weights,
    finite_returns,
    positive_integer,
    utc_timestamp,
)
from quantai.portfolio.allocation import AllocationPlan
from quantai.portfolio.covariance_stability import _matrix, certified_minimum_variance, variance_decomposition
from quantai.portfolio.cvar import _project_to_bounds, _validate, shrunk_covariance
from quantai.portfolio.hrp import hrp_weights

_WEIGHT_TOL = 1e-8
_RISK_SHARE_TOL = 1e-7
_KKT_TOL = 2e-6
_PD_RELATIVE_FLOOR = 1e-8
_METHODS = ("equal_weight", "hrp_box_projection", "minimum_variance", "positive_risk_budget")


def _scaled_covariance(covariance: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, float]:
    """Analyze the PSD shape without an absolute covariance jitter or floor."""
    if (not isinstance(covariance, pd.DataFrame) or not len(covariance)
            or not covariance.index.is_unique or not covariance.columns.is_unique
            or not covariance.index.equals(covariance.columns)):
        raise ValueError("covariance requires identical ordered unique asset labels")
    if np.iscomplexobj(covariance.to_numpy()):
        raise ValueError("covariance must be real")
    raw = covariance.to_numpy(dtype=float)
    if not np.isfinite(raw).all():
        raise ValueError("covariance must be finite")
    scale = float(np.abs(raw).max())
    normal = raw / scale if scale else raw
    if not np.allclose(normal, normal.T, rtol=1e-10, atol=1e-12):
        raise ValueError("covariance must be symmetric relative to its scale")
    normalized = pd.DataFrame(normal, index=covariance.index, columns=covariance.columns)
    matrix, eigen, _ = _matrix(normalized)
    return matrix, eigen, scale


def _weights_and_budget(weights, budget, assets):
    if len(assets) == 0:
        raise ValueError("risk budget requires at least one asset")
    for series in (weights, budget):
        if isinstance(series, pd.Series) and any(isinstance(v, (bool, np.bool_, complex, np.complexfloating))
                                                for v in series):
            raise ValueError("weights and risk-budget shares must be real numeric fractions")
    w = aligned_weights(weights, assets)
    b = aligned_weights(budget, assets)
    if (w < 0).any() or (b < 0).any():
        raise ValueError("long-only weights and nonnegative target risk shares required")
    return w, b


def risk_budget_diagnostics(
    weights: pd.Series, covariance: pd.DataFrame, budget: pd.Series,
) -> dict:
    """Euler risk contributions, explicit requested shares and deviations.

    Covariance units are squared return fractions per declared period.
    Marginal variance is the unconstrained derivative 2*Cw, whereas the
    degree-one volatility gradient is Cw/sigma. Neither is a feasible
    trade or a causal forecast of the effect of buying an asset.
    """
    c, eigen, scale = _scaled_covariance(covariance)
    assets = covariance.index
    w, b = _weights_and_budget(weights, budget, assets)
    normalized = pd.DataFrame(c, index=assets, columns=assets)
    decomposition = variance_decomposition(pd.Series(w, index=assets), normalized)
    v = float(decomposition["variance"])
    m = c @ w
    component = w * m
    # Absolute zero and a cancellation-scale null direction cannot define
    # relative contributions. No artificial variance floor is substituted.
    numerical_zero = 32 * np.finfo(float).eps * float(eigen.max()) * float(w @ w)
    if v < -numerical_zero:
        raise ArithmeticError("PSD covariance produced negative portfolio variance")
    variance = max(v, 0.) * scale
    if not np.isfinite(variance):
        raise ValueError("portfolio variance is outside the numerical range")
    if v > numerical_zero and variance == 0.:
        raise ValueError("positive portfolio variance underflows its represented units")
    result = pd.DataFrame({
        "capital_weight": w,
        "target_risk_share": b,
        "marginal_variance": (2 * m) * scale,
        "component_variance": component * scale,
        "marginal_volatility": np.nan,
        "component_volatility": np.nan,
        "actual_risk_share": np.nan,
        "budget_deviation_share": np.nan,
    }, index=assets)
    volatility = np.sqrt(variance)
    if not np.isfinite(result[["marginal_variance", "component_variance"]].to_numpy()).all():
        raise ValueError("marginal or component variance is outside the numerical range")
    if v <= numerical_zero:
        return {
            "assets": result, "variance": variance, "volatility": float(volatility),
            "budget_status": "undefined_zero_or_numerically_null_risk",
            "max_abs_budget_deviation": None, "l1_budget_deviation": None,
            "negative_risk_share_count": None, "budget_matched": None,
            "variance_reconciliation_error": float(abs(component.sum() - v) * scale),
            "volatility_reconciliation_error": None, "share_reconciliation_error": None,
        }
    marginal_vol = np.sqrt(scale) * m / np.sqrt(v)
    shares = component / v
    rc_vol = w * marginal_vol
    deviation = shares - b
    result["marginal_volatility"] = marginal_vol
    result["component_volatility"] = rc_vol
    result["actual_risk_share"] = shares
    result["budget_deviation_share"] = deviation
    if not np.isfinite(result.to_numpy()).all():
        raise ValueError("risk attribution is outside the numerical range")
    independent = np.array([decomposition["asset_variance_shares"][asset] for asset in assets])
    share_error = abs(float(shares.sum()) - 1)
    var_error = abs(float(component.sum()) - v) * scale
    vol_error = abs(float(rc_vol.sum()) - volatility)
    if (not np.allclose(independent, shares, atol=1e-9, rtol=1e-9)
            or share_error > 1e-8 or vol_error > 1e-9 * volatility):
        raise ArithmeticError("risk share or Euler volatility decomposition does not reconcile")
    maximum = float(np.abs(deviation).max())
    return {
        "assets": result, "variance": variance, "volatility": float(volatility),
        "budget_status": "deviations_computed",
        "max_abs_budget_deviation": maximum, "l1_budget_deviation": float(np.abs(deviation).sum()),
        "negative_risk_share_count": int((shares < 0).sum()),
        "budget_matched": maximum <= _RISK_SHARE_TOL,
        "variance_reconciliation_error": float(var_error),
        "volatility_reconciliation_error": float(vol_error),
        "share_reconciliation_error": share_error,
    }


def _log_objective(x: np.ndarray, c: np.ndarray, b: np.ndarray) -> float:
    return float(.5 * x @ c @ x - b @ np.log(x))


def _unbounded_log_solution(c: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, dict]:
    """Damped Newton on the strictly convex positive-domain log objective."""
    x = np.sqrt(b / np.diag(c))
    for iteration in range(150):
        product = c @ x
        residual = float(np.abs(x * product - b).max())
        if residual <= 1e-10:
            return x, {"newton_iterations": iteration, "unbounded_euler_residual": residual}
        gradient = product - b / x
        hessian = c + np.diag(b / x**2)
        try:
            delta = np.linalg.solve(hessian, -gradient)
        except np.linalg.LinAlgError as exc:
            raise ValueError("risk-budget Newton direction is singular") from exc
        objective = _log_objective(x, c, b)
        directional = float(gradient @ delta)
        if not np.isfinite(delta).all() or directional >= 0:
            break
        step = 1.
        for _ in range(80):
            candidate = x + step * delta
            if (candidate > 0).all():
                value = _log_objective(candidate, c, b)
                candidate_residual = float(np.abs(candidate * (c @ candidate) - b).max())
                roundoff = 16 * np.finfo(float).eps * max(1., abs(objective))
                # Near the minimum a genuine residual improvement can be
                # below objective floating-point resolution. Accept only
                # a smaller Euler residual within that numerical roundoff.
                if (value <= objective + 1e-4 * step * directional
                        or (value <= objective + roundoff and candidate_residual < residual)):
                    x = candidate
                    break
            step *= .5
        else:
            break
    raise ValueError("positive risk-budget Newton solve did not reconcile; no target emitted")


def _bounded_log_solution(c: np.ndarray, b: np.ndarray, lo: float, hi: float) -> tuple[np.ndarray, dict]:
    """Convex homogeneous box constraints on unnormalized risk-budget units.

    Minimize the same log objective subject to lo*sum(x)<=x<=hi*sum(x).
    It is not a least-squares minimization of risk-share deviations.
    """
    n = len(b)
    x = cp.Variable(n, pos=True)
    total = cp.sum(x)
    lower, upper = lo * total - x <= 0, x - hi * total <= 0
    problem = cp.Problem(cp.Minimize(.5 * cp.quad_form(x, cp.psd_wrap(c)) - b @ cp.log(x)),
                         [lower, upper])
    try:
        problem.solve(solver=cp.CLARABEL, tol_gap_abs=1e-10, tol_feas=1e-10, tol_gap_rel=1e-10)
    except cp.error.SolverError as exc:
        raise ValueError("bounded log risk-budget solver failed; no target emitted") from exc
    if problem.status != cp.OPTIMAL or x.value is None or not np.isfinite(problem.value):
        raise ValueError(f"bounded log risk-budget solver not optimal: {problem.status}")
    raw = np.asarray(x.value, dtype=float).reshape(-1)
    if not np.isfinite(raw).all() or (raw <= 0).any():
        raise ValueError("bounded log solver did not return positive finite units")
    lam = np.asarray(lower.dual_value, dtype=float).reshape(-1)
    mu = np.asarray(upper.dual_value, dtype=float).reshape(-1)
    if (lam.shape != (n,) or mu.shape != (n,) or not np.isfinite(np.r_[lam, mu]).all()
            or min(lam.min(), mu.min()) < -_KKT_TOL):
        raise ValueError("bounded log solver returned invalid constraint multipliers")
    s = float(raw.sum())
    g = c @ raw - b / raw
    stationarity = g + lo * lam.sum() - lam + mu - hi * mu.sum()
    stationarity_scale = max(1., float(np.abs(g).max()), float(np.abs(lam).max()), float(np.abs(mu).max()))
    stat = float(np.abs(stationarity).max() / stationarity_scale)
    complementarity = max(float(np.abs(lam * (lo*s - raw)).max()),
                          float(np.abs(mu * (raw - hi*s)).max()))
    radial = abs(float(raw @ c @ raw) - float(b.sum()))
    objective_error = abs(_log_objective(raw, c, b) - float(problem.value))
    if max(stat, complementarity, radial, objective_error) > _KKT_TOL:
        raise ValueError("bounded log risk-budget candidate failed independent KKT/objective checks")
    return raw, {"normalized_stationarity_residual": stat, "complementarity_residual": complementarity,
                 "radial_residual": radial, "objective_reconciliation_error": objective_error}


def positive_risk_budget_weights(
    covariance: pd.DataFrame, budget: pd.Series, *, bounds=(0., 1.),
) -> tuple[pd.Series, dict]:
    """Positive-budget risk parity or a clearly labeled bounded log candidate.

    The SPD case has a unique exact normalized risk-budget allocation:
    x_i(Cx)_i=b_i for the strictly convex positive-domain log optimum.
    If the unique exact solution violates a box constraint, no exact
    mathematical solution is inside that box. The numerical outside-box
    check is not a formal infeasibility certificate. The bounded convex log
    candidate is a feasible alternative, not a claim of exact or nearest share matching.
    Singular/ill-conditioned covariance or zero requested shares leave this
    solver unavailable; descriptive attribution still supports those cases.
    """
    c, eig, scale = _scaled_covariance(covariance)
    assets = covariance.index
    _, b = _weights_and_budget(pd.Series(np.full(len(assets), 1./len(assets)), index=assets), budget, assets)
    if (b <= 0).any():
        raise ValueError("positive risk-budget solver requires strictly positive target shares")
    if not scale or eig[-1] <= 0 or eig[0] <= _PD_RELATIVE_FLOOR * eig[-1]:
        raise ValueError("positive risk-budget solver requires numerically well-conditioned positive definite covariance")
    lo, hi = _validate(.95, bounds, len(assets))
    if lo < 0:
        raise ValueError("long-only risk-budget solver requires nonnegative bounds")
    c = c / eig[-1]
    raw, check = _unbounded_log_solution(c, b)
    exact = raw / raw.sum()
    box_violation = max(float(lo - exact.min()), float(exact.max() - hi), 0.)
    if box_violation <= _WEIGHT_TOL:
        target = exact
        status = "exact_budget_in_box"
    elif (abs(lo * len(b) - 1.) <= 1e-12 or abs(hi * len(b) - 1.) <= 1e-12):
        target = np.full(len(b), 1. / len(b))
        status = "unique_box_target_budget_not_exact"
    else:
        bounded, certificate = _bounded_log_solution(c, b, lo, hi)
        target = bounded / bounded.sum()
        check.update(certificate)
        status = "bounded_log_candidate_not_exact_budget"
    residual = max(abs(float(target.sum()) - 1.), float(lo - target.min()), float(target.max() - hi), 0.)
    if residual > _WEIGHT_TOL or (target < 0).any():
        raise ValueError("risk-budget allocation violates the declared weight box")
    weights = pd.Series(target, index=assets, name="weight")
    diagnostic = risk_budget_diagnostics(weights, covariance, budget)
    if diagnostic["budget_matched"] is None:
        raise ValueError("positive risk-budget target has undefined risk shares")
    if status == "exact_budget_in_box" and not diagnostic["budget_matched"]:
        raise ValueError("unconstrained risk-budget target failed independent share reconciliation")
    # A bounded target may happen to match within numerical reporting tolerance,
    # even though the unconstrained exact target is outside the weight box.
    return weights, {
        "status": status, "box_residual": residual, "unbounded_box_violation": box_violation,
        "unbounded_exact_weights": pd.Series(exact, index=assets).to_dict(),
        "budget_matched_within_tolerance": diagnostic["budget_matched"],
        "max_abs_budget_deviation": diagnostic["max_abs_budget_deviation"],
        "share_tolerance": _RISK_SHARE_TOL, **check,
    }


def risk_budget_review(
    training: pd.DataFrame, budget: pd.Series, *, decision_at,
    expected_return_labels: pd.DatetimeIndex, return_observed_at: pd.Series,
    bounds: tuple[float, float], periods_per_year: int, base_currency: str,
    reference_weights: pd.Series | None = None,
) -> dict:
    """Compare fixed alternatives against the same prior-only shrinkage covariance.

    Inputs must be common-currency total returns; frequency and as-observed
    claims are supplied and not independently authenticated. No future
    performance or actual holdings/mandate is inferred.
    """
    decision = utc_timestamp(decision_at, "decision")
    train, observed = admitted_prior_returns(
        training, decision_at=decision, expected_return_labels=expected_return_labels,
        return_observed_at=return_observed_at,
    )
    if not isinstance(base_currency, str) or not re.fullmatch(r"[A-Z]{3}", base_currency):
        raise ValueError("common return base currency must be explicitly declared")
    frequency = positive_integer(periods_per_year, "periods_per_year")
    lo, hi = _validate(.95, bounds, len(train.columns))
    if lo < 0:
        raise ValueError("long-only risk-budget review requires nonnegative bounds")
    # Verify explicit budget even if a particular optional optimizer is unavailable.
    equal = pd.Series(np.full(len(train.columns), 1. / len(train.columns)), index=train.columns)
    _weights_and_budget(equal, budget, train.columns)
    covariance = shrunk_covariance(train) * frequency
    results = {}

    def add(name, w, method_receipt=None, *, reference=False):
        arr = aligned_weights(w, train.columns)
        violation = max(float(lo - arr.min()), float(arr.max() - hi), 0.)
        if not reference and violation > _WEIGHT_TOL:
            raise ValueError(f"{name} alternative violates declared box")
        result = risk_budget_diagnostics(pd.Series(arr, index=train.columns), covariance, budget)
        results[name] = {
            "weights": pd.Series(arr, index=train.columns, name="weight"),
            "feasible_box": violation <= _WEIGHT_TOL, "max_box_violation": violation,
            "status": "reference_only" if reference else "feasible_hypothetical_target",
            "method_receipt": method_receipt, **result,
        }

    if reference_weights is not None:
        add("supplied_reference", reference_weights, reference=True)
    add("equal_weight", equal)
    if (train.std(ddof=1) > 0.).all():
        # This projection is a fixed heuristic, not a constrained HRP optimum.
        h = hrp_weights(train)
        add("hrp_box_projection", pd.Series(_project_to_bounds(h.to_numpy(), lo, hi), index=train.columns),
            {"scope": "ordinary HRP projected onto declared box"})
    else:
        results["hrp_box_projection"] = {"status": "withheld_zero_sample_volatility", "weights": None}
    # Existing supporting-plane certificate, using normalized C to avoid an
    # absolute variance floor for small, but nonzero modeled covariances.
    normal, _, scale = _scaled_covariance(covariance)
    normalized = pd.DataFrame(normal, index=train.columns, columns=train.columns)
    try:
        m, cert = certified_minimum_variance(normalized, bounds=(lo, hi))
    except (ValueError, ArithmeticError) as exc:
        results["minimum_variance"] = {"status": "withheld", "reason": str(exc), "weights": None}
    else:
        for key in ("variance", "supporting_plane_lower_bound", "absolute_gap", "scale_mean_eigenvalue"):
            if key in cert:
                cert[key] *= scale
        cert["covariance_scale"] = scale
        add("minimum_variance", m, cert)
    try:
        w, cert = positive_risk_budget_weights(covariance, budget, bounds=(lo, hi))
    except ValueError as exc:
        results["positive_risk_budget"] = {"status": "withheld", "reason": str(exc), "weights": None}
    else:
        add("positive_risk_budget", w, cert)
    return {
        "decision_at": decision, "train_start": train.index[0], "train_end": train.index[-1],
        "train_observations": len(train), "latest_return_observed_at": observed.max(),
        "base_currency": base_currency, "periods_per_year": frequency,
        "annual_covariance": covariance, "bounds": (lo, hi),
        "budget": budget.reindex(train.columns).copy(),
        "alternatives": results, "share_tolerance": _RISK_SHARE_TOL,
        "scope": "hypothetical_prior_only_risk_attribution_and_target_comparison",
    }


def risk_budget_plan(
    returns: pd.DataFrame, budget: pd.Series, *, return_observed_at: pd.Series,
    expected_return_labels: pd.DatetimeIndex, bounds: tuple[float, float],
    periods_per_year: int, base_currency: str, lookback: int,
    rebalance_every: int, evaluation_start, method: str,
) -> AllocationPlan:
    """Freeze one named method, budget and window; never pick from OOS results."""
    x = finite_returns(returns, min_rows=4)
    if not isinstance(x.index, pd.DatetimeIndex) or str(x.index.tz) != "UTC":
        raise ValueError("returns require ordered UTC observation starts")
    if not isinstance(expected_return_labels, pd.DatetimeIndex) or not x.index.equals(expected_return_labels):
        raise ValueError("return labels must match the declared complete observation calendar")
    if not isinstance(return_observed_at, pd.Series) or not return_observed_at.index.equals(x.index):
        raise ValueError("all return observation clocks must align exactly")
    if method not in _METHODS:
        raise ValueError("unknown fixed risk-budget method")
    if (x.to_numpy() < -1).any():
        raise ValueError("simple returns cannot be below -100%")
    lookback = positive_integer(lookback, "lookback", minimum=3)
    cadence = positive_integer(rebalance_every, "rebalance_every")
    start = utc_timestamp(evaluation_start, "evaluation_start")
    if start not in x.index or x.index.get_loc(start) < lookback:
        raise ValueError("evaluation start requires a complete prior lookback")
    positions = range(x.index.get_loc(start), len(x), cadence)
    targets, audits = [], []
    for i in positions:
        train = x.iloc[i-lookback:i]
        review = risk_budget_review(
            train, budget, decision_at=x.index[i], expected_return_labels=expected_return_labels[i-lookback:i],
            return_observed_at=return_observed_at.iloc[i-lookback:i], bounds=bounds,
            periods_per_year=periods_per_year, base_currency=base_currency,
        )
        chosen = review["alternatives"][method]
        if chosen["weights"] is None:
            raise ValueError(f"fixed method unavailable at {x.index[i]}; no fallback or alternative selection")
        targets.append(chosen["weights"].rename(x.index[i]))
        audits.append({
            "train_start": review["train_start"], "train_end": review["train_end"],
            "train_observations": review["train_observations"],
            "latest_return_observed_at": review["latest_return_observed_at"],
            "base_currency": base_currency, "periods_per_year": periods_per_year,
            "forecast_variance": chosen["variance"] / periods_per_year,
            "forecast_annual_variance": chosen["variance"],
            "max_abs_budget_deviation": chosen["max_abs_budget_deviation"],
            "budget_matched": chosen["budget_matched"], "budget": review["budget"].to_dict(),
            "asset_risk": chosen["assets"].astype(object).where(chosen["assets"].notna(), None).to_dict(orient="index"),
            "method_receipt": chosen["method_receipt"],
        })
    t = pd.DataFrame(targets)
    t.index.name = "execution"
    return AllocationPlan(t, pd.DataFrame(audits, index=t.index), start,
                          f"risk_budget:{method}", lookback, cadence, bounds)
