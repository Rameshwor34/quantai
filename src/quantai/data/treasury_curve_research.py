"""Local Treasury exact-maturity nominal-real curve and bill convention diagnostic."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from quantai.data import treasury_macro as tsy
from quantai.paper.journal import _checked_local_path

CORE = (5, 7, 10, 20)
FULL = (*CORE, 30)
# Known provider methodological transitions, not data-selected breakpoints.
WINDOWS = (
    ("2003-2008-11", date(2003, 1, 1), date(2008, 11, 30)),
    ("2008-12-2021-12-05", date(2008, 12, 1), date(2021, 12, 5)),
    ("2021-12-06-2024", date(2021, 12, 6), date(2024, 12, 31)),
)
MIN_N = 30


def quote_bp(value: Decimal | None) -> int | None:
    if value is None:
        return None
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("finite Decimal yield quotation required")
    ticks = Fraction(value) * 100
    if ticks.denominator != 1:
        raise ValueError("source quotation not whole basis points")
    return int(ticks)


def curve_at(nominal: dict, real: dict, day: date, maturities: tuple[int, ...]) -> dict | None:
    if maturities not in ((5,), (7,), (10,), (20,), (30,), CORE, FULL):
        raise ValueError("unsupported maturity cohort")
    n, r = nominal.get(day), real.get(day)
    if n is None or r is None:
        return None
    nv = [quote_bp(n.get(f"{m} Yr")) for m in maturities]
    rv = [quote_bp(r.get(f"{m} YR")) for m in maturities]
    if any(x is None for x in (*nv, *rv)):
        return None
    spreads = [a-b for a, b in zip(nv, rv, strict=True)]
    result = {f"nominal_{m}y": a for m, a in zip(maturities, nv, strict=True)}
    result.update({f"real_{m}y": a for m, a in zip(maturities, rv, strict=True)})
    result.update({f"spread_{m}y": a for m, a in zip(maturities, spreads, strict=True)})
    if len(maturities) > 1:
        for i, j in zip(range(len(maturities)-1), range(1, len(maturities)), strict=True):
            label = f"{maturities[j]}y_minus_{maturities[i]}y"
            ns, rs, ss = nv[j]-nv[i], rv[j]-rv[i], spreads[j]-spreads[i]
            if ns-rs != ss:
                raise ValueError("slope decomposition failed")
            result.update({f"nominal_{label}": ns, f"real_{label}": rs, f"spread_{label}": ss})
        # Exact long-end endpoint decomposition, not a fitted curve.
        label = "endpoint"
        ns, rs, ss = nv[-1]-nv[0], rv[-1]-rv[0], spreads[-1]-spreads[0]
        if ns-rs != ss:
            raise ValueError("endpoint slope decomposition failed")
        result.update({f"nominal_{label}": ns, f"real_{label}": rs, f"spread_{label}": ss})
    return result


def sign(v: int) -> int:
    return int(v > 0) - int(v < 0)


def bill_at(nominal: dict, bill: dict, day: date) -> dict | None:
    n, b = nominal.get(day), bill.get(day)
    if n is None or b is None:
        return None
    ten = quote_bp(n.get("10 Yr"))
    if ten is None:
        return None
    result = {}
    for weeks, month in ((13, "3 Mo"), (26, "6 Mo")):
        discount = quote_bp(b.get(f"{weeks} WEEKS BANK DISCOUNT"))
        coupon = quote_bp(b.get(f"{weeks} WEEKS COUPON EQUIVALENT"))
        proxy = quote_bp(n.get(month))
        if any(x is None for x in (discount, coupon, proxy)):
            return None
        h = f"{weeks}w"
        result.update({f"{h}_coupon_minus_discount": coupon-discount,
                       f"{h}_coupon_minus_nominal_month_proxy": coupon-proxy,
                       f"{h}_discount_minus_nominal_month_proxy": discount-proxy,
                       f"10y_minus_{h}_coupon": ten-coupon,
                       f"10y_minus_{h}_discount": ten-discount,
                       f"10y_minus_{h}_nominal_month_proxy": ten-proxy})
    return result


def nearest_rank(values: list[int], p: int) -> int:
    if p not in (5, 50, 95) or not values:
        raise ValueError("fixed nonempty quantile required")
    return sorted(values)[(len(values)*p+99)//100-1]


def summary(values: list[int]) -> dict:
    if len(values) < MIN_N:
        return {"count": len(values), "suppressed": True}
    return {"count": len(values), "suppressed": False,
            "negative": sum(v < 0 for v in values),
            "zero": sum(v == 0 for v in values),
            "mean_bp_rounded": round(Fraction(sum(values), len(values))),
            "mean_absolute_bp_rounded": round(Fraction(sum(abs(v) for v in values), len(values))),
            "nearest_rank_p05_bp": nearest_rank(values, 5),
            "nearest_rank_p50_bp": nearest_rank(values, 50),
            "nearest_rank_p95_bp": nearest_rank(values, 95)}


def summarize_curve(rows: list[tuple[date, dict]], maturities: tuple[int, ...]) -> dict:
    n = len(rows)
    if n < MIN_N:
        return {"labels": n, "suppressed": True}
    result = {"labels": n, "suppressed": False,
              "fields": {k: summary([v[k] for _, v in rows]) for k in sorted(rows[0][1])}}
    if len(maturities) > 1:
        shapes = {}
        for family in ("nominal", "real", "spread"):
            shape = dict.fromkeys(("nonfalling_some_rising", "nonrising_some_falling",
                                   "flat", "mixed"), 0)
            for _, v in rows:
                levels = [v[f"{family}_{m}y"] for m in maturities]
                moves = [b-a for a, b in zip(levels[:-1], levels[1:], strict=True)]
                key = ("flat" if all(x == 0 for x in moves) else
                       "nonfalling_some_rising" if all(x >= 0 for x in moves) else
                       "nonrising_some_falling" if all(x <= 0 for x in moves) else "mixed")
                shape[key] += 1
            shapes[family] = shape
        result["curve_shape_counts"] = shapes
        result["exact_slope_decomposition_all_labels"] = True
    return result


def summarize_bill(rows: list[tuple[date, dict]]) -> dict:
    n = len(rows)
    if n < MIN_N:
        return {"labels": n, "suppressed": True}
    result = {"labels": n, "suppressed": False,
              "fields": {k: summary([v[k] for _, v in rows]) for k in sorted(rows[0][1])}}
    result["inversion_sign_disagreement"] = {
        f"{w}w": {
            "coupon_vs_discount": sum(sign(v[f"10y_minus_{w}w_coupon"]) != sign(v[f"10y_minus_{w}w_discount"])
                                      for _, v in rows),
            "coupon_vs_nominal_month_proxy": sum(
                sign(v[f"10y_minus_{w}w_coupon"]) != sign(v[f"10y_minus_{w}w_nominal_month_proxy"])
                for _, v in rows),
            "discount_vs_nominal_month_proxy": sum(
                sign(v[f"10y_minus_{w}w_discount"]) != sign(v[f"10y_minus_{w}w_nominal_month_proxy"])
                for _, v in rows),
        } for w in (13, 26)
    }
    return result


def changes(rows: list[tuple[date, dict]], common_axes: tuple[set, ...], field: str) -> dict:
    # Each source predecessor must match, including labels with missing values.
    # First observation of every methodological window cannot use prior window.
    predecessors = []
    for axis in common_axes:
        labels = sorted(axis)
        predecessors.append(dict(zip(labels[1:], labels[:-1], strict=True)))
    values = []
    gap_or_predecessor_rejections = 0
    for (a, x), (b, y) in zip(rows[:-1], rows[1:], strict=True):
        if not 1 <= (b-a).days <= 4 or any(p.get(b) != a for p in predecessors):
            gap_or_predecessor_rejections += 1
        else:
            values.append(y[field]-x[field])
    return {"candidate_pairs": max(len(rows)-1, 0),
            "gap_or_predecessor_rejections": gap_or_predecessor_rejections,
            "changes": summary(values)}


def leave_year_out(rows: list[tuple[date, dict]], field: str) -> dict:
    years = sorted({d.year for d, _ in rows})
    values = []
    for year in years:
        subset = [v[field] for d, v in rows if d.year != year]
        if len(subset) >= MIN_N:
            values.append(round(Fraction(sum(subset), len(subset))))
    return {"calendar_years": len(years), "range_mean_bp":
            [min(values), max(values)] if len(values) == len(years) and len(years) >= 2 else None}


def study(nominal: dict, real: dict, bill: dict) -> dict:
    na, ra, ba = set(nominal), set(real), set(bill)
    result = {}
    for label, low, high in WINDOWS:
        nd = sorted(d for d in na if low <= d <= high)
        rd = sorted(d for d in ra if low <= d <= high)
        bd = sorted(d for d in ba if low <= d <= high)
        axis = sorted(set(nd) & set(rd))
        per_maturity = {}
        for m in FULL:
            rows = [(d, v) for d in axis if (v := curve_at(nominal, real, d, (m,))) is not None]
            per_maturity[str(m)] = {"same_maturity_complete": summarize_curve(rows, (m,)),
                                    "missing_one_or_both_quotes_on_common_dates": len(axis)-len(rows)}
        core = [(d, v) for d in axis if (v := curve_at(nominal, real, d, CORE)) is not None]
        full = [(d, v) for d in axis if (v := curve_at(nominal, real, d, FULL)) is not None]
        core_on_full = [(d, curve_at(nominal, real, d, CORE)) for d, _ in full]
        if len(full) > len(core) or any(v is None for _, v in core_on_full):
            raise ValueError("curve cohort nesting failed")
        bill_axis = sorted(set(nd)&set(bd))
        bills = [(d, v) for d in bill_axis if (v := bill_at(nominal, bill, d)) is not None]
        result[label] = {
            "date_coverage": {"nominal": len(nd), "real": len(rd), "bill": len(bd),
                              "nominal_real_intersection": len(axis),
                              "nominal_bill_intersection": len(bill_axis)},
            "maturity_specific": per_maturity,
            "core_5_7_10_20y": summarize_curve(core, CORE),
            "full_5_7_10_20_30y": summarize_curve(full, FULL),
            "core_metrics_restricted_to_full_support": summarize_curve(core_on_full, CORE),
            "full_curve_spread_10y_adjacent_change": changes(full, (na, ra), "spread_10y"),
            "core_curve_spread_10y_adjacent_change": changes(core, (na, ra), "spread_10y"),
            "core_spread_10y_leave_year_out": leave_year_out(core, "spread_10y"),
            "full_spread_10y_leave_year_out": leave_year_out(full, "spread_10y"),
            "bill_convention_common": summarize_bill(bills),
            "bill_missing_quote_on_common_dates": len(bill_axis)-len(bills),
        }
    return result


def receipt_bytes(root: Path) -> bytes:
    root = Path(root)
    for file in ("source_receipt.json", *(s.filename for s in tsy.SOURCES)):
        _checked_local_path(root / file, exists=True)
    data = tsy.load_pinned_sources(root)
    result = {
        "schema": "quantai-treasury-curve-bill-research-v1",
        "status": "latest-capture research-only local descriptive evidence",
        "source": {"metadata": tsy.METHODOLOGY_URL, "archive": tsy.ARCHIVE_URL,
                   "real": tsy.REAL_URL, "bill": tsy.BILL_URL,
                   "receipt_sha256": tsy.RECEIPT_SHA256,
                   "archives": {s.key: s.expected_receipt for s in tsy.SOURCES},
                   "rights": "conditional-review"},
        "protocol": {
            "windows": [[k, a.isoformat(), b.isoformat()] for k, a, b in WINDOWS],
            "provider_method_boundaries": ["2008-12-01 real TIPS knot point change",
                                           "2021-12-06 monotone convex replacing Hermite"],
            "exact_maturity_years_core": list(CORE), "exact_maturity_years_full": list(FULL),
            "all_leg_same_date_no_interpolation": True,
            "unit": "basis points of quoted annual yield; not holding-period return",
            "spread_definition": "nominal minus real matched maturity par yield quotation, NOT exact spot breakeven or expected inflation",
            "slope_identity": "nominal slope - real slope = spread slope",
            "bill_comparison": "13/26 week bank discount vs coupon-equivalent and approximate 3/6 month nominal par yield proxy; not exact maturity/instrument equivalence",
            "quantiles": "discrete nearest rank, 5/50/95 percent; no interpolation",
            "minimum_labels_per_summary": MIN_N, "rounding": "rational mean rounded nearest ties even integer bp",
            "adjacent_change": "both original source predecessors match, <=4 calendar days, never across method boundary",
            "sensitivity": "maturity-specific vs core vs full and core restricted to full; leave-one-calendar-year-out range; not a CI",
        },
        "results": study(data["nominal"].rows, data["real"].rows, data["bill"].rows),
        "limitations": ["historical release clocks and archived vintages not established",
                        "provider methodology transitions and sample composition changes confound period comparisons",
                        "nominal-real spread contains inflation compensation, liquidity/risk premia and curve construction effects; cannot decompose from these quotes",
                        "bill convention differences not a liquidity measure, transaction costs or arbitrage",
                        "no independently verified market calendar, duration, executable price, total return or causal inference"],
        "claims": {"market_prediction": False, "as_issued_vintage": False, "expected_inflation_estimated": False,
                   "liquidity_estimated": False, "commercial_clearance": False, "actual_orders": False,
                   "investment_recommendation": False, "raw_rows_exported": False},
    }
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()
    result["aggregate_sha256"] = hashlib.sha256(raw).hexdigest()
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()+b"\n"
