"""Research-only finite OHLC path ambiguity for a fictional opening long position.

An observed trigger print is not a fill. Explicit scenario assumptions:
protective stop models a disposition at the first trigger print; take-profit
models a disposition at its fixed limit, with no price improvement. No
queue, spread, liquidity, slippage or actual event completeness is inferred.
"""

from __future__ import annotations


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected.split()):
        raise ValueError("unexpected exact record shape")


def _int(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 10**12:
        raise ValueError("invalid bounded integer")
    return value


def intrabar_outcome_bounds(spec):
    """Bound first-trigger modeled values from OHLC or a declared event tape.

    The thresholds and opening position are stipulated before the bar starts.
    The price grid is positive integer minor currency units per unit of the
    fictional security. Equal timestamps may have explicit distinct sequence
    indexes; the optional tape must reproduce open/high/low/close and be
    declared complete by the caller. Observation checks are consistency gates,
    not source authentication or execution guarantees.
    """
    _keys(spec, "scope decision_at bar_start bar_end bar_available_at evaluation_at bar position event_tape")
    if spec["scope"] != "fictional_long_intrabar_outcome":
        raise ValueError("fictional long-only scope required")
    decision, start, end, available, evaluation = (
        _int(spec[k]) for k in ("decision_at", "bar_start", "bar_end", "bar_available_at", "evaluation_at")
    )
    if not decision < start < end <= available <= evaluation:
        raise ValueError("invalid decision/bar/outcome availability clocks")

    bar, p = spec["bar"], spec["position"]
    _keys(bar, "open_minor high_minor low_minor close_minor")
    o, h, low, c = (_int(bar[k], 1) for k in ("open_minor", "high_minor", "low_minor", "close_minor"))
    if not low <= min(o, c) <= max(o, c) <= h:
        raise ValueError("inconsistent OHLC")
    _keys(p, "basis_minor_per_unit quantity stop_minor target_minor exit_fee_minor_per_unit")
    basis, quantity, stop, target = (
        _int(p[k], 1) for k in ("basis_minor_per_unit", "quantity", "stop_minor", "target_minor")
    )
    fee = _int(p["exit_fee_minor_per_unit"])
    if not stop < target:
        raise ValueError("stop must be below target")

    tape = spec["event_tape"]
    bounds = []

    def add(kind, lower, upper):
        exit_fee = 0 if kind == "mark_open_position" else fee
        bounds.append(
            {
                "outcome": kind,
                "modeled_value_minor_per_unit_min": lower,
                "modeled_value_minor_per_unit_max": upper,
                "pnl_minor_min": quantity * (lower - basis - exit_fee),
                "pnl_minor_max": quantity * (upper - basis - exit_fee),
            }
        )

    if tape is not None:
        _keys(tape, "complete_declared availability_at events")
        if tape["complete_declared"] is not True or not end <= _int(tape["availability_at"]) <= evaluation:
            raise ValueError("event tape completeness declaration or availability missing")
        events = tape["events"]
        if not isinstance(events, list) or not 1 <= len(events) <= 10000:
            raise ValueError("invalid event count")
        prices = []
        last = start
        for i, row in enumerate(events):
            _keys(row, "sequence event_at price_minor")
            sequence, timestamp, price = (
                _int(row["sequence"]),
                _int(row["event_at"]),
                _int(row["price_minor"], 1),
            )
            if sequence != i or not last <= timestamp < end:
                raise ValueError("invalid event order or clock")
            prices.append(price)
            last = timestamp
        if (prices[0], max(prices), min(prices), prices[-1]) != (o, h, low, c):
            raise ValueError("event tape OHLC does not reconcile")
        for price in prices:
            if price <= stop:
                add("stop", price, price)
                break
            if price >= target:
                add("target", target, target)
                break
        else:
            add("mark_open_position", c, c)
    elif o <= stop:
        # Opening trigger precedes every subsequent print, including a later high.
        add("stop", o, o)
    elif o >= target:
        add("target", target, target)
    else:
        # No invented continuous path: the first stop print can jump to the
        # session low, or be any supported price up to the stop. Both orders
        # are feasible whenever both thresholds lie inside this bar's extrema.
        if low <= stop:
            add("stop", low, stop)
        if h >= target:
            add("target", target, target)
        if not bounds:
            add("mark_open_position", c, c)

    return {
        "scope": spec["scope"],
        "possible_outcomes": bounds,
        "first_trigger_order_ambiguous": len(bounds) > 1,
        "stop_trigger_price_ambiguous": any(
            b["outcome"] == "stop"
            and b["modeled_value_minor_per_unit_min"] != b["modeled_value_minor_per_unit_max"]
            for b in bounds
        ),
        "pnl_minor_min": min(b["pnl_minor_min"] for b in bounds),
        "pnl_minor_max": max(b["pnl_minor_max"] for b in bounds),
        "all_outcomes_modeled_exit": all(b["outcome"] != "mark_open_position" for b in bounds),
        "event_tape_declared": tape is not None,
        "actual_event_completeness_verified": False,
        "actual_fill_verified": False,
        "trade_authorized": False,
    }
