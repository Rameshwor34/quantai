"""Private descriptive horizon-risk audit of a complete declared net return stream.

Each h-observation realized return compounds its own constituent returns.
Primary evaluation uses disjoint blocks anchored to the predeclared start.
Overlapping windows are a separate dependent descriptive sensitivity. Existing
one-observation tail estimators are applied to compounded blocks, not rescaled
daily VaR. No cash flow, account, live feed or model selection is performed.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from quantai.portfolio.forecast import (
    coverage_diagnostics,
    drawdown_episodes,
    forecast_diagnostics,
)
from quantai.portfolio.tail_benchmarks import joint_var_es_score, tail_model_forecasts

MODELS = ("historical", "ewma_normal")
MAX_OBSERVATIONS = 20_000
MAX_HORIZONS = 8
MAX_HORIZON = 60
MAX_TRAIN_BLOCKS = 500
MAX_SCENARIOS = 20
_SCOPE = {"synthetic", "locally_authorized_research"}
_REQUIRED = {
    "schema",
    "data_scope",
    "source",
    "currency",
    "initial_valuation_time",
    "dates",
    "net_returns",
    "return_basis",
    "evaluation_start",
    "horizons",
    "alpha",
    "ewma_decay",
    "hypothetical_scenarios",
}


def _number(value, name: str) -> float:
    if type(value) not in {int, float}:
        raise ValueError(f"{name} must be a finite JSON number")
    try:
        out = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} exceeds finite numeric range") from exc
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite")
    return out


def _timestamp(value) -> pd.Timestamp:
    if type(value) is not str or "T" not in value:
        raise ValueError("timestamps require explicit ISO time and UTC offset")
    try:
        d = datetime.fromisoformat(value)
        if d.tzinfo is None or d.utcoffset() is None:
            raise ValueError("missing offset")
        t = pd.Timestamp(d).tz_convert("UTC")
    except (ValueError, OverflowError, TypeError) as exc:
        raise ValueError("invalid offset-aware timestamp") from exc
    return t


def _label(value) -> str:
    return pd.Timestamp(value).isoformat()


def _bounded_int(value, lo: int, hi: int, name: str) -> int:
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")
    return value


def _block_series(r: pd.Series, h: int, offset: int) -> tuple[pd.Series, np.ndarray]:
    starts = np.arange(offset, len(r) - h + 1, h, dtype=int)
    if not len(starts):
        return pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC")), starts
    values = r.to_numpy()[starts[:, None] + np.arange(h)]
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        growth = np.prod(1 + values, axis=1)
        compounded = growth - 1
    if not np.isfinite(compounded).all() or (compounded <= -1).any():
        raise ValueError("block return exceeds representable positive-wealth domain")
    return pd.Series(compounded, index=r.index[starts + h - 1]), starts


def _one_offset(
    r: pd.Series,
    h: int,
    window: int,
    offset: int,
    eval_pos: int,
    alpha: float,
    decay: float,
) -> tuple[dict[str, pd.DataFrame], int]:
    series, starts = _block_series(r, h, offset)
    candidates = int((starts >= eval_pos).sum())
    if len(series) <= window:
        return {}, candidates
    target_starts = starts[window:]
    keep = target_starts >= eval_pos
    if not keep.any():
        return {}, candidates
    horizons = {}
    ordered = series.to_numpy()
    train = np.lib.stride_tricks.sliding_window_view(ordered, window)[:-1]
    weights = decay ** np.arange(window - 1, -1, -1)
    weights /= weights.sum()
    target_starts = target_starts[keep]
    for model in MODELS:
        frame = (
            tail_model_forecasts(
                series, window=window, alpha=alpha, method=model, decay=decay
            )
            .loc[keep]
            .copy()
        )
        frame["target_first"] = r.index[target_starts]
        frame["open_boundary"] = r.index[target_starts - 1]
        frame["training_first"] = r.index[target_starts - window * h]
        # Estimate block second moment on exactly the tail model's train blocks.
        # Squared realized return is a noisy proxy, not observed latent variance.
        squares = np.square(train)
        moments = squares.mean(axis=1) if model == "historical" else squares @ weights
        frame["predicted_second_moment"] = moments[keep]
        frame["realized_squared_return"] = np.square(frame["loss"])
        if not np.isfinite(
            frame[["predicted_second_moment", "realized_squared_return"]].to_numpy()
        ).all():
            raise ValueError("second-moment overflow")
        if not (frame["train_end"].to_numpy() < frame["target_first"].to_numpy()).all():
            raise ValueError("target reused in training")
        horizons[model] = frame
    return horizons, candidates - int(keep.sum())


def _longest_hit_run(loss: np.ndarray, var: np.ndarray) -> int:
    best = run = 0
    for hit in loss > var:
        run = run + 1 if hit else 0
        best = max(best, run)
    return best


def _model_summary(frame: pd.DataFrame, alpha: float, window: int) -> dict:
    diagnostics = coverage_diagnostics(frame, alpha=alpha)
    diagnostics.update(forecast_diagnostics(frame, alpha=alpha))
    # Name this as a reference count, not a test or IID calibration assertion.
    diagnostics["nominal_expected_exceedance_count"] = diagnostics.pop(
        "expected_iid_hits"
    )
    error = frame["predicted_second_moment"] - frame["realized_squared_return"]
    squared_error = float(np.mean(np.square(error)))
    if not math.isfinite(squared_error):
        raise ValueError("second-moment error overflow")
    es = frame["es"].to_numpy()
    diagnostics["joint_fz0"] = (
        {
            "status": "withheld_nonpositive_es",
            "unsupported_rows": int((es <= 0).sum()),
            "mean": None,
        }
        if (es <= 0).any()
        else {
            "status": "computed_conditional",
            "unsupported_rows": 0,
            "mean": float(joint_var_es_score(frame, alpha=alpha).mean()),
        }
    )
    diagnostics["longest_consecutive_strict_hit_run"] = _longest_hit_run(
        frame["loss"].to_numpy(), frame["var"].to_numpy()
    )
    diagnostics["train_tail_mass_per_forecast"] = window * (1 - alpha)
    diagnostics["tail_support_warning"] = (
        window * (1 - alpha) < 5 or diagnostics["nominal_expected_exceedance_count"] < 5
    )
    diagnostics["mean_predicted_second_moment"] = float(
        frame["predicted_second_moment"].mean()
    )
    diagnostics["mean_realized_squared_return"] = float(
        frame["realized_squared_return"].mean()
    )
    diagnostics["second_moment_mae"] = float(error.abs().mean())
    diagnostics["second_moment_rmse"] = math.sqrt(squared_error)
    diagnostics["first_forecast_var"] = float(frame["var"].iloc[0])
    diagnostics["first_forecast_es"] = float(frame["es"].iloc[0])
    diagnostics["forecast_var_range"] = [
        float(frame["var"].min()),
        float(frame["var"].max()),
    ]
    diagnostics["forecast_es_range"] = [
        float(frame["es"].min()),
        float(frame["es"].max()),
    ]
    return diagnostics


def _cohort(
    frames: list[dict[str, pd.DataFrame]],
    candidates: int,
    withheld: int,
    alpha: float,
    window: int,
    label: str,
) -> dict:
    if not frames:
        return {
            "status": "withheld_no_complete_prior_window",
            "candidate_blocks": candidates,
            "withheld_insufficient_training": withheld,
            "cohort": label,
        }
    joined = {m: pd.concat([f[m] for f in frames]).sort_index() for m in MODELS}
    first, second = (joined[m] for m in MODELS)
    if (
        not first.index.is_unique
        or not first.index.equals(second.index)
        or not first["loss"].equals(second["loss"])
    ):
        raise ValueError("model comparison must share exact unique target loss labels")
    if candidates != withheld + len(first):
        raise ValueError("target count does not reconcile")
    summaries = {m: _model_summary(joined[m], alpha, window) for m in MODELS}
    a, b = (summaries[m] for m in MODELS)
    fza, fzb = (x["joint_fz0"]["mean"] for x in (a, b))
    elapsed_days = (first.index - first["open_boundary"]).dt.total_seconds() / 86400
    return {
        "status": "computed_descriptive",
        "cohort": label,
        "evaluation_blocks": len(first),
        "candidate_blocks": candidates,
        "withheld_insufficient_training": withheld,
        "training_first_observation": _label(first["training_first"].iloc[0]),
        "first_training_end": _label(first["train_end"].iloc[0]),
        "first_target_observation": _label(first["target_first"].iloc[0]),
        "first_target_open_boundary": _label(first["open_boundary"].iloc[0]),
        "first_target_end": _label(first.index[0]),
        "last_target_end": _label(first.index[-1]),
        "target_elapsed_days_range": [
            float(elapsed_days.min()),
            float(elapsed_days.max()),
        ],
        "realized_block_loss_min": float(first["loss"].min()),
        "realized_block_loss_max": float(first["loss"].max()),
        "models": summaries,
        "same_support_ewma_minus_historical": {
            "mean_pinball": b["mean_pinball"] - a["mean_pinball"],
            "second_moment_mae": b["second_moment_mae"] - a["second_moment_mae"],
            "joint_fz0": fzb - fza if fza is not None and fzb is not None else None,
            "interpretation": "descriptive common support only; lower scores better, no model promotion",
        },
    }


def _duration_report(r: pd.Series, initial: pd.Timestamp) -> dict:
    episodes = drawdown_episodes(r)
    rows = []
    for row in episodes.itertuples(index=False):
        peak = initial if pd.isna(row.peak) else pd.Timestamp(row.peak)
        trough = pd.Timestamp(row.trough)
        terminal = pd.Timestamp(row.recovery) if row.recovered else r.index[-1]
        rows.append(
            {
                "peak": _label(peak),
                "trough": _label(trough),
                "recovery": _label(terminal) if row.recovered else None,
                "measured_until": _label(terminal),
                "depth_fraction": float(row.depth),
                "peak_to_trough_days": (trough - peak).total_seconds() / 86400,
                "trough_to_recovery_or_censor_days": (terminal - trough).total_seconds()
                / 86400,
                "peak_to_recovery_or_censor_days": (terminal - peak).total_seconds()
                / 86400,
                "duration_observations": int(row.duration_observations),
                "recovered": bool(row.recovered),
            }
        )
    return {
        "episode_count": len(rows),
        "unrecovered_count": sum(not e["recovered"] for e in rows),
        "episodes": rows,
        "basis": "validated cash-flow-free net return NAV; open episodes are right-censored",
    }


def audit_horizon_risk(payload: dict[str, Any]) -> dict:
    if type(payload) is not dict or set(payload) != _REQUIRED:
        raise ValueError(
            "financial-horizon-risk-input-v1 requires its exact documented fields"
        )
    if (
        payload["schema"] != "financial-horizon-risk-input-v1"
        or payload["data_scope"] not in _SCOPE
    ):
        raise ValueError(
            "explicit synthetic or locally authorized research scope required"
        )
    for name in ("source", "currency"):
        if (
            type(payload[name]) is not str
            or not payload[name].strip()
            or len(payload[name]) > 300
        ):
            raise ValueError(
                "bounded explicit source and currency declarations required"
            )
    if payload["return_basis"] != "cashflow_free_net_simple_base_currency":
        raise ValueError(
            "require cash-flow-free net simple returns in one declared base currency"
        )
    dates, values = payload["dates"], payload["net_returns"]
    if (
        type(dates) is not list
        or type(values) is not list
        or not 2 <= len(dates) <= MAX_OBSERVATIONS
        or len(dates) != len(values)
    ):
        raise ValueError(
            "dates and returns must have identical bounded nonempty supports"
        )
    idx = pd.DatetimeIndex([_timestamp(d) for d in dates])
    initial = _timestamp(payload["initial_valuation_time"])
    evaluation = _timestamp(payload["evaluation_start"])
    if (
        not idx.is_unique
        or not idx.is_monotonic_increasing
        or initial >= idx[0]
        or evaluation not in idx
    ):
        raise ValueError(
            "unique increasing timestamps, preceding initial value and exact evaluation label required"
        )
    eval_pos = int(idx.get_loc(evaluation))
    if eval_pos < 2:
        raise ValueError(
            "evaluation start must follow at least two declared return observations"
        )
    r = pd.Series([_number(x, "net return") for x in values], index=idx)
    if (r <= -1).any():
        raise ValueError(
            "positive-wealth cash-flow-free return stream required; no missing or terminal insolvency imputation"
        )
    alpha, decay = (_number(payload[k], k) for k in ("alpha", "ewma_decay"))
    if not 0.5 < alpha < 1 or not 0 < decay < 1:
        raise ValueError("alpha must be in (.5,1) and EWMA decay in (0,1)")
    specs = payload["horizons"]
    if type(specs) is not list or not 1 <= len(specs) <= MAX_HORIZONS:
        raise ValueError("require bounded horizon declarations")
    horizons = {}
    for spec in specs:
        if type(spec) is not dict or set(spec) != {"observations", "train_blocks"}:
            raise ValueError(
                "specify each horizon's observation count and fixed prior train block count"
            )
        h = _bounded_int(spec["observations"], 1, MAX_HORIZON, "horizon")
        window = _bounded_int(spec["train_blocks"], 2, MAX_TRAIN_BLOCKS, "train blocks")
        if h in horizons:
            raise ValueError("horizons must be unique")
        horizons[h] = window
    scenarios = payload["hypothetical_scenarios"]
    if type(scenarios) is not list or len(scenarios) > MAX_SCENARIOS:
        raise ValueError("bounded explicit scenario list required")
    scenario_map = {h: [] for h in horizons}
    names = set()
    for row in scenarios:
        if type(row) is not dict or set(row) != {
            "name",
            "horizon_observations",
            "simple_return",
        }:
            raise ValueError(
                "require explicit scenario name, horizon observations and fractional return"
            )
        name, h = row["name"], row["horizon_observations"]
        if (
            type(name) is not str
            or not name.strip()
            or len(name) > 100
            or name in names
            or type(h) is not int
            or h not in horizons
        ):
            raise ValueError(
                "unique bounded scenario names and registered horizon required"
            )
        names.add(name)
        v = _number(row["simple_return"], "scenario return")
        if v < -1:
            raise ValueError("scenario simple return below -100% outside this scope")
        scenario_map[h].append((name, v))
    output = []
    for h, window in horizons.items():
        primary_offset = eval_pos % h
        results = []
        disjoint = None
        total_candidates = total_withheld = 0
        for offset in range(h):
            frame, withheld = _one_offset(r, h, window, offset, eval_pos, alpha, decay)
            candidates = withheld + (len(frame["historical"]) if frame else 0)
            total_candidates += candidates
            total_withheld += withheld
            if frame:
                results.append(frame)
            if offset == primary_offset:
                disjoint = _cohort(
                    [frame] if frame else [],
                    candidates,
                    withheld,
                    alpha,
                    window,
                    "disjoint_anchored_at_evaluation_start",
                )
        overlap = _cohort(
            results,
            total_candidates,
            total_withheld,
            alpha,
            window,
            "overlapping_all_offsets_descriptive_only",
        )
        # Stress threshold is pre-evaluation, anchored at the same primary offset;
        # actual evaluation losses do not select any scenario or cutoff.
        prior_starts = np.arange(primary_offset, eval_pos - h + 1, h, dtype=int)
        training_blocks, _ = _block_series(r.iloc[:eval_pos], h, primary_offset)
        if len(prior_starts) != len(training_blocks):
            raise ValueError("pre-evaluation scenario support mismatch")
        prior_max_loss = float(-training_blocks.min()) if len(training_blocks) else None
        out_scenarios = [
            {
                "name": name,
                "hypothetical_signed_loss": -v,
                "exceeds_pre_evaluation_max_loss": (-v > prior_max_loss)
                if prior_max_loss is not None
                else None,
            }
            for name, v in scenario_map[h]
        ]
        output.append(
            {
                "horizon_observations": h,
                "train_blocks": window,
                "underlying_observations_per_training_window": h * window,
                "primary_schedule": disjoint,
                "overlapping_sensitivity": overlap,
                "evaluation_observation_count": len(r) - eval_pos,
                "primary_terminal_observations_without_full_block": (len(r) - eval_pos)
                % h,
                "overlap_terminal_starts_without_full_block": min(
                    h - 1, len(r) - eval_pos
                ),
                "pre_evaluation_disjoint_support": {
                    "block_count": len(training_blocks),
                    "maximum_signed_loss": prior_max_loss,
                },
                "scenario_stress_only": out_scenarios,
            }
        )
    # Positive, finite NAV factors across the whole stream are prerequisite for
    # meaningful drawdown episodes (no hidden zero-filled or overflowed path).
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        nav = np.cumprod(1 + r.to_numpy())
    if not np.isfinite(nav).all() or (nav <= 0).any():
        raise ValueError("full-stream positive valuation path not representable")
    return {
        "schema": "financial-horizon-risk-report-v1",
        "data_scope": payload["data_scope"],
        "source_rights_status": "caller_declaration_only_not_certified",
        "currency": payload["currency"],
        "return_basis": payload["return_basis"],
        "observation_count": len(r),
        "private_source_declaration": payload["source"],
        "initial_valuation_time": _label(initial),
        "first_observation": _label(idx[0]),
        "last_observation": _label(idx[-1]),
        "evaluation_start": _label(evaluation),
        "alpha": alpha,
        "ewma_decay": decay,
        "horizons": output,
        "drawdown_duration_review": _duration_report(r, initial),
        "interpretation": [
            "Caller-declared ordered observations; no missing-row interpolation or exchange-calendar completeness certification.",
            "Compounded observed horizon returns; no square-root-of-time scaling; h counts observations, not uniform calendar days.",
            "Historical and zero-mean normal EWMA models fit preceding disjoint horizon blocks at each origin.",
            "Overlap creates shared realized returns; even disjoint returns and rolling forecasts can be dependent.",
            "Tail support warnings flag fewer than five nominal observations/hits, not universal sample-size certification.",
            "Coverage transitions, scores and second moments descriptive; no independence p-value, latent variance truth or calibration claim.",
            "Named shocks are illustrative losses beyond supplied support, not probabilities or loss guarantees.",
            "All drawdowns based on full supplied positive NAV stream; no real positions, external cash flows or actions inferred. The private report can reveal financial information; no external sharing is implied.",
        ],
    }
