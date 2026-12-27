"""Offline matched-intent transaction-cost sensitivity using displayed book snapshots.

The walk is a *conditional accounting counterfactual*, not a matching engine.
No actual fills, price impact, queue probabilities, market connection or routing.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import median

from quantai.multicurrency.model import array, bounded_int, code, fields, sha, symbol

BPS = 10_000
MAX_TIME = 10**15
MAX_PRICE = 10**12
MAX_QTY = 10**8


def _integer(value, name, low=0, high=MAX_TIME):
    return bounded_int(value, name, low, high)


def _ratio(value):
    """Exact fractions in declared minor currency units or basis points."""
    return None if value is None else str(Fraction(value))


def _bps(amount, benchmark):
    return None if amount is None or benchmark == 0 else Fraction(amount * BPS, benchmark)


def _admit_source(raw):
    fields(raw, ("source_id", "instrument", "venue", "currency", "quantity_unit", "tick_minor",
                 "scope", "local_use", "time_basis"))
    for key in ("source_id", "instrument", "venue", "quantity_unit"):
        symbol(raw[key])
    code(raw["currency"])
    _integer(raw["tick_minor"], "tick size", 1, MAX_PRICE)
    permitted = {"generated_synthetic": "generated_by_project",
                 "caller_declared_local_research": "caller_declares_local_analysis_authorized"}
    if raw["scope"] not in permitted or raw["local_use"] != permitted[raw["scope"]]:
        raise ValueError("generated fixture or explicit caller-declared local research permission required")
    basis = "relative_ms_synthetic" if raw["scope"] == "generated_synthetic" else "utc_epoch_ms"
    if raw["time_basis"] != basis:
        raise ValueError("explicit compatible observation clock basis required")
    return raw


def _book_side(raw, tick, side):
    levels = []
    for row in array(raw, 20):
        if type(row) is not list or len(row) != 2:
            raise ValueError("book level requires [price_minor, quantity]")
        p = _integer(row[0], "level price", 1, MAX_PRICE)
        q = _integer(row[1], "displayed quantity", 1, MAX_QTY)
        if p % tick:
            raise ValueError("price is off declared tick")
        if levels and ((side == "bid" and p >= levels[-1][0]) or
                       (side == "ask" and p <= levels[-1][0])):
            raise ValueError("book levels must be unique and best-first")
        levels.append((p, q))
    return levels


def _admit(payload):
    fields(payload, ("schema", "source", "policy", "snapshots", "intents", "depth_cases", "passive_cases"))
    if payload["schema"] != "quantai-depth-cost-input-v1":
        raise ValueError("unsupported depth cost schema")
    source = _admit_source(payload["source"])
    tick = source["tick_minor"]
    policy = fields(payload["policy"], ("max_age_ms", "flat_ex_fee_bps", "taker_fee_bps", "fee_per_unit_minor"))
    _integer(policy["max_age_ms"], "freshness limit", 1, 86_400_000)
    _integer(policy["flat_ex_fee_bps"], "flat cost bps", 0, 9999)
    _integer(policy["taker_fee_bps"], "hypothetical taker fee bps", 0, 9999)
    _integer(policy["fee_per_unit_minor"], "hypothetical per-unit fee", 0, MAX_PRICE)
    books = []
    for row in array(payload["snapshots"], 100_000, minimum=1):
        fields(row, ("event_ms", "observed_ms", "state", "bids", "asks"))
        event = _integer(row["event_ms"], "book event clock")
        observed = _integer(row["observed_ms"], "book observation clock")
        if event > observed or (books and (observed <= books[-1]["observed_ms"] or
                                           event < books[-1]["event_ms"])):
            raise ValueError("book chronology invalid or observation tie lacks ordering")
        if row["state"] not in ("continuous", "auction", "extended", "halted", "unavailable"):
            raise ValueError("unsupported session state")
        bids, asks = _book_side(row["bids"], tick, "bid"), _book_side(row["asks"], tick, "ask")
        if bids and asks and bids[0][0] >= asks[0][0]:
            raise ValueError("crossed/locked book rejected; no stale substitution")
        books.append({**row, "bids": bids, "asks": asks})
    intents, ids, priorities = [], set(), set()
    for row in array(payload["intents"], 10_000, minimum=1):
        fields(row, ("id", "decision_ms", "arrival_ms", "horizon_ms", "sequence", "side",
                     "quantity", "limit_minor"))
        name = symbol(row["id"])
        d, a, h = (_integer(row[k], k) for k in ("decision_ms", "arrival_ms", "horizon_ms"))
        seq = _integer(row["sequence"], "explicit arrival sequence", 0, 10**8)
        if not d <= a < h or (a, seq) in priorities or name in ids:
            raise ValueError("intent clocks, sequence or identity ambiguous")
        if row["side"] not in ("buy", "sell"):
            raise ValueError("invalid side")
        _integer(row["quantity"], "intent quantity", 1, MAX_QTY)
        limit = row["limit_minor"]
        if limit is not None and _integer(limit, "limit", 1, MAX_PRICE) % tick:
            raise ValueError("order limit is off declared tick")
        ids.add(name)
        priorities.add((a, seq))
        intents.append(row)
    intents.sort(key=lambda v: (v["arrival_ms"], v["sequence"]))
    cases, case_ids = [], set()
    for row in array(payload["depth_cases"], 16, minimum=1):
        fields(row, ("id", "displayed_fraction_bps"))
        cid = symbol(row["id"])
        _integer(row["displayed_fraction_bps"], "displayed depth fraction", 0, BPS)
        if cid in case_ids:
            raise ValueError("duplicate depth case")
        cases.append(row)
        case_ids.add(cid)
    if len(intents) * len(cases) > 20_000:
        raise ValueError("intent by case output bound exceeded")
    return source, policy, books, intents, cases


def _book_at(books, observations, cutoff, age_limit):
    """Latest strictly observed book only; a later invalid/stale book blocks fallback."""
    idx = bisect_left(observations, cutoff)
    exact_tie = idx < len(books) and observations[idx] == cutoff
    if idx == 0:
        return None, "no_prior_observation", exact_tie
    book = books[idx - 1]
    if cutoff - book["event_ms"] > age_limit:
        return None, "stale_event", exact_tie
    if book["state"] != "continuous":
        return None, "noncontinuous_" + book["state"], exact_tie
    if not book["bids"] or not book["asks"]:
        return None, "incomplete_book", exact_tie
    return idx - 1, None, exact_tie


def _mid(book):
    return Fraction(book["bids"][0][0] + book["asks"][0][0], 2)


def _fee(principal, quantity, policy):
    # Purely stipulated taker rate and per-unit commission; no maker/rebate assumption.
    return principal * Fraction(policy["taker_fee_bps"], BPS) + quantity * policy["fee_per_unit_minor"]


def _walk(book, side, cap, quantity, limit, available):
    levels = book["asks" if side == "buy" else "bids"]
    if available is None:
        available = [q * cap // BPS for _, q in levels]
    remaining, principal = quantity, 0
    for i, (p, _) in enumerate(levels):
        if limit is not None and (p > limit if side == "buy" else p < limit):
            break
        n = min(remaining, available[i])
        available[i] -= n
        remaining -= n
        principal += n * p
        if remaining == 0:
            break
    return quantity - remaining, principal, available


def _row(books, observations, policy, intent, case, pools):
    d, a, h = (intent[k] for k in ("decision_ms", "arrival_ms", "horizon_ms"))
    cutoff = policy["max_age_ms"]
    di, dr, dt = _book_at(books, observations, d, cutoff)
    ai, ar, at = _book_at(books, observations, a, cutoff)
    hi, hr, ht = _book_at(books, observations, h, cutoff)
    q, side = intent["quantity"], intent["side"]
    row = {"intent": intent["id"], "side": side, "requested": q,
           "decision_to_arrival_ms": a - d, "arrival_to_horizon_ms": h - a,
           "same_clock_quote_excluded": {"decision": dt, "arrival": at, "horizon": ht},
           "decision_book_age_ms": None if di is None else d - books[di]["event_ms"],
           "arrival_book_age_ms": None if ai is None else a - books[ai]["event_ms"],
           "horizon_book_age_ms": None if hi is None else h - books[hi]["event_ms"],
           "missing_reference": None, "horizon_unavailable": hr}
    if dr or ar:
        row.update(status="withheld", missing_reference={"decision": dr, "arrival": ar},
                   conditional_filled=None, residual=None, full_size_matched=False,
                   cost=None)
        return row
    decision, arrival = _mid(books[di]), _mid(books[ai])
    sign = 1 if side == "buy" else -1
    touch = books[ai]["asks" if side == "buy" else "bids"][0][0]
    pool_key = (ai, side)
    filled, principal, pools[pool_key] = _walk(books[ai], side, case["displayed_fraction_bps"], q,
                                             intent["limit_minor"], pools.get(pool_key))
    residual = q - filled
    # All price-friction comparisons use the *same conditional walk quantity*.
    # Do not extrapolate a full-size flat/quote model onto an incompletely covered order.
    arrival_notional = filled * arrival
    flat = arrival_notional * Fraction(policy["flat_ex_fee_bps"], BPS)
    flat_principal = arrival_notional + sign * flat
    half_spread = sign * filled * (touch - arrival)
    depth_walk = sign * (principal - filled * touch)
    taker_fee = _fee(Fraction(principal), filled, policy)
    spread_fee = _fee(Fraction(filled * touch), filled, policy)
    flat_fee = _fee(flat_principal, filled, policy)
    timing = sign * filled * (arrival - decision)
    friction = half_spread + depth_walk
    executed = timing + friction + taker_fee
    direct = sign * (principal - filled * decision) + taker_fee
    if (executed != direct or min(half_spread, depth_walk) < 0 or
            principal <= 0 and filled > 0 or filled + residual != q):
        raise ArithmeticError("displayed-walk quantity or cost decomposition failed")
    opportunity = 0 if residual == 0 else (
        None if hi is None else sign * residual * (_mid(books[hi]) - decision))
    complete = None if opportunity is None else executed + opportunity
    matched = filled == q
    difference = friction + taker_fee - flat - flat_fee
    # A zero-supported fill is not a measured zero transaction price.
    cost = {"matched_conditional_quantity": filled,
            "arrival_benchmark_notional_minor": _ratio(arrival_notional),
            "flat_price_friction_minor": _ratio(flat) if filled else None,
            "flat_fee_minor": _ratio(flat_fee) if filled else None,
            "touch_halfspread_minor": _ratio(half_spread) if filled else None,
            "touch_fee_minor": _ratio(spread_fee) if filled else None,
            "depth_walk_increment_minor": _ratio(depth_walk) if filled else None,
            "depth_fee_minor": _ratio(taker_fee) if filled else None,
            "decision_to_arrival_minor": _ratio(timing) if filled else None,
            "executed_shortfall_minor": _ratio(executed) if filled else None,
            "residual_opportunity_minor": _ratio(opportunity),
            "complete_shortfall_minor": _ratio(complete),
            "complete_shortfall_bp_decision_notional": _ratio(_bps(complete, q * decision)),
            "depth_minus_flat_bp_arrival_notional": _ratio(_bps(difference, arrival_notional)),
            "depth_friction_with_fee_bp_arrival_notional": _ratio(_bps(friction + taker_fee, arrival_notional)),
            "touch_friction_with_fee_bp_arrival_notional": _ratio(_bps(half_spread + spread_fee, arrival_notional)),
            "flat_friction_with_fee_bp_arrival_notional": _ratio(_bps(flat + flat_fee, arrival_notional))}
    row.update(status="full" if matched else "partial" if filled else "unfilled",
               conditional_filled=filled, residual=residual, full_size_matched=matched, cost=cost)
    return row


def _nearest90(values):
    return sorted(values)[(9 * len(values) + 9) // 10 - 1]


def _summarize(rows):
    """Group by requested size and side, never by realized fill size alone."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row["side"], row["requested"])].append(row)
    output = []
    for (side, size), group in sorted(groups.items()):
        counts = Counter(v["status"] for v in group)
        full = [v["cost"] for v in group if v["full_size_matched"]]
        # Full-size matched support for between-model comparisons and break-even friction.
        deltas = [Fraction(v["depth_minus_flat_bp_arrival_notional"]) for v in full]
        abs_deltas = [abs(v) for v in deltas]
        depth = [Fraction(v["depth_friction_with_fee_bp_arrival_notional"]) for v in full]
        complete = [v["cost"] for v in group if v["cost"] and v["cost"]["complete_shortfall_minor"] is not None]
        output.append({"side": side, "requested_size": size, "intents": len(group), "counts": dict(counts),
                       "known_supported_requested": sum(v["requested"] for v in group if v["cost"] is not None),
                       "conditional_filled": sum(v["conditional_filled"] for v in group if v["cost"] is not None),
                       "full_size_matched_count": len(full), "complete_shortfall_count": len(complete),
                       "mean_signed_depth_minus_flat_bp": _ratio(sum(deltas, Fraction()) / len(deltas)) if deltas else None,
                       "median_absolute_difference_bp": _ratio(median(abs_deltas)) if deltas else None,
                       "p90_absolute_difference_bp_nearest_rank": _ratio(_nearest90(abs_deltas)) if deltas else None,
                       "median_touch_friction_with_fee_bp": _ratio(median([Fraction(v["touch_friction_with_fee_bp_arrival_notional"]) for v in full])) if full else None,
                       "median_depth_break_even_ex_timing_bp": _ratio(median(depth)) if depth else None,
                       "p90_depth_break_even_ex_timing_bp": _ratio(_nearest90(depth)) if depth else None})
    return output


def _matched_case_summary(cases):
    """Compare each alternate haircut with the first on the identical full-size support."""
    base = cases[0]
    pairs = []
    for alternate in cases[1:]:
        groups = defaultdict(list)
        for first, second in zip(base["rows"], alternate["rows"], strict=True):
            identity = (first["intent"], first["side"], first["requested"])
            if identity != (second["intent"], second["side"], second["requested"]):
                raise ArithmeticError("scenario changes fixed intent order")
            groups[identity[1:]].append((first, second))
        for (side, size), matched in sorted(groups.items()):
            first_full = sum(a["full_size_matched"] for a, _ in matched)
            second_full = sum(b["full_size_matched"] for _, b in matched)
            shared = [(a["cost"], b["cost"]) for a, b in matched
                      if a["full_size_matched"] and b["full_size_matched"]]
            differences = [Fraction(b["depth_friction_with_fee_bp_arrival_notional"]) -
                           Fraction(a["depth_friction_with_fee_bp_arrival_notional"]) for a, b in shared]
            pairs.append({"base": base["case"], "alternate": alternate["case"], "side": side,
                          "requested_size": size, "fixed_intents": len(matched), "base_full": first_full,
                          "alternate_full": second_full, "common_full": len(shared),
                          "median_common_alternate_minus_base_bp": _ratio(median(differences)) if differences else None})
    return pairs


def _passive_bounds(raw):
    """Separate conditional FIFO sensitivity; a quote touch alone never identifies a fill."""
    result, ids = [], set()
    for row in array(raw, 100):
        fields(row, ("id", "quantity", "hypothetical_eligible_flow", "ahead_low", "ahead_high"))
        name = symbol(row["id"])
        q = _integer(row["quantity"], "passive quantity", 1, MAX_QTY)
        lo, hi = (_integer(row[k], k, 0, MAX_QTY) for k in ("ahead_low", "ahead_high"))
        if name in ids or lo > hi:
            raise ValueError("duplicate passive case or reversed queue assumptions")
        ids.add(name)
        volume = row["hypothetical_eligible_flow"]
        if volume is None:
            # Ignorance bound, not predicted execution.
            lower, upper, status = 0, q, "unknown_eligible_flow"
        else:
            volume = _integer(volume, "hypothetical contra flow", 0, MAX_QTY)
            lower = min(q, max(0, volume - hi))
            upper = min(q, max(0, volume - lo))
            status = "conditional_fixed_queue_no_cancellation"
        result.append({"id": name, "requested": q, "status": status, "conditional_lower": lower,
                       "conditional_upper": upper, "actual_fill": None})
    return result


def audit_displayed_depth(payload):
    """Compare fixed intents under declared depth fractions, without estimating actual fills."""
    source, policy, books, intents, cases = _admit(payload)
    observations = [v["observed_ms"] for v in books]
    results = []
    for case in cases:
        pools = {}  # shared within the scenario across same snapshot and side; scenarios reset.
        rows = [_row(books, observations, policy, intent, case, pools) for intent in intents]
        results.append({"case": case["id"], "displayed_fraction_bps": case["displayed_fraction_bps"],
                        "rows": rows, "size_side_summary": _summarize(rows)})
    return {"schema": "quantai-depth-cost-report-v1", "input_canonical_sha256": sha(payload),
            "source_scope": source["scope"], "currency": source["currency"], "quantity_unit": source["quantity_unit"],
            "time_basis": source["time_basis"], "snapshot_count": len(books), "fixed_intent_count": len(intents), "policy": policy, "cases": results,
            "matched_depth_case_summary": _matched_case_summary(results),
            "passive_queue_sensitivity": _passive_bounds(payload["passive_cases"]),
            "limits": {"actual_fill": None, "actual_execution_quality": None, "commercial_rights_verified": False,
                       "source_authenticity_verified": False,
                       "concept": "Displayed book walk is a conditional cost illustration, not market impact or tradability.",
                       "clock": "All observations strictly prior to cutoff; event-time freshness; equal clock excluded.",
                       "shared_capacity": "Floor haircut per level, same-side snapshot pool shared, resets at new snapshot; no persistent book identity.",
                       "fee": "Stipulated taker fee on conditional principal plus fixed per-unit fee; not realized maker/taker role.",
                       "comparators": "Flat and touch are friction formulas on the walk quantity, not executable alternatives; size summary requires fully covered intent.",
                       "passive": "Queue bounds require stipulated eligible flow and fixed FIFO ahead, no cancellations/new priority; quote touch gives no fill.",
                       "units": "Exact monetary/bp fractions encoded as strings; null means no estimate; one declared instrument/venue/currency.",
                       "exclusions": "No account, cash/inventory constraint, exchange connection, actual order, route, calibration, financing, or alpha claim."}}
