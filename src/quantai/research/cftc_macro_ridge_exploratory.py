"""Exploratory fixed Treasury slope extension to an already-examined CFTC OI baseline."""
from __future__ import annotations

import hashlib
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.data import cftc_current_bridge as ccurrent
from quantai.data import cftc_oi_ridge as ridge
from quantai.data import cftc_position_panel as history
from quantai.data import cftc_position_source as base
from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path
from quantai.research import treasury_current_coverage as current

LAG, AGE = 2, 10
FEATURE = "US_10y_minus_2y_nominal_par_slope_div10"
NAMES = ("zero", "persistence", "rolling_mean", "no_macro_ridge", "macro_ridge")


class SlopeContext:
    def __init__(self, nominal: dict[date, dict]):
        if not nominal:
            raise ValueError("nonempty nominal quote source required")
        self.nominal = nominal
        self.labels = tuple(sorted(nominal))
        self.clocks = tuple(datetime.combine(d+timedelta(days=LAG), time.min, tsy.NY).astimezone(UTC)
                            for d in self.labels)

    def lookup(self, issue: datetime) -> tuple[str, int | None]:
        if issue.utcoffset() != timedelta(0):
            raise ValueError("explicit UTC issue required")
        pos = bisect_left(self.clocks, issue)-1
        if pos < 0:
            return "no_prior_quote", None
        d = self.labels[pos]
        local = issue.astimezone(tsy.NY).date()
        if d > local or self.clocks[pos] >= issue:
            raise ValueError("lookahead")
        if local > self.labels[-1]:
            return "outside_nominal_archive", None
        if (local-d).days > AGE:
            return "stale_latest_quote", None
        q = self.nominal[d]
        low, high = (q.get(k) for k in ("2 Yr", "10 Yr"))
        if low is None or high is None:
            return "missing_selected_tenor", None
        if any(not isinstance(v, Decimal) or not v.is_finite() for v in (low, high)):
            raise ValueError("nonfinite nominal quote")
        return "supported", round(Fraction(high-low) * ridge.X_SCALE / 10)


@dataclass(frozen=True)
class Extended:
    original: ridge.Example
    slope: int


def vector(e: Extended) -> tuple[int, ...]:
    if type(e.slope) is not int or len(e.original.x) != len(ridge.FEATURES):
        raise ValueError("feature identity/arity")
    return (ridge.X_SCALE, *e.original.x, e.slope)


def fit_macro(examples: list[Extended]) -> tuple[Fraction, ...] | None:
    if len(examples) < ridge.MIN_TRAIN:
        return None
    orig = [e.original for e in examples]
    if (len({e.day for e in orig}) != len(orig) or len({e.code for e in orig}) != 1
            or any(not 2019 <= e.day.year <= 2022 for e in orig)):
        raise ValueError("invalid macro training cohort")
    n, width = len(examples), len(ridge.FEATURES)+2
    xs = [vector(e) for e in examples]
    ys = [Fraction(e.y*ridge.X_SCALE, 10*ridge.SCALE) for e in orig]
    gram = []
    for i in range(width):
        row = [Fraction(sum(x[i]*x[j] for x in xs)) +
               (ridge.LAMBDA*n*ridge.X_SCALE**2 if i == j and i > 0 else 0) for j in range(width)]
        row.append(sum((x[i]*y for x, y in zip(xs, ys, strict=True)), Fraction()))
        gram.append(row)
    for i in range(width):
        pivot = next((j for j in range(i, width) if gram[j][i] != 0), None)
        if pivot is None:
            raise ValueError("singular macro normal equation")
        gram[i], gram[pivot] = gram[pivot], gram[i]
        p = gram[i][i]
        gram[i] = [v/p for v in gram[i]]
        for j in range(width):
            if j != i:
                a = gram[j][i]
                gram[j] = [v-a*w for v, w in zip(gram[j], gram[i], strict=True)]
    return tuple(g[-1] for g in gram)


def predict_macro(e: Extended, beta: tuple[Fraction, ...]) -> int:
    x = vector(e)
    if len(x) != len(beta):
        raise ValueError("invalid macro model arity")
    p = sum((b*v for b, v in zip(beta, x, strict=True)), Fraction())
    return round(p*10*ridge.SCALE/ridge.X_SCALE)


def evaluate(items: list[Extended], baseline: tuple | None, macro: tuple | None) -> dict:
    if len(items) < ridge.MIN_EVAL or baseline is None or macro is None:
        return {"targets": len(items), "suppressed": True}
    if len({e.original.day for e in items}) != len(items) or len({e.original.code for e in items}) != 1:
        raise ValueError("invalid paired evaluation")
    errors = []
    for e in items:
        p = e.original
        errors.append((p.day, (abs(p.y), abs(p.y-p.persistence), abs(p.y-p.rolling),
                              abs(p.y-ridge.predict(p, baseline)), abs(p.y-predict_macro(e, macro)))))
    n = len(errors)
    totals = [sum(err[i] for _, err in errors) for i in range(len(NAMES))]
    quarters = {(d.year, (d.month-1)//3+1) for d, _ in errors}
    sensitivity = {}
    for i, name in enumerate(NAMES[:-1]):
        deltas = []
        for q in sorted(quarters):
            subset = [e[-1]-e[i] for d, e in errors if (d.year,(d.month-1)//3+1) != q]
            if len(subset) >= ridge.MIN_EVAL:
                deltas.append(round(Fraction(sum(subset), len(subset))))
        sensitivity[name] = [min(deltas), max(deltas)] if len(quarters) >= 2 and len(deltas) == len(quarters) else None
    return {"targets": n, "suppressed": False,
            "mae_ticks": {k: round(Fraction(v, n)) for k,v in zip(NAMES, totals, strict=True)},
            "macro_minus_comparator_error_total_ticks": {k: totals[-1]-v for k,v in zip(NAMES[:-1], totals[:-1], strict=True)},
            "macro_win_tie_loss_vs_no_macro": [sum((e[-1] < e[-2]) for _,e in errors),
                                             sum((e[-1] == e[-2]) for _,e in errors),
                                             sum((e[-1] > e[-2]) for _,e in errors)],
            "leave_one_calendar_quarter_out_delta_ticks_range": sensitivity, "calendar_quarters": len(quarters)}


def study(rows: list[base.Row], axes: dict, ctx: SlopeContext) -> dict:
    if set(axes) != set(ridge.YEARS):
        raise ValueError("unexpected CFTC years")
    panels = defaultdict(dict)
    for r in rows:
        if r.code in ridge.CODES:
            if r.day in panels[r.code]:
                raise ValueError("duplicate CFTC contract date")
            panels[r.code][r.day] = r
    if set(panels) != set(ridge.CODES):
        raise ValueError("missing selected CFTC contract")
    coverage, features, models = {}, {}, {}
    for code in ridge.CODES:
        identities = {(r.identity,r.units) for d,r in panels[code].items() if d.year <= 2022 and not any(r.errors)}
        if len(identities) != 1:
            raise ValueError("ambiguous training identity")
        identity = next(iter(identities))
        coverage[code] = {}
        supported = {}
        for y in ridge.YEARS:
            status_counts = Counter()
            for d in axes[y]:
                item = panels[code].get(d)
                if item is not None and (item.identity,item.units) != identity:
                    status_counts["native_unseen_training_identity"] += 1
                    continue
                status, e = ridge.example(panels[code], d)
                if e is None:
                    status_counts["native_"+status] += 1
                    continue
                status, slope = ctx.lookup(datetime.combine(d, time.min, UTC))
                status_counts["macro_"+status] += 1
                if slope is not None:
                    supported[d] = Extended(e, slope)
            coverage[code][str(y)] = dict(status_counts)
        features[code] = supported
        train = [e for d,e in sorted(supported.items()) if d.year <= 2022]
        models[code] = (ridge.fit([e.original for e in train]), fit_macro(train))
    out = {}
    for label, years in (("2023_untuned_validation", (2023,)), ("2024", (2024,)), ("2025", (2025,)),
                         ("2026_partial", (2026,)), ("2024_26_already_examined", (2024,2025,2026))):
        available = {c: {d for d in features[c] if d.year in years} for c in ridge.CODES}
        four = set.intersection(*available.values())
        core = set.intersection(*(available[c] for c in history.CORE))
        result = {"four_common_targets": len(four), "core_common_targets": len(core), "contracts": {}}
        for c in ridge.CODES:
            vals = features[c]
            modes = {"per_contract": available[c], "four_common": four}
            if c in history.CORE:
                modes["core_common"] = core
            result["contracts"][c] = {k: evaluate([vals[d] for d in sorted(v)], *models[c]) for k,v in modes.items()}
        out[label] = result
    return {"coverage": coverage,
            "matched_training": {c: {"targets": sum(d.year<=2022 for d in features[c]),
                                      "both_models_fitted": all(m is not None for m in models[c])} for c in ridge.CODES},
            "evaluation": out}


def receipt_bytes(historical_root: Path, cftc_root: Path, old_root: Path, treasury_root: Path) -> bytes:
    bridge = hashlib.sha256(ccurrent.receipt_bytes(cftc_root, historical_root)).hexdigest()
    if bridge != ridge.CURRENT_REFERENCE_PIN:
        raise ValueError("CFTC bridge pin changed")
    rows, axes = [], {}
    for y in ridge.YEARS:
        if y <= 2024:
            s = history.spec(y)
            rows.extend(history.parse_year(base.pinned(historical_root/s.file,s.sha,4_000_000),y))
            axes[y] = history.axis(y)
        else:
            s = ccurrent.spec(y)
            rows.extend(ccurrent.parse_archive(base.pinned(cftc_root/s.file,s.sha,4_000_000),y))
            axes[y] = ccurrent.axis(y)
    for name in ("source_receipt.json", *(s.filename for s in tsy.SOURCES)):
        _checked_local_path(old_root/name, exists=True)
    old = tsy.load_pinned_sources(old_root)
    values, metadata = current.load(treasury_root)
    nominal, _, boundary = current.combine(old, values)
    result = {
        "schema": "quantai-cftc-macro-ridge-exploratory-v1",
        "classification": "posthoc exploratory retrospective OI change benchmark extension; previous dates already examined",
        "sources": {"CFTC_bridge_sha256": bridge, "Treasury_archive_receipt_sha256": tsy.RECEIPT_SHA256,
                    "Treasury_current_receipt_sha256": current.RECEIPT_SHA, "Treasury_current_pin_count": len(metadata),
                    "Treasury_boundary": boundary, "rights": "conditional local research only"},
        "protocol": {"train_years": [2019,2020,2021,2022], "validation": 2023,
                     "evaluation": [2024,2025,2026], "no_tuning": True,
                     "historical_preregistration": False, "previous_holdout_already_examined": True,
                     "original_identity_guard": "posthoc original revision excluding unseen trained identity",
                     "target": "weekly open interest percentage change; exact Tuesday chain; latest feature row d-14, lag8 strict prior",
                     "added_feature": FEATURE, "macro_quote_units": "annual par percent slope divided by 10 percentage points",
                     "macro_availability_proxy": "latest prior nominal date + 2 NY calendar days at local midnight, strict before Tuesday 00 UTC; max age10 local days; no fallback",
                     "fixed_lambda": "1", "unpenalized_intercept": True, "exact_rational_fit": True,
                     "matched_train_and_evaluation_support": True, "min_train": ridge.MIN_TRAIN, "min_eval": ridge.MIN_EVAL,
                     "target_ticks_per_percentage_point": ridge.SCALE, "loss": "MAE, not returns",
                     "leave_one_quarter_out": "descriptive paired mean error delta range, not confidence interval"},
        "results": study(rows,axes,SlopeContext(nominal)),
        "limitations": ["2024-26 examined in prior work, no pristine holdout, feature fixed only before this extension",
                        "as-issued data availability unknown; exact source capture after all tested weeks",
                        "nominal annual quoted rates not realized returns", "no pooling of contract units or claim of significance",
                        "no causal attribution or trade decision; no coefficients or per-target rows exported"],
        "claims": {"actual_data": True, "historical_as_issued_verified": False, "pristine_holdout": False,
                   "forecast_edge_verified": False, "price_return_prediction": False, "actual_orders": False,
                   "commercial_clearance": False, "raw_rows_exported": False},
    }
    raw=json.dumps(result,sort_keys=True,separators=(",", ":"),ensure_ascii=True,allow_nan=False).encode()
    result["aggregate_sha256"]=hashlib.sha256(raw).hexdigest()
    return json.dumps(result,sort_keys=True,separators=(",", ":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
