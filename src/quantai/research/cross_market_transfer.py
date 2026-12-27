"""Frozen cross-market forecast study on two already-public synthetic panels.

No real market data, actual currency conversion, trades or untouched holdout.
The same weekday endpoint intervals are used for both domains; weekend
crypto returns are compounded into the next common interval, not discarded.
A conservative one-common-interval information lag makes the entire
forecast interval start after every input observation.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from quantai.multicurrency.model import fields, sha, strict_json
from quantai.portfolio._inputs import finite_returns, utc_timestamp

SCHEMA = "quantai-frozen-synthetic-cross-market-transfer-v1"
PINS = {
    "equity_sectors": "94700a9478c21ccc959544774de32b658dff8b920cbdad38b258033b4d03ff6c",
    "crypto_majors": "f3864f7d95d1e4d0217dbb9e64f32830d7c2fb0c412be35b2bf3732cd44800e9",
}
FEATURES = (
    "last_interval_return",
    "mean_5_intervals",
    "compounded_21_intervals",
    "population_vol_21_intervals",
    "negative_fraction_21_intervals",
)
DESIGN = {
    "calendar_start": "2024-04-01T00:00:00Z",
    "calendar_end_inclusive": "2026-07-01T00:00:00Z",
    "source_fit_start": "2024-06-03T00:00:00Z",
    "source_freeze": "2025-07-01T00:00:00Z",
    "target_calibration_start": "2025-07-01T00:00:00Z",
    "target_freeze": "2026-01-01T00:00:00Z",
    "evaluation_end_exclusive": "2026-07-01T00:00:00Z",
    "reporting_cutoff": "2026-07-02T00:00:00Z",
    "observation_lag_hours": 1,
    "ridge_penalty_mean_squared_loss": 0.1,
    "common_endpoint_definition": "stipulated UTC midnight weekday endpoints, not exchange session hours; both domains use identical intervals",
    "return_units": "dimensionless simple returns on stipulated common synthetic monetary basis; no actual currency or FX ownership evidence",
    "features": list(FEATURES),
    "forecast": "at endpoint i forecast the simple compounded return over endpoint i to i+1; feature window ends at i-1 and must be known strictly before issue",
    "models": [
        "zero_return",
        "target_prior_asset_mean",
        "source_only_ridge_zero_shot",
        "source_frozen_plus_target_prior_intercept",
        "target_only_ridge",
    ],
    "selection": "fixed both directions, dates, features and penalty; no selection on target outcomes, no pooling across domains",
    "prediction_contract": "prediction receives feature-only values and stipulated clock metadata, never an outcome array; later target features can update causally without refitting",
    "evaluation": "equal asset weight within issue then equal issue weight; stratify by actual calendar-day interval length; disclose every fixed month paired score without selection",
}
LAG = pd.Timedelta(hours=DESIGN["observation_lag_hours"])


def _t(k):
    return utc_timestamp(DESIGN[k], k)


def _z(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _calendar():
    return pd.bdate_range(_t("calendar_start"), _t("calendar_end_inclusive"), tz="UTC")


def _admit_panel(raw, ident):
    if ident not in PINS or hashlib.sha256(raw).hexdigest() != PINS[ident]:
        raise ValueError("exact published synthetic panel byte pin required")
    d = strict_json(raw)
    fields(
        d, {"id", "title", "assets", "dates", "returns", "periods_per_year", "start", "end", "n_obs", "note"}
    )
    if d["id"] != ident or "synthetic" not in d["title"].casefold():
        raise ValueError("published synthetic panel identity differs")
    assets = d["assets"]
    if (
        type(assets) is not list
        or not 2 <= len(assets) <= 32
        or not all(type(a) is str and a and len(a) <= 64 for a in assets)
        or len(set(assets)) != len(assets)
    ):
        raise ValueError("complete distinct synthetic asset axis required")
    dates = d["dates"]
    if (
        type(dates) is not list
        or type(d["n_obs"]) is not int
        or len(dates) != d["n_obs"]
        or not 2 <= len(dates) <= 10000
        or dates[0] != d["start"]
        or dates[-1] != d["end"]
    ):
        raise ValueError("invalid native calendar dimensions")
    if not all(type(x) is str and pd.Timestamp(x).strftime("%Y-%m-%d") == x for x in dates):
        raise ValueError("native canonical calendar labels required")
    idx = pd.DatetimeIndex(pd.to_datetime(dates, utc=True))
    freq = "B" if ident == "equity_sectors" else "D"
    nper = 252 if freq == "B" else 365
    if d["periods_per_year"] != nper or not idx.equals(pd.date_range(idx[0], idx[-1], freq=freq)):
        raise ValueError("complete declared synthetic native roster required")
    fields(d["returns"], set(assets))
    if not all(
        type(d["returns"][a]) is list
        and len(d["returns"][a]) == len(idx)
        and all(type(v) in (int, float) for v in d["returns"][a])
        for a in assets
    ):
        raise ValueError("complete numeric native observations required")
    x = finite_returns(pd.DataFrame({a: d["returns"][a] for a in assets}, index=idx), min_rows=100)
    if (x.to_numpy() <= -1).any():
        raise ValueError("positive compound wealth support required for this synthetic lane")
    return x


def _common_returns(native, common, *, frequency):
    """Products of every supplied native return whose label is in (start,end]."""
    if frequency not in ("D", "B") or not isinstance(common, pd.DatetimeIndex):
        raise ValueError("explicit supported synthetic calendar required")
    x = finite_returns(native, min_rows=2)
    if str(x.index.tz) != "UTC" or not common.equals(pd.bdate_range(common[0], common[-1], tz="UTC")):
        raise ValueError("complete common weekday endpoint roster required")
    if (x.to_numpy() <= -1).any() or str(common.tz) != "UTC":
        raise ValueError("valid common positive wealth support required")
    if not common.isin(x.index).all():
        raise ValueError("missing native common endpoint; no forward fill")
    out = []
    counts = []
    for left, right in zip(common[:-1], common[1:], strict=True):
        need = pd.date_range(left, right, freq=frequency)[1:]
        actual = x.loc[(x.index > left) & (x.index <= right)]
        if not len(need) or not actual.index.equals(need):
            raise ValueError("incomplete native interval support; cannot discard native observations")
        value = np.prod(1 + actual.to_numpy(), axis=0) - 1
        if not np.isfinite(value).all() or (value <= -1).any():
            raise ArithmeticError("invalid interval compounding")
        out.append(value)
        counts.append(len(need))
    compounded = np.asarray(out)
    full_native = x.loc[(x.index > common[0]) & (x.index <= common[-1])].to_numpy()
    # Independent complete-window log-wealth check; no duplicate or
    # missing native return can silently enter the common interval path.
    native_log = np.log1p(full_native).sum(axis=0)
    common_log = np.log1p(compounded).sum(axis=0)
    if sum(counts) != len(full_native) or not np.allclose(native_log, common_log, rtol=1e-11, atol=1e-11):
        raise ArithmeticError("full native-to-common compound wealth bridge failed")
    return compounded, tuple(counts)


@dataclass(frozen=True)
class FeatureBatch:
    domain: str
    assets: tuple[str, ...]
    issue: pd.DatetimeIndex
    feature_end: pd.DatetimeIndex
    feature_observed: pd.DatetimeIndex
    label_end: pd.DatetimeIndex
    label_observed: pd.DatetimeIndex
    x: np.ndarray  # issues, assets, features


@dataclass(frozen=True)
class Batch(FeatureBatch):
    y: np.ndarray  # issues, assets


def _features(b):
    """Strip label values before passing any target feature block to a predictor."""
    return FeatureBatch(
        b.domain,
        b.assets,
        b.issue,
        b.feature_end,
        b.feature_observed,
        b.label_end,
        b.label_observed,
        b.x,
    )


def _examples(domain, native, common):
    rets, native_counts = _common_returns(
        native, common, frequency="B" if domain == "equity_sectors" else "D"
    )
    xs, ys, ix = [], [], []
    for i in range(22, len(common) - 1):
        # The interval ending at the issue boundary itself is withheld:
        # it is not available until the stipulated +1h clock.
        history = rets[i - 22 : i - 1]
        if len(history) != 21:
            raise ArithmeticError("fixed feature support differs")
        features = np.stack(
            (
                history[-1],
                history[-5:].mean(axis=0),
                np.prod(1 + history, axis=0) - 1,
                history.std(axis=0, ddof=0),
                (history < 0).mean(axis=0),
            ),
            axis=1,
        )
        xs.append(features)
        ys.append(rets[i])
        ix.append(i)
    i = np.asarray(ix, dtype=int)
    issue, feature_end, label_end = common[i], common[i - 1], common[i + 1]
    batch = Batch(
        domain,
        tuple(native.columns),
        issue,
        feature_end,
        feature_end + LAG,
        label_end,
        label_end + LAG,
        np.asarray(xs),
        np.asarray(ys),
    )
    _validate(batch)
    return batch, native_counts


def _validate_features(b):
    n, m = len(b.issue), len(b.assets)
    if (
        b.domain not in PINS
        or not n
        or not m
        or len(set(b.assets)) != m
        or b.x.shape != (n, m, len(FEATURES))
        or not np.isfinite(b.x).all()
    ):
        raise ValueError("invalid complete decision/asset/feature support")
    indexes = (b.issue, b.feature_end, b.feature_observed, b.label_end, b.label_observed)
    if any(
        not isinstance(a, pd.DatetimeIndex)
        or str(a.tz) != "UTC"
        or len(a) != n
        or a.hasnans
        or not a.is_unique
        or not a.is_monotonic_increasing
        for a in indexes
    ):
        raise ValueError("explicit ordered UTC issue/feature/label clocks required")
    if (
        (b.feature_end >= b.feature_observed).any()
        or (b.feature_observed >= b.issue).any()
        or (b.label_end <= b.issue).any()
        or (b.label_observed <= b.label_end).any()
        or not b.feature_observed.equals(b.feature_end + LAG)
        or not b.label_observed.equals(b.label_end + LAG)
    ):
        raise ValueError("feature or forward-label chronology invalid")
    # Adjacent stipulated endpoints, within explicit full common calendar.
    common = _calendar()
    pos = common.get_indexer(b.issue)
    if (
        (pos < 22).any()
        or (pos >= len(common) - 1).any()
        or not b.feature_end.equals(common[pos - 1])
        or not b.label_end.equals(common[pos + 1])
    ):
        raise ValueError("forecast must have common endpoint horizon and fixed information lag")


def _validate(b):
    _validate_features(b)
    if (
        type(b) is not Batch
        or b.y.shape != (len(b.issue), len(b.assets))
        or not np.isfinite(b.y).all()
        or (b.y <= -1).any()
    ):
        raise ValueError("invalid complete decision/asset/feature support: labels")


def _subset(b, mask):
    return replace(
        b,
        issue=b.issue[mask],
        feature_end=b.feature_end[mask],
        feature_observed=b.feature_observed[mask],
        label_end=b.label_end[mask],
        label_observed=b.label_observed[mask],
        x=b.x[mask].copy(),
        y=b.y[mask].copy(),
    )


def _fit_block(b, start, cutoff):
    _validate(b)
    eligible = (b.issue >= start) & (b.issue < cutoff)
    common = _calendar()
    expected = common[(common >= start) & (common < cutoff)]
    if not b.issue[eligible].equals(expected):
        raise ValueError("missing prescribed fit/calibration issue calendar")
    keep = eligible & (b.label_observed < cutoff)
    # No training or calibration may consume a label unresolved at freeze.
    fit = _subset(b, keep)
    _validate(fit)
    pos = common.get_indexer(expected)
    expected_fit = expected[common[pos + 1] + LAG < cutoff]
    if not fit.issue.equals(expected_fit):
        raise ValueError("missing or unexpected purged prior-only label support")
    if len(fit.issue) < 50:
        raise ValueError("insufficient prior complete issue support")
    withheld = [_z(t) for t in b.issue[eligible & ~keep]]
    return fit, withheld


def _eval_block(b):
    _validate(b)
    mask = (b.issue >= _t("target_freeze")) & (b.issue < _t("evaluation_end_exclusive"))
    x = _subset(b, mask)
    _validate(x)
    expected = _calendar()
    expected = expected[(expected >= _t("target_freeze")) & (expected < _t("evaluation_end_exclusive"))]
    if not x.issue.equals(expected) or (x.label_observed >= _t("reporting_cutoff")).any():
        raise ValueError("missing or unsettled fixed evaluation issue support")
    return x


def _batch_digest(b, *, labels=True):
    content = {
        "domain": b.domain,
        "assets": b.assets,
        "issue": [_z(t) for t in b.issue],
        "feature_end": [_z(t) for t in b.feature_end],
        "feature_observed": [_z(t) for t in b.feature_observed],
        "label_end": [_z(t) for t in b.label_end],
        "label_observed": [_z(t) for t in b.label_observed],
        "x": b.x.tolist(),
    }
    if labels:
        content["y"] = b.y.tolist()
    return sha(content)


# The exact v1 floating-point receipt is a runtime-specific fingerprint.
# A distinct versioned numerical witness binds every feature, label and
# forecast at explicit sub-basis-point precision without depending on
# BLAS reduction order. Never substitute it for the raw data byte pins.
PORTABLE_SCHEMA = "quantai-cross-market-numeric-witness-v1"
PORTABLE_PRECISION = {
    "array_and_model_fraction_decimal_places": 8,
    "score_decimal_places": 6,
    "squared_loss_bp2_decimal_places": 4,
    "counts_dates_ids_source_bytes": "exact",
    "half_grid_tie": "round half to even; snap within max(1e-6 scaled units, 64 scaled-value ULPs)",
    "normal_equation_residual": "raw residual independently checked against 1e-10; quantized for witness",
}


def _scaled(value, places):
    if not math.isfinite(value):
        raise ValueError("finite numerical witness value required")
    scaled = value * 10**places
    lower = math.floor(scaled)
    # Decimal-grid half ties may arrive on either side after binary math.
    if abs(scaled - lower - 0.5) <= max(1e-6, 64 * math.ulp(scaled)):
        return lower + (lower % 2)
    return round(scaled)


def _array_witness(array):
    shape = tuple(array.shape)
    return sha({"shape": shape, "scaled_values": [
        _scaled(float(x), 8) for x in array.ravel(order="C")]})


def _portable_batch(b, *, labels=True):
    content = {
        "domain": b.domain,
        "assets": b.assets,
        "issue": [_z(t) for t in b.issue],
        "feature_end": [_z(t) for t in b.feature_end],
        "feature_observed": [_z(t) for t in b.feature_observed],
        "label_end": [_z(t) for t in b.label_end],
        "label_observed": [_z(t) for t in b.label_observed],
        "x_scaled_sha256": _array_witness(b.x),
    }
    if labels:
        content["y_scaled_sha256"] = _array_witness(b.y)
    return sha(content)


def _portable_summary(value, key=""):
    """Preserve exact discrete/clock/design values; quantize only float numerics.

    Stack-specific hashes are not portable evidence. The separate exact
    v1 receipt retains them; the portable direction witness independently
    binds the underlying arrays on all fixed supports.
    """
    if isinstance(value, dict):
        return {k: _portable_summary(v, k) for k, v in value.items()
                if not k.endswith("_sha256")}
    if isinstance(value, (list, tuple)):
        return [_portable_summary(v, key) for v in value]
    if type(value) is float:
        places = (4 if "bp2" in key else 6 if key.endswith("_bp")
                  or key == "direction_accuracy_including_exact_zero" else 8)
        return {"scaled_integer": _scaled(value, places), "decimal_places": places}
    return value


@dataclass(frozen=True)
class Fit:
    domain: str
    freeze: pd.Timestamp
    center: tuple[float, ...]
    scale: tuple[float, ...]
    response_mean: float
    slopes: tuple[float, ...]
    training_sha256: str
    normal_equation_residual: float

    def receipt(self):
        detail = {
            "domain": self.domain,
            "freeze": _z(self.freeze),
            "features": list(FEATURES),
            "scaler_center": list(self.center),
            "scaler_population_sd": list(self.scale),
            "response_mean": self.response_mean,
            "slopes": list(self.slopes),
            "fit_training_sha256": self.training_sha256,
            "ridge_penalty_mean_squared_loss": DESIGN["ridge_penalty_mean_squared_loss"],
            "normal_equation_max_abs_residual": self.normal_equation_residual,
        }
        return {**detail, "model_sha256": sha(detail)}


def _fit(b, freeze):
    _validate(b)
    if (b.label_observed >= freeze).any() or (b.issue >= freeze).any() or len(b.issue) < 50:
        raise ValueError("fitting labels must be strictly available before frozen cutoff")
    x, y = b.x.reshape(-1, len(FEATURES)), b.y.ravel()
    center, scale = x.mean(axis=0), x.std(axis=0, ddof=0)
    if (scale <= 1e-12).any():
        raise ValueError("degenerate declared feature; no hidden target-dependent preprocessing")
    z, response = (x - center) / scale, float(y.mean())
    reg = DESIGN["ridge_penalty_mean_squared_loss"]
    slope = np.linalg.solve(z.T @ z / len(y) + reg * np.eye(len(FEATURES)), z.T @ (y - response) / len(y))
    residual = float(np.max(np.abs(z.T @ (y - response - z @ slope) / len(y) - reg * slope)))
    if not np.isfinite(slope).all() or not np.isfinite(residual) or residual > 1e-10:
        raise ArithmeticError("independent ridge normal-equation witness differs")
    return Fit(
        b.domain,
        freeze,
        tuple(map(float, center)),
        tuple(map(float, scale)),
        response,
        tuple(map(float, slope)),
        _batch_digest(b),
        residual,
    )


def _predict(fit, b):
    if type(b) is not FeatureBatch:
        raise ValueError("prediction requires a feature-only block without labels")
    _validate_features(b)
    if (b.issue < fit.freeze).any():
        raise ValueError("cannot forecast issue before model freeze")
    z = (b.x - np.array(fit.center)) / np.array(fit.scale)
    out = fit.response_mean + z @ np.array(fit.slopes)
    if not np.isfinite(out).all():
        raise ArithmeticError("nonfinite forecast")
    return out


def _measure(y, pred):
    if y.shape != pred.shape or not y.size or not np.isfinite(y).all() or not np.isfinite(pred).all():
        raise ValueError("forecast and outcome support mismatch")
    # Equal-weight assets within common issue, then equal-weight issues.
    e = (pred - y) * 10000
    return {
        "issues": len(y),
        "asset_issue_rows": int(y.size),
        "mean_squared_error_bp2": float(np.mean(np.mean(e * e, axis=1))),
        "rmse_bp": float(np.sqrt(np.mean(np.mean(e * e, axis=1)))),
        "mae_bp": float(np.mean(np.mean(np.abs(e), axis=1))),
        "signed_forecast_bias_bp": float(np.mean(np.mean(e, axis=1))),
        "direction_accuracy_including_exact_zero": float(
            np.mean(np.mean(np.sign(pred) == np.sign(y), axis=1))
        ),
    }


def _paired(y, a, b):
    if (
        y.shape != a.shape
        or y.shape != b.shape
        or not y.size
        or not all(np.isfinite(v).all() for v in (y, a, b))
    ):
        raise ValueError("paired forecast and outcome support mismatch")
    d = np.mean(((a - y) * 10000) ** 2 - ((b - y) * 10000) ** 2, axis=1)
    return {
        "mean_issue_paired_squared_loss_difference_bp2": float(d.mean()),
        "issues_a_lower_loss": int((d < 0).sum()),
        "issues_equal_loss": int((d == 0).sum()),
        "issues_a_higher_loss": int((d > 0).sum()),
        "issues": len(d),
        "scope": "descriptive paired issue averages; overlapping history and cross-asset dependence, no iid inference",
    }


def _support(b, withheld=()):
    return {
        "issues": len(b.issue),
        "assets": len(b.assets),
        "asset_issue_rows": int(b.y.size),
        "first_issue": _z(b.issue[0]),
        "last_issue": _z(b.issue[-1]),
        "last_feature_observed": _z(b.feature_observed[-1]),
        "last_label_observed": _z(b.label_observed[-1]),
        "unresolved_at_freeze_issue_labels": list(withheld),
        "batch_sha256": _batch_digest(b),
    }


def _direction(source, target, *, portable=None):
    if source.domain == target.domain or set(source.assets) & set(target.assets):
        raise ValueError("distinct declared source/target domains and asset axes required")
    src, sp = _fit_block(source, _t("source_fit_start"), _t("source_freeze"))
    cal, cp = _fit_block(target, _t("target_calibration_start"), _t("target_freeze"))
    ev = _eval_block(target)
    source_model = _fit(src, _t("source_freeze"))
    # No target dataset is ever passed to the source fit. Target adaptation
    # is contextually separate and only a constant prior residual correction.
    cal_predictions = _predict(source_model, _features(cal))
    offset = float((cal.y - cal_predictions).mean())
    native_model = _fit(cal, _t("target_freeze"))
    target_features = _features(ev)
    shape = target_features.x.shape[:2]
    zero_shot = _predict(source_model, target_features)
    predictions = {
        "zero_return": np.zeros(shape),
        "target_prior_asset_mean": np.broadcast_to(cal.y.mean(axis=0), shape),
        "source_only_ridge_zero_shot": zero_shot,
        "source_frozen_plus_target_prior_intercept": zero_shot + offset,
        "target_only_ridge": _predict(native_model, target_features),
    }
    if list(predictions) != DESIGN["models"]:
        raise ArithmeticError("fixed comparator set differs")
    if portable is not None:
        portable.update({
            "source_domain": source.domain, "target_domain": target.domain,
            "source_fit_scaled_sha256": _portable_batch(src),
            "target_calibration_scaled_sha256": _portable_batch(cal),
            "target_evaluation_scaled_sha256": _portable_batch(ev),
            "evaluation_features_scaled_sha256": _portable_batch(target_features, labels=False),
            "prediction_scaled_sha256": {k: _array_witness(v) for k, v in predictions.items()},
        })
    days = (ev.label_end - ev.issue).days.to_numpy()
    metrics = {}
    for k, v in predictions.items():
        metrics[k] = {
            "same_support": _measure(ev.y, v),
            "by_interval_calendar_days": {
                str(d): _measure(ev.y[days == d], v[days == d]) for d in sorted(set(days))
            },
            "prediction_sha256": sha(
                {
                    "feature_support_sha256": _batch_digest(target_features, labels=False),
                    "forecast": v.tolist(),
                }
            ),
        }
    pairs = {}
    for first, second in (
        ("source_only_ridge_zero_shot", "zero_return"),
        ("source_only_ridge_zero_shot", "target_prior_asset_mean"),
        ("source_only_ridge_zero_shot", "target_only_ridge"),
        ("source_frozen_plus_target_prior_intercept", "source_only_ridge_zero_shot"),
    ):
        a, b = predictions[first], predictions[second]
        pair = _paired(ev.y, a, b)
        pair["by_interval_calendar_days"] = {
            str(d): _paired(ev.y[days == d], a[days == d], b[days == d]) for d in sorted(set(days))
        }
        months = ev.issue.strftime("%Y-%m")
        pair["by_issue_month"] = {
            month: _paired(ev.y[months == month], a[months == month], b[months == month])
            for month in sorted(set(months))
        }
        for partition in ("by_interval_calendar_days", "by_issue_month"):
            groups = pair[partition].values()
            count = sum(v["issues"] for v in groups)
            average = (
                sum(v["mean_issue_paired_squared_loss_difference_bp2"] * v["issues"] for v in groups) / count
            )
            if count != pair["issues"] or not np.isclose(
                average, pair["mean_issue_paired_squared_loss_difference_bp2"], rtol=1e-12, atol=1e-9
            ):
                raise ArithmeticError("paired issue partition fails exact-support reconciliation")
        pairs[first + "__minus__" + second] = pair
    return {
        "source_domain": source.domain,
        "target_domain": target.domain,
        "source_fit": _support(src, sp),
        "target_calibration": _support(cal, cp),
        "target_evaluation": _support(ev),
        "evaluation_feature_support_sha256": _batch_digest(target_features, labels=False),
        "source_only_model": source_model.receipt(),
        "target_only_model": native_model.receipt(),
        "target_adaptation": {
            "method": "constant mean target-prior residual; unchanged source scaling and slopes",
            "target_calibration_sha256": _batch_digest(cal),
            "source_model_sha256": source_model.receipt()["model_sha256"],
            "offset_fraction": offset,
            "freeze": _z(_t("target_freeze")),
        },
        "target_prior_asset_means": dict(zip(cal.assets, map(float, cal.y.mean(axis=0)), strict=True)),
        "metrics": metrics,
        "paired_comparisons": pairs,
    }


def audit(equity_raw, crypto_raw):
    common = _calendar()
    e, ec = _examples("equity_sectors", _admit_panel(equity_raw, "equity_sectors"), common)
    c, cc = _examples("crypto_majors", _admit_panel(crypto_raw, "crypto_majors"), common)
    if not e.issue.equals(c.issue) or not e.label_end.equals(c.label_end):
        raise ArithmeticError("common horizon differs across domains")
    portable_directions = [{}, {}]
    body = {
        "schema": SCHEMA,
        "scope": "already examined published synthetic returns; chronology and transfer method only",
        "pins": PINS,
        "frozen_design": DESIGN,
        "calendar_support": {
            "endpoint_count": len(common),
            "interval_count": len(common) - 1,
            "equity_native_returns_compounded": sum(ec),
            "crypto_native_returns_compounded": sum(cc),
            "intervals_multiple_calendar_days": int(((common[1:] - common[:-1]).days > 1).sum()),
            "native_to_common_log_wealth_reconciliation_passed": True,
        },
        "directions": [_direction(e, c, portable=portable_directions[0]),
                       _direction(c, e, portable=portable_directions[1])],
        "limitations": [
            "No actual as-issued clocks, common currency, prices, market access, market return or deployment evidence.",
            "Both published panels are known generated data; date splits are fixed descriptive methodology, not independently preregistered or untouched holdout.",
            "The target adaptation and target-native baselines use only the separate prior target calibration block; no pooled cross-market training.",
            "Forecast score is not investment performance, net utility, actual execution, or evidence of transferable edge.",
            "Issue/asset errors are dependent; report paired descriptive differences without an independent-row significance claim.",
        ],
        "actual_market_transfer_validated": False,
    }
    witness = {
        "schema": PORTABLE_SCHEMA, "quantization": PORTABLE_PRECISION,
        "quantized_array_support": portable_directions,
        "quantized_summary_sha256": sha(_portable_summary(body)),
    }
    return {**body, "receipt_sha256": sha(body),
            "reproducibility": {"raw_receipt_scope": "exact runtime-dependent v1 body bytes, excludes this extension",
                                "numpy_version": np.__version__, "pandas_version": pd.__version__,
                                "portable_numeric_witness": witness,
                                "portable_numeric_witness_sha256": sha(witness)}}
