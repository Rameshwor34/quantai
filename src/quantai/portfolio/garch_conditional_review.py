"""Fixed generated native-observation GARCH and tail comparators (Q205).

Not a market forecast or investment strategy. Public synthetic input bytes
are pinned, and the chronological partitions are fixed without later tuning.
"""

from __future__ import annotations

import hashlib
import json
import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from quantai.portfolio.forecast import coverage_diagnostics, forecast_diagnostics
from quantai.portfolio.tail_benchmarks import joint_var_es_score, tail_model_forecasts
from quantai.research.cross_market_transfer import PINS, _admit_panel

WARMUP = 60
FIT_END = 300
WINDOW = 120
ALPHA = 0.95
DECAY = 0.94
# Integer basis-point coefficients prevent spurious nonstationarity from
# floating point sums; all 14 stationary alternatives plus constant target.
GRID = ((0, 0),) + tuple(
    (a, b) for a in (200, 500, 1000, 2000) for b in (6000, 7500, 8500, 9000, 9500) if a + b < 10000
)
MODELS = ("historical", "ewma_normal", "garch_normal")


def _variance(values):
    v = math.fsum(float(x) ** 2 for x in values) / len(values)
    if not math.isfinite(v) or v <= 0:
        raise ValueError("strictly positive finite prior second moment required")
    return v


def _step(previous_variance, previous_return, a, b, omega):
    value = omega + a * previous_return**2 + b * previous_variance
    if not math.isfinite(value) or value <= 0:
        raise ValueError("positive finite conditional variance required, no clipping")
    return value


def _qlike(v, r):
    if not math.isfinite(v) or v <= 0:
        raise ValueError("positive finite second moment required")
    value = math.log(v) + r * r / v
    if not math.isfinite(value):
        raise ValueError("nonfinite Gaussian quasi-likelihood score")
    return value


def _fit(values):
    # The target is based only on warmup, not the fit or evaluation labels.
    if len(values) != FIT_END or not np.isfinite(values).all():
        raise ValueError("fixed complete prior fit prefix required")
    target = _variance(values[:WARMUP])
    trials = []
    for a_bp, b_bp in GRID:
        a, b = a_bp / 10000, b_bp / 10000
        omega = (10000 - a_bp - b_bp) / 10000 * target
        h = target  # initial forecast at first fit label, before consuming it
        losses = []
        for r in values[WARMUP:]:
            losses.append(_qlike(h, float(r)))
            h = _step(h, float(r), a, b, omega)
        trials.append(
            {
                "alpha_bp": a_bp,
                "beta_bp": b_bp,
                "omega": omega,
                "prior_variance_target": target,
                "fit_score_count": len(losses),
                "mean_fit_qlike": math.fsum(losses) / len(losses),
                "first_later_variance_after_last_fit_observation": h,
            }
        )
    # Objective values on every candidate remain visible. Tie within actual
    # floating equality uses the explicit integer-grid order.
    best = min(range(len(trials)), key=lambda i: (trials[i]["mean_fit_qlike"], i))
    return trials, best


def _garch_path(values, fit):
    h = fit["first_later_variance_after_last_fit_observation"]
    a, b = fit["alpha_bp"] / 10000, fit["beta_bp"] / 10000
    omega = fit["omega"]
    predicted = []
    for r in values:
        predicted.append(h)
        h = _step(h, float(r), a, b, omega)
    return predicted


def _model_scores(frame, moments):
    r = -frame["loss"].to_numpy()
    if len(r) != len(moments) or any(not math.isfinite(v) or v <= 0 for v in moments):
        raise ValueError("positive same-support moment forecasts required")
    losses = [_qlike(v, float(y)) for v, y in zip(moments, r, strict=True)]
    coverage = coverage_diagnostics(frame, alpha=ALPHA)
    coverage["nominal_expected_exceedance_count"] = coverage.pop("expected_iid_hits")
    diagnostics = forecast_diagnostics(frame, alpha=ALPHA)
    fz = None if (frame["es"] <= 0).any() else joint_var_es_score(frame, alpha=ALPHA).to_numpy()
    errors = [v - float(y) ** 2 for v, y in zip(moments, r, strict=True)]
    standardized = [float(y) / math.sqrt(v) for y, v in zip(r, moments, strict=True)]
    sq = np.square(standardized)
    # Conditional descriptive association, not independent residual testing.
    lag = (
        None
        if len(sq) < 3 or np.std(sq[:-1]) == 0 or np.std(sq[1:]) == 0
        else float(np.corrcoef(sq[:-1], sq[1:])[0, 1])
    )
    if lag is not None and not math.isfinite(lag):
        lag = None
    longest, run = 0, 0
    rows = []
    for i, (label, row) in enumerate(frame.iterrows()):
        error = float(row["loss"] - row["var"])
        pinball = ALPHA * error if error >= 0 else (ALPHA - 1) * error
        es_residual = float(row["es"] - row["var"]) - max(error, 0) / (1 - ALPHA)
        run = run + 1 if error > 0 else 0
        longest = max(longest, run)
        rows.append(
            {
                "target_end": label.isoformat(),
                "prior_observation_end": row["train_end"].isoformat(),
                "loss": float(row["loss"]),
                "var": float(row["var"]),
                "es": float(row["es"]),
                "conditional_second_moment": float(moments[i]),
                "squared_realized_return": float(r[i]) ** 2,
                "qlike": losses[i],
                "pinball": pinball,
                "es_identification_residual": es_residual,
                "standardized_return": standardized[i],
                "joint_fz0": None if fz is None else float(fz[i]),
            }
        )
    if not math.isclose(
        math.fsum(x["pinball"] for x in rows) / len(rows),
        diagnostics["mean_pinball"],
        rel_tol=1e-12,
        abs_tol=1e-15,
    ):
        raise ArithmeticError("native pinball score mismatch")
    return {
        "coverage": coverage,
        "longest_consecutive_strict_hit_run": longest,
        "mean_standardized_return": math.fsum(standardized) / len(standardized),
        "mean_standardized_squared_return": math.fsum(float(x) for x in sq) / len(sq),
        "descriptive_lag_one_squared_standardized_correlation": lag,
        "tail_diagnostics": diagnostics,
        "mean_qlike": math.fsum(losses) / len(losses),
        "mean_second_moment": math.fsum(moments) / len(moments),
        "mean_squared_realized_return": math.fsum(float(x) ** 2 for x in r) / len(r),
        "second_moment_mae": math.fsum(abs(x) for x in errors) / len(errors),
        "second_moment_rmse": math.sqrt(math.fsum(x * x for x in errors) / len(errors)),
        "mean_joint_fz0": None if fz is None else float(fz.mean()),
        "joint_fz0_scope": "withheld_entire_cohort_nonpositive_es"
        if fz is None
        else "conditional_same_support",
        "nominal_tail_support_warning": WINDOW * (1 - ALPHA) < 5 or len(r) * (1 - ALPHA) < 5,
        "rows": rows,
    }


def _paired(first, second):
    aa, bb = first["rows"], second["rows"]
    if len(aa) != len(bb) or any(
        (a["target_end"], a["loss"]) != (b["target_end"], b["loss"]) for a, b in zip(aa, bb, strict=True)
    ):
        raise ValueError("paired comparison must use identical labels and losses")
    out = {}
    for key in ("qlike", "pinball", "joint_fz0"):
        if any(a[key] is None or b[key] is None for a, b in zip(aa, bb, strict=True)):
            out[key] = None
            continue
        diff = [a[key] - b[key] for a, b in zip(aa, bb, strict=True)]
        out[key] = {
            "mean_first_minus_second": math.fsum(diff) / len(diff),
            "first_lower": sum(x < 0 for x in diff),
            "first_higher": sum(x > 0 for x in diff),
            "ties": sum(x == 0 for x in diff),
            "count": len(diff),
        }
    return out


def review_series(series):
    """One ordered complete generated return series; fixed partitions by index."""
    if not isinstance(series, pd.Series) or not isinstance(series.index, pd.DatetimeIndex):
        raise ValueError("explicit UTC observation labels required")
    if (
        str(series.index.tz) != "UTC"
        or not series.index.is_unique
        or not series.index.is_monotonic_increasing
        or series.index.hasnans
        or not FIT_END < len(series) <= 2000
    ):
        raise ValueError("unique ordered complete fixed chronological support required")
    if not pd.api.types.is_numeric_dtype(series.dtype) or pd.api.types.is_bool_dtype(series.dtype):
        raise ValueError("numeric return observations required")
    values = series.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -1).any():
        raise ValueError("finite positive-wealth return support required")
    trials, selected = _fit(values[:FIT_END])
    best = trials[selected]
    evaluation = series.index[FIT_END:]
    native_frames = {
        m: tail_model_forecasts(series, window=WINDOW, alpha=ALPHA, method=m, decay=DECAY)
        .loc[evaluation]
        .copy()
        for m in MODELS[:2]
    }
    train = [values[i - WINDOW : i] for i in range(FIT_END, len(values))]
    w = [DECAY**k for k in range(WINDOW - 1, -1, -1)]
    w = [z / math.fsum(w) for z in w]
    moments = {
        "historical": [_variance(x) for x in train],
        "ewma_normal": [math.fsum(float(y) ** 2 * z for y, z in zip(x, w, strict=True)) for x in train],
        "garch_normal": _garch_path(values[FIT_END:], best),
    }
    sigma = np.sqrt(moments["garch_normal"])
    quantile = float(norm.ppf(ALPHA))
    # Gaussian distributional proxy, not actual bounded simple-return law.
    garch = pd.DataFrame(
        {
            "train_end": series.index[FIT_END - 1 : -1],
            "var": quantile * sigma,
            "es": float(norm.pdf(quantile)) / (1 - ALPHA) * sigma,
            "loss": -values[FIT_END:],
        },
        index=evaluation,
    )
    garch.attrs.update(alpha=ALPHA, horizon_observations=1, method="garch_normal")
    native_frames["garch_normal"] = garch
    # Verify all comparator frames use each same next observation and
    # identical causal prior boundary; ensure EWMA scale matches native VaR.
    for f in native_frames.values():
        if (
            not f.index.equals(evaluation)
            or not f["loss"].equals(garch["loss"])
            or not pd.DatetimeIndex(f["train_end"]).equals(pd.DatetimeIndex(garch["train_end"]))
        ):
            raise ArithmeticError("native forecast cohort mismatch")
    if not np.allclose(
        native_frames["ewma_normal"]["var"],
        quantile * np.sqrt(moments["ewma_normal"]),
        rtol=1e-12,
        atol=1e-14,
    ):
        raise ArithmeticError("EWMA moment/native forecast mismatch")
    metrics = {m: _model_scores(native_frames[m], moments[m]) for m in MODELS}
    candidate_a = [a for a, b in GRID if b == best["beta_bp"]]
    candidate_b = [b for a, b in GRID if a == best["alpha_bp"]]
    return {
        "warmup_count": WARMUP,
        "fit_count": FIT_END - WARMUP,
        "evaluation_count": len(evaluation),
        "warmup_first": series.index[0].isoformat(),
        "warmup_last": series.index[WARMUP - 1].isoformat(),
        "fit_first": series.index[WARMUP].isoformat(),
        "fit_last": series.index[FIT_END - 1].isoformat(),
        "first_later_target": evaluation[0].isoformat(),
        "last_later_target": evaluation[-1].isoformat(),
        "grid_candidates": trials,
        "selected_grid_index": selected,
        "selected_fit": best,
        "selected_constant_variance": best["alpha_bp"] == 0,
        "selected_on_grid_boundary": best["alpha_bp"] in (min(candidate_a), max(candidate_a))
        or best["beta_bp"] in (min(candidate_b), max(candidate_b)),
        "admissible_alpha_range_bp_given_selected_beta": [min(candidate_a), max(candidate_a)],
        "admissible_beta_range_bp_given_selected_alpha": [min(candidate_b), max(candidate_b)],
        "metrics": metrics,
        "paired_garch_minus_each_baseline": {
            m: _paired(metrics["garch_normal"], metrics[m]) for m in MODELS[:2]
        },
    }


def evaluate(equity_raw, crypto_raw):
    panels = {}
    for name, raw in (("equity_sectors", equity_raw), ("crypto_majors", crypto_raw)):
        panel = _admit_panel(raw, name)
        # All native series equally weighted arithmetically, not an executed
        # portfolio or a new selected asset. Keep each domain's original roster.
        values = [math.fsum(map(float, row)) / len(panel.columns) for row in panel.to_numpy()]
        panels[name] = {
            "source_sha256": PINS[name],
            "native_asset_ids": list(panel.columns),
            "native_observation_count": len(values),
            **review_series(pd.Series(values, index=panel.index)),
        }
    result = {
        "schema": "quantai-generated-garch-conditional-review-v1",
        "scope": "Previously published generated return panels only. Native one-observation endpoint order, equal-weight arithmetic reference rows, no actual market, as-issued prices, holdings, costs or execution.",
        "horizon_observations": 1,
        "warmup": WARMUP,
        "fit_end_exclusive": FIT_END,
        "historical_ewma_prior_window": WINDOW,
        "ewma_decay": DECAY,
        "loss_confidence": ALPHA,
        "selection": "fixed finite stationary variance-targeted GARCH grid, Gaussian QLIKE on fitting block only, then frozen parameters and causal recursion; no later model selection",
        "moment_scope": "zero conditional mean maintained; squared realized return is noisy proxy for second moment, not observed latent volatility; Gaussian VaR/ES conditional approximation",
        "comparison_scope": "matched target losses within each native panel, not across unlike calendars; descriptive paired scores only, no independence or prospective validity assertion",
        "panels": panels,
    }
    result["receipt_sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    return result
