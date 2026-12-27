"""Private paired net-return metric and block-resampling scenario intervals.

No model selection, holdout access, trading, or calibrated coverage claim.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import timedelta

import numpy as np

from quantai.data import private_market_ohlcv as market
from quantai.research import external_strategy_validation as native
from quantai.validate.empirical_tail import historical_loss_tail

SCHEMA = "quantai-paired-metric-intervals-v1"
MAX_PLAN_BYTES = 96 * 1024
MIN_ROWS = 168
BLOCKS = (1, 5, 21, 63)
DRAWS = 999
SEED = 4817
TAIL = .95
MIN_TAIL_ROWS = 400
BATCH = 32
SERIES_KEYS = (
    "annual_arithmetic_mean", "annualized_sample_sd", "annualized_zero_rf_sharpe",
    "cohort_compound_return", "cohort_max_drawdown_depth", "signed_empirical_var_95_one_session",
    "signed_empirical_es_95_one_session",
)
ACTIVE_KEYS = ("annual_arithmetic_mean_difference", "annualized_tracking_error", "annualized_information_ratio")


def _read_plan(blob: bytes, pin: str):
    market._pin(blob, pin, MAX_PLAN_BYTES)
    try:
        raw = json.loads(blob.decode("ascii"), object_pairs_hook=market._object,
                         parse_constant=market._bad)
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise ValueError("invalid paired metric interval plan") from exc
    doc = market._keys(raw, {"schema", "scope", "return_basis", "clock", "expected_dates",
                            "calendar_basis", "evaluation_status"})
    market.require(doc["schema"] == SCHEMA and doc["scope"] in ("generated_only", "private_authorized_research")
                   and doc["return_basis"] == "both_reported_net_no_additional_cost"
                   and doc["clock"] in ("business_daily", "calendar_daily")
                   and doc["calendar_basis"] == "independently_pinned_caller_declared_expected_dates_unverified"
                   and doc["evaluation_status"] == "descriptive_fixed_cohort_not_registered_holdout",
                   "unsupported scope, basis, calendar or evaluation declarations")
    dates = doc["expected_dates"]
    market.require(type(dates) is list and MIN_ROWS <= len(dates) <= native.MAX_ROWS
                   and all(type(d) is str and native.DATE_PATTERN.fullmatch(d) for d in dates),
                   "bounded complete expected-date list required")
    from datetime import date
    expected = tuple(date.fromisoformat(d) for d in dates)
    market.require(all(a < b for a, b in zip(expected, expected[1:])),
                   "expected dates must be strictly increasing")
    if doc["clock"] == "calendar_daily":
        market.require(all(b-a == timedelta(days=1) for a, b in zip(expected, expected[1:])),
                       "calendar-daily expected date gap")
    else:
        market.require(all(d.weekday() < 5 for d in expected), "business-daily expected weekend")
        # A caller-declared holiday gap may be genuine but is not an official
        # calendar. No claim the declaration proves no missing sessions.
    return doc, expected


def _native_point(x: np.ndarray, periods: int) -> dict:
    p = native._series_metrics(tuple(float(v) for v in x), periods)
    v, e = historical_loss_tail(x, TAIL)
    return dict(zip(SERIES_KEYS, (p["annual_mean_return"], p["annual_volatility"],
                                 p["sharpe_zero_rf"], p["total_return"], p["max_drawdown"], v, e),
                    strict=True))


def _series_metrics(x: np.ndarray, periods: int) -> dict[str, np.ndarray]:
    """Batch of already-realized return paths; exact cohort length retained."""
    mean = x.mean(axis=1)
    sd = x.std(axis=1, ddof=1)
    sharpe = np.divide(mean*np.sqrt(periods), sd, out=np.full(len(x), np.nan), where=sd > 1e-15)
    log_nav = np.cumsum(np.log1p(x), axis=1)
    valid = np.max(np.abs(log_nav), axis=1) <= native.MAX_LOG_NAV
    peak = np.maximum.accumulate(np.maximum(log_nav, 0), axis=1)
    # Max drawdown = max depth, i.e. -min of the negative expm1 values.
    dd = -np.expm1(np.minimum(log_nav-peak, 0)).min(axis=1)
    wealth = np.expm1(np.clip(log_nav[:, -1], -native.MAX_LOG_NAV, native.MAX_LOG_NAV))
    wealth[~valid] = np.nan
    dd[~valid] = np.nan
    losses = np.sort(-x, axis=1)
    n = x.shape[1]
    rank = max(1, min(math.ceil(TAIL*n), n))
    mass = (1-TAIL)*n
    whole = min(math.floor(mass), n-1)
    fractional = mass-whole
    var = losses[:, rank-1]
    es = (losses[:, n-whole:].sum(axis=1) + fractional*losses[:, n-whole-1])/mass
    return dict(zip(SERIES_KEYS, (mean*periods, sd*np.sqrt(periods), sharpe, wealth, dd, var, es),
                    strict=True))


def _active_metrics(x: np.ndarray, periods: int) -> dict[str, np.ndarray]:
    mean = x.mean(axis=1)
    sd = x.std(axis=1, ddof=1)
    ir = np.divide(mean*np.sqrt(periods), sd, out=np.full(len(x), np.nan), where=sd > 1e-15)
    return dict(zip(ACTIVE_KEYS, (mean*periods, sd*np.sqrt(periods), ir), strict=True))


def block_indices(n: int, length: int, count: int, rng: np.random.Generator) -> np.ndarray:
    """Non-circular moving blocks; no artificial end-to-start wrap within blocks."""
    if not (type(n) is int and type(length) is int and type(count) is int
            and 1 <= length <= n <= native.MAX_ROWS and 1 <= count <= BATCH):
        raise ValueError("invalid bounded moving block dimensions")
    chunks = (n+length-1)//length
    starts = rng.integers(0, n-length+1, size=(count, chunks))
    return (starts[:, :, None] + np.arange(length)).reshape(count, chunks*length)[:, :n]


def _interval(values: np.ndarray, *, is_tail: bool, n: int) -> dict:
    valid = values[np.isfinite(values)]
    # Never silently reduce the requested bootstrap sample to valid draws.
    if is_tail and n < MIN_TAIL_ROWS:
        return {"lower": None, "upper": None, "valid_draws": int(len(valid)),
                "status": "withheld_thin_nominal_tail_support"}
    if len(valid) != len(values):
        return {"lower": None, "upper": None, "valid_draws": int(len(valid)),
                "status": "withheld_undefined_or_out_of_domain_draws"}
    low, high = np.quantile(valid, (.025, .975), method="linear")
    return {"lower": float(low), "upper": float(high), "valid_draws": int(len(valid)),
            "status": "conditional_resampling_percentile_range"}


def review(source: bytes, plan: bytes, *, expected_source_sha256: str, expected_plan_sha256: str) -> dict:
    """Complete fixed-date paired cohort; caller rights declaration is not proof."""
    market._pin(source, expected_source_sha256, native.MAX_BYTES)
    doc, expected = _read_plan(plan, expected_plan_sha256)
    parsed = native.parse_paired_csv(source, clock=doc["clock"])
    market.require(parsed.dates == expected, "source dates differ from pinned complete expected cohort")
    periods = 252 if doc["clock"] == "business_daily" else 365
    a, b = np.array(parsed.strategy), np.array(parsed.benchmark)
    n = len(a)
    p_a, p_b = _native_point(a, periods), _native_point(b, periods)
    p_active = native._paired_metrics(parsed.strategy, parsed.benchmark, periods)
    p_active = dict(zip(ACTIVE_KEYS, (p_active["annual_mean_difference"],
                                     p_active["annual_tracking_error"], p_active["information_ratio"]),
                        strict=True))
    points = {"strategy": p_a, "benchmark": p_b,
              "strategy_minus_benchmark": {k: p_a[k]-p_b[k] if p_a[k] is not None and p_b[k] is not None
                                            else None for k in SERIES_KEYS},
              "active": p_active}
    scenarios = []
    for length in BLOCKS:
        if n < 8*length:
            scenarios.append({"block_length": length, "status": "withheld_fewer_than_eight_full_blocks",
                              "requested_draws": DRAWS, "intervals": None})
            continue
        rng = np.random.default_rng(SEED+length)
        draws = {arm: {key: [] for key in vals} for arm, vals in points.items()}
        left = DRAWS
        while left:
            count = min(BATCH, left)
            idx = block_indices(n, length, count, rng)
            # Critically, use precisely the same time index matrix for both
            # arms, differences, active metrics and every estimand.
            a_draw, b_draw = a[idx], b[idx]
            sa, sb = _series_metrics(a_draw, periods), _series_metrics(b_draw, periods)
            block = {"strategy": sa, "benchmark": sb,
                     "strategy_minus_benchmark": {k: sa[k]-sb[k] for k in SERIES_KEYS},
                     "active": _active_metrics(a_draw-b_draw, periods)}
            for arm, vals in block.items():
                for key, vector in vals.items():
                    draws[arm][key].append(vector)
            left -= count
        intervals = {}
        for arm, metrics in draws.items():
            intervals[arm] = {
                key: _interval(np.concatenate(chunks), is_tail="empirical_" in key, n=n)
                for key, chunks in metrics.items()
            }
        scenarios.append({"block_length": length, "status": "computed_scenario",
                          "requested_draws": DRAWS, "intervals": intervals})
    report = {
        "schema": "quantai-private-paired-metric-interval-receipt-v1",
        "scope": doc["scope"], "clock": doc["clock"], "annualization_periods": periods,
        "observations": n, "first_date": expected[0].isoformat(), "last_date": expected[-1].isoformat(),
        "return_basis": doc["return_basis"], "calendar_basis": doc["calendar_basis"],
        "method": "joint_non_circular_moving_block_resample_fixed_cohort_length",
        "interval_interpretation": "pointwise_95_percent_resampling_scenario_ranges_not_calibrated_CI",
        "quantile_method": "linear", "seed_base": SEED, "requested_draws_per_length": DRAWS,
        "tail_level": TAIL, "nominal_tail_mass": (1-TAIL)*n, "minimum_nominal_tail_rows": MIN_TAIL_ROWS,
        "point_metrics": points, "block_scenarios": scenarios,
        "input_pins": {"source": expected_source_sha256, "plan": expected_plan_sha256},
        "actual_source_rights_authenticated": False, "calendar_authenticated": False,
        "registered_holdout_or_coverage_verified": False,
    }
    report["body_sha256"] = hashlib.sha256(native.canonical_json(report)).hexdigest()
    return report
