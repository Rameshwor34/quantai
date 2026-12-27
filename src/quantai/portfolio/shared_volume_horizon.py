"""Private, dated, whole-share volume-day proxy. No orders or executable claims."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction

from quantai.data import private_market_ohlcv as market
from quantai.data import private_session_ledger as sessions

SCHEMA = "quantai-shared-share-volume-horizon-v1"
WINDOW = 21
MAX_PLAN_BYTES = 64 * 1024
MAX_POSITIONS = 128
# Separate fixed scenarios. Not calibrated capacity/market-impact estimates.
SCENARIOS = (
    ("reference_mean_at_5pct", "mean", Fraction(1, 20)),
    ("conservative_min_at_5pct", "min", Fraction(1, 20)),
    ("stress_min_at_2_5pct", "min", Fraction(1, 40)),
    ("severe_min_at_1_25pct", "min", Fraction(1, 80)),
)


def _plan(blob: bytes, pin: str):
    market._pin(blob, pin, MAX_PLAN_BYTES)
    try:
        raw = json.loads(blob.decode("ascii"), object_pairs_hook=market._object,
                         parse_constant=market._bad)
    except (ValueError, UnicodeDecodeError, RecursionError) as exc:
        raise ValueError("invalid private volume horizon plan") from exc
    doc = market._keys(raw, {"schema", "scope", "share_basis", "as_of_utc",
                            "positions_observed_at_utc", "window_first_label",
                            "window_last_label", "positions"})
    market.require(doc["schema"] == SCHEMA
                   and doc["scope"] in ("generated_only", "private_authorized_research")
                   and doc["share_basis"] == "caller_declared_same_native_share_basis_unverified",
                   "explicit local-only scope and compatible share-basis declaration required")
    cutoff = market._stamp(doc["as_of_utc"])
    observed = market._stamp(doc["positions_observed_at_utc"])
    first, last = sessions._day(doc["window_first_label"]), sessions._day(doc["window_last_label"])
    market.require(observed < cutoff <= observed + timedelta(days=1),
                   "position observation must be strictly prior and at most one day old")
    market.require(first <= last and (last-first).days < 62,
                   "bounded fixed label window required")
    positions = doc["positions"]
    market.require(type(positions) is list and 0 < len(positions) <= MAX_POSITIONS,
                   "bounded positions required")
    groups = defaultdict(list)
    seen = set()
    for obj in positions:
        row = market._keys(obj, {"position_id", "instrument", "direction", "shares"})
        pid, symbol = market._identifier(row["position_id"]), market._identifier(row["instrument"])
        market.require(pid not in seen and row["direction"] in ("long", "short")
                       and type(row["shares"]) is int and 0 < row["shares"] <= 10**12,
                       "unique position IDs and positive bounded whole shares required")
        seen.add(pid)
        groups[symbol].append(row)
    return doc, cutoff, first, last, groups


def _ceil_ratio(quantity: int, capacity: int) -> int | None:
    return (quantity+capacity-1)//capacity if capacity > 0 else None


def _fraction_text(value: Fraction) -> str:
    return str(value)


def review(
    source: bytes, ledger: bytes, plan: bytes, *,
    expected_source_sha256: str, expected_ledger_sha256: str, expected_plan_sha256: str,
) -> dict:
    """Private conditional volume horizon using pinned source, calendar and plan.

    Deliberately capture-only; historical first availability is not verified.
    Whole reported shares must share an independently reviewed native basis
    with the supplied hypothetical/owned quantity. Declaration is not proof.
    """
    doc, cutoff, first, last, groups = _plan(plan, expected_plan_sha256)
    panel = sessions.available_session_panel(
        source, ledger, expected_source_sha256=expected_source_sha256,
        expected_ledger_sha256=expected_ledger_sha256,
        as_of_utc=doc["as_of_utc"], clock="capture_only",
    )
    _, calendars, instruments, captured, calendar_capture = sessions._ledger(ledger)
    market.require(captured < cutoff and calendar_capture < cutoff,
                   "both pinned captures must be strictly prior to review")
    market.require(set(groups) <= set(instruments), "unknown position instrument")
    selected = defaultdict(list)
    for row in panel.rows:
        # A source bar with equality at cutoff is not prior evidence.
        if row.bar.declared_available_at < cutoff:
            selected[(row.bar.instrument, row.session_id)].append(row.bar)

    output = []
    for symbol, positions in sorted(groups.items()):
        inst = instruments[symbol]
        cal = calendars[inst.calendar]
        window = [s for s in cal if first <= s.label <= last]
        opened = [s for s in window if s.status == "open"]
        quantity = sum(p["shares"] for p in positions)
        support = {
            "instrument": symbol, "calendar_id": inst.calendar,
            "position_count": len(positions), "gross_shares": quantity,
            "long_shares": sum(p["shares"] for p in positions if p["direction"] == "long"),
            "short_shares": sum(p["shares"] for p in positions if p["direction"] == "short"),
            "expected_open_sessions": WINDOW, "declared_open_sessions": len(opened),
            "complete_prior_sessions": 0, "zero_volume_sessions": 0,
            "mean_reported_shares": None, "min_reported_shares": None,
            "scenarios": [], "status": None,
        }
        reasons = []
        if inst.volume_unit != "shares" or inst.price_basis != "raw_unadjusted":
            reasons.append("unsupported_native_share_basis")
        if (not window or window[0].label != first or window[-1].label != last
                or len(opened) != WINDOW):
            reasons.append("incomplete_declared_21_session_window")
        # Use the specified window; never reach backward to replace a gap.
        if opened and (opened[-1].closed >= cutoff or cutoff-opened[-1].closed > timedelta(days=7)):
            reasons.append("window_not_strictly_prior_or_stale")
        totals = []
        for day in opened:
            assert day.opened is not None and day.closed is not None
            expected = (day.closed-day.opened)//inst.step
            bars = selected[(symbol, day.session_id)]
            if day.closed >= cutoff or len(bars) != expected:
                continue
            if any(bar.volume.denominator != 1 for bar in bars):
                if "fractional_reported_shares" not in reasons:
                    reasons.append("fractional_reported_shares")
                continue
            volume = sum(int(bar.volume) for bar in bars)
            totals.append(volume)
        support["complete_prior_sessions"] = len(totals)
        support["zero_volume_sessions"] = sum(v == 0 for v in totals)
        if len(totals) != WINDOW:
            reasons.append("missing_or_late_session_volume")
        if reasons:
            support["status"] = "withheld"
            support["reasons"] = reasons
        else:
            mean = Fraction(sum(totals), WINDOW)
            minimum = Fraction(min(totals))
            support["mean_reported_shares"] = _fraction_text(mean)
            support["min_reported_shares"] = _fraction_text(minimum)
            support["status"] = "conditional_volume_proxy_only"
            support["reasons"] = []
            for name, statistic, participation in SCENARIOS:
                base = mean if statistic == "mean" else minimum
                capacity = int(base * participation)
                group_days = _ceil_ratio(quantity, capacity)
                separate = [_ceil_ratio(p["shares"], capacity) for p in positions]
                support["scenarios"].append({
                    "scenario": name, "volume_statistic": statistic,
                    "stipulated_volume_fraction": str(participation),
                    "capacity_whole_shares_per_volume_day": capacity,
                    "shared_gross_volume_days": group_days,
                    "naive_ignoring_shared_capacity_max_days": max(separate) if capacity else None,
                    "status": "finite_conditional_proxy" if capacity else "no_positive_capacity_under_scenario",
                })
        output.append(support)

    # Conditional maximum across distinct instruments only if every instrument
    # belongs to one declared calendar. Actual cross-instrument shared
    # venue, settlement, FX, borrow and desk constraints remain unknown.
    one_calendar = len({row["calendar_id"] for row in output}) == 1
    combined = []
    for name, _, _ in SCENARIOS:
        days = [next((s["shared_gross_volume_days"] for s in row["scenarios"]
                      if s["scenario"] == name), None) for row in output]
        combined.append({"scenario": name, "independent_instrument_parallel_volume_days":
                         max(days) if one_calendar and all(d is not None for d in days) else None})
    body = {
        "schema": "quantai-private-shared-share-volume-receipt-v1",
        "scope": doc["scope"], "window_first_label": first.isoformat(), "window_last_label": last.isoformat(),
        "as_of_utc": doc["as_of_utc"], "positions_observed_at_utc": doc["positions_observed_at_utc"],
        "clock": "capture_only_strictly_prior", "actual_as_issued_verified": False,
        "input_pins": {"source": expected_source_sha256, "ledger": expected_ledger_sha256,
                       "plan": expected_plan_sha256},
        "share_basis": doc["share_basis"], "instruments": output,
        "same_declared_calendar": one_calendar, "conditional_parallel": combined,
        "actual_liquidation_or_execution_supported": False,
    }
    body["body_sha256"] = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    return body
