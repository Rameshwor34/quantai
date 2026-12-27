"""Generated-only separated crypto venue custody and in-flight transfer economics.

Not an exchange connector, wallet, blockchain finality proof, routing or trading engine.
All balances and observations are stipulated; USD reference translations are not executable.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from fractions import Fraction

from quantai.multicurrency.model import array
from quantai.quote_stream.model import NS, bounded_int, clock, exact_fields, identifier, rational, sha
from quantai.research.crypto_perpetual_economics import positive

SCHEMA = "quantai.generated-venue-liquidity.v1"
BPS = 10_000
MAX_ATOMIC = 10**18


def _int(x, name, lo=0, hi=MAX_ATOMIC):
    return bounded_int(x, name, lo, hi)


def _clock(x):
    return clock(x)[0]


def _ident(x):
    return identifier(x)


def _range(low, high):
    if low is None and high is None:
        return None
    lo, hi = _int(low, "lower recovery bps", 0, BPS), _int(high, "upper recovery bps", 0, BPS)
    if lo > hi:
        raise ValueError("recovery bounds reversed")
    return lo, hi


def _window(row):
    event, seen = _clock(row["source_at"]), _clock(row["observed_at"])
    if seen < event:
        raise ValueError("observation precedes source event")
    return event, seen


def _append(series, key, row, **derived):
    event, seen = _window(row)
    values = series[key]
    if values and (seen <= values[-1]["seen"] or event < values[-1]["event"]):
        raise ValueError("source series chronology ambiguous")
    values.append({**row, **derived, "event": event, "seen": seen})


def _latest(series, key, review, age):
    values = series.get(key, ())
    pos = bisect_left([v["seen"] for v in values], review)
    if not pos:
        return None, "no_prior_observation"
    last = values[pos - 1]
    if review - last["event"] > age:
        return None, "stale_source_event"
    return last, None


def _parse(payload):
    exact_fields(payload, {"schema", "mode", "opened_at", "reviews", "max_mark_age_seconds",
                           "max_status_age_seconds", "max_pair_skew_seconds", "assets", "venues",
                           "opening", "status", "usd_reference", "pairs", "quotes", "transfers",
                           "observations", "withdrawal_needs"})
    if payload["schema"] != SCHEMA or payload["mode"] != "generated-research-only":
        raise ValueError("generated research-only profile required")
    opened = _clock(payload["opened_at"])
    reviews = [_clock(v) for v in array(payload["reviews"], 32, minimum=1)]
    if reviews != sorted(set(reviews)) or reviews[0] <= opened:
        raise ValueError("review clocks must strictly follow opening")
    mark_age = _int(payload["max_mark_age_seconds"], "mark age", 1, 86_400) * NS
    status_age = _int(payload["max_status_age_seconds"], "status age", 1, 86_400) * NS
    skew = _int(payload["max_pair_skew_seconds"], "quote translation skew", 0, 3600) * NS

    assets, venues = {}, {}
    for row in array(payload["assets"], 16, minimum=2):
        exact_fields(row, {"id", "kind", "network", "decimals", "usd_mark_source"})
        key = _ident(row["id"])
        if key in assets or row["kind"] not in ("fiat_usd", "fictional_token", "fictional_stable_token"):
            raise ValueError("duplicate asset or unsupported generated asset kind")
        if (key == "USD") != (row["kind"] == "fiat_usd"):
            raise ValueError("only USD is the fixed reference unit")
        _ident(row["network"])
        _int(row["decimals"], "asset atomic scale", 0, 12)
        if key == "USD":
            if row["usd_mark_source"] is not None or row["decimals"] != 2:
                raise ValueError("USD reference uses two decimals and exact unit identity")
        else:
            _ident(row["usd_mark_source"])
        assets[key] = row
    if "USD" not in assets:
        raise ValueError("USD reference asset required")
    for row in array(payload["venues"], 16, minimum=2):
        exact_fields(row, {"id", "status_source"})
        key = _ident(row["id"])
        if key in venues:
            raise ValueError("duplicate venue")
        _ident(row["status_source"])
        venues[key] = row

    opening = {}
    for row in array(payload["opening"], 256):
        exact_fields(row, {"venue", "asset", "atomic"})
        key = row["venue"], row["asset"]
        if key in opening or key[0] not in venues or key[1] not in assets:
            raise ValueError("duplicate or undeclared opening balance")
        opening[key] = _int(row["atomic"], "opening atomic balance")
    if set(opening) != {(venue, asset) for venue in venues for asset in assets}:
        raise ValueError("all declared opening venue/asset balances must be explicit including zeros")

    status, rates, quotes = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in array(payload["status"], 512):
        exact_fields(row, {"venue", "source", "source_at", "observed_at", "market", "withdrawal",
                           "custody", "recovery_low_bps", "recovery_high_bps"})
        venue = row["venue"]
        if venue not in venues or row["source"] != venues[venue]["status_source"]:
            raise ValueError("status source does not match venue")
        if (row["market"] not in ("continuous", "outage", "unknown") or
                row["withdrawal"] not in ("open", "suspended", "unknown") or
                row["custody"] not in ("normal", "impaired", "unknown")):
            raise ValueError("unknown declared status")
        recovery = _range(row["recovery_low_bps"], row["recovery_high_bps"])
        if (row["custody"] == "normal" and recovery != (BPS, BPS) or
                row["custody"] == "unknown" and recovery is not None or
                row["custody"] == "impaired" and recovery is None):
            raise ValueError("custody status and assumed recovery interval conflict")
        _append(status, venue, row, recovery=recovery)

    for row in array(payload["usd_reference"], 1024):
        exact_fields(row, {"asset", "source", "source_at", "observed_at", "usd_per_major"})
        a = row["asset"]
        if a not in assets or a == "USD" or row["source"] != assets[a]["usd_mark_source"]:
            raise ValueError("USD reference source/asset mismatch")
        _append(rates, a, row, value=None if row["usd_per_major"] is None else positive(row["usd_per_major"]))

    pairs = {}
    for row in array(payload["pairs"], 64):
        exact_fields(row, {"venue", "base", "quote", "source"})
        key = row["venue"], row["base"], row["quote"]
        if (key in pairs or key[0] not in venues or key[1] not in assets or key[2] not in assets or
                key[1] == key[2]):
            raise ValueError("duplicate or undeclared market pair identity")
        _ident(row["source"])
        pairs[key] = row
    for row in array(payload["quotes"], 2048):
        exact_fields(row, {"venue", "base", "quote", "source", "source_at", "observed_at",
                           "bid_quote_per_base", "ask_quote_per_base"})
        key = row["venue"], row["base"], row["quote"]
        if key not in pairs or row["source"] != pairs[key]["source"]:
            raise ValueError("quote pair/source mismatch")
        raw_bid, raw_ask = row["bid_quote_per_base"], row["ask_quote_per_base"]
        if (raw_bid is None) != (raw_ask is None):
            raise ValueError("explicit unavailable quote must withhold both sides")
        bid, ask = (None, None) if raw_bid is None else (positive(raw_bid), positive(raw_ask))
        if bid is not None and bid > ask:
            raise ValueError("crossed venue quote")
        _append(quotes, key, row, bid=bid, ask=ask)

    plans = {}
    for row in array(payload["transfers"], 64):
        exact_fields(row, {"id", "from_venue", "to_venue", "asset", "network", "principal_atomic",
                           "fee_atomic", "due_at", "required_confirmations", "inflight_recovery_low_bps",
                           "inflight_recovery_high_bps"})
        name, a = _ident(row["id"]), row["asset"]
        if (name in plans or a not in assets or row["from_venue"] == row["to_venue"] or
                row["network"] != assets[a]["network"] or (row["from_venue"], a) not in opening or
                (row["to_venue"], a) not in opening):
            raise ValueError("duplicate, unknown or cross-network transfer")
        principal = _int(row["principal_atomic"], "net transfer principal", 1)
        fee = _int(row["fee_atomic"], "same-asset transfer fee")
        if principal + fee > MAX_ATOMIC:
            raise ValueError("transfer gross exceeds unit bound")
        _int(row["required_confirmations"], "stipulated confirmation threshold", 0, 10**6)
        recovery = _range(row["inflight_recovery_low_bps"], row["inflight_recovery_high_bps"])
        plans[name] = {**row, "due": _clock(row["due_at"]), "recovery": recovery}

    obs, ids = [], set()
    for row in array(payload["observations"], 1024):
        exact_fields(row, {"id", "transfer", "kind", "source_at", "observed_at", "atomic", "confirmations"})
        eid, event, seen = _ident(row["id"]), *_window(row)
        if (eid in ids or row["transfer"] not in plans or event <= opened or
                (obs and seen <= obs[-1]["seen"])):
            raise ValueError("duplicate, prior-opening or ambiguously ordered transfer observation")
        ids.add(eid)
        if row["kind"] not in ("request", "debit", "provisional", "reorg_provisional",
                               "credit", "return", "loss"):
            raise ValueError("unsupported transfer event kind")
        _int(row["atomic"], "observed atomic amount", 1)
        if row["kind"] in ("provisional", "credit"):
            _int(row["confirmations"], "declared observed confirmations", 0, 10**6)
        elif row["confirmations"] is not None:
            raise ValueError("non-credit event cannot supply confirmations")
        obs.append({**row, "event": event, "seen": seen})

    needs, need_ids = [], set()
    for row in array(payload["withdrawal_needs"], 128):
        exact_fields(row, {"id", "review_at", "venue", "asset", "required_atomic"})
        nid, cutoff = _ident(row["id"]), _clock(row["review_at"])
        if nid in need_ids or cutoff not in reviews or (row["venue"], row["asset"]) not in opening:
            raise ValueError("withdrawal need not bound to unique review and local balance")
        _int(row["required_atomic"], "fictional withdrawal need", 1)
        needs.append({**row, "cutoff": cutoff})
        need_ids.add(nid)
    return assets, venues, opening, status, rates, pairs, quotes, plans, obs, needs, reviews, mark_age, status_age, skew


def _transfer_replay(opening, plans, observations, review):
    balances, states = dict(opening), {}
    for o in observations:
        if o["seen"] >= review:
            break
        t, kind, quantity = plans[o["transfer"]], o["kind"], o["atomic"]
        name, a = o["transfer"], t["asset"]
        source, target = (t["from_venue"], a), (t["to_venue"], a)
        if kind == "request":
            if name in states or quantity != t["principal_atomic"] or t["due"] < o["event"]:
                raise ValueError("conflicting transfer request or due date")
            states[name] = {"request": True, "debited": False, "inflight": 0, "fee": 0,
                            "credited": 0, "returned": 0, "lost": 0, "provisional": 0,
                            "last_event": o["event"]}
            continue
        s = states.get(name)
        if s is None or o["event"] <= s["last_event"]:
            raise ValueError("transfer observation lacks causal request/preceding event")
        s["last_event"] = o["event"]
        if kind == "debit":
            gross = t["principal_atomic"] + t["fee_atomic"]
            if s["debited"] or quantity != gross or balances[source] < gross:
                raise ValueError("transfer debit duplicate, mismatched or insufficient isolated balance")
            balances[source] -= gross
            s.update(debited=True, inflight=t["principal_atomic"], fee=t["fee_atomic"])
            continue
        if not s["debited"] or quantity > s["inflight"]:
            raise ValueError("transfer disposition exceeds independently observed in-flight principal")
        if kind == "provisional":
            if s["provisional"] or o["confirmations"] >= t["required_confirmations"]:
                raise ValueError("invalid provisional confirmation claim")
            s["provisional"] = quantity
            continue
        if kind == "reorg_provisional":
            if not s["provisional"] or quantity != s["provisional"]:
                raise ValueError("provisional reversal mismatch")
            s["provisional"] = 0
            continue
        if kind == "credit":
            if (o["confirmations"] < t["required_confirmations"] or
                    s["provisional"] and quantity != s["provisional"]):
                raise ValueError("credit lacks stipulated finality or mismatches provisional claim")
            s["provisional"] = 0
            balances[target] += quantity
            s["credited"] += quantity
        elif kind in ("return", "loss"):
            if s["provisional"]:
                raise ValueError("resolve or explicitly reverse provisional credit before other disposition")
            if kind == "return":
                balances[source] += quantity
                s["returned"] += quantity
            else:
                s["lost"] += quantity
        else:
            raise ArithmeticError("unknown transfer disposition")
        s["inflight"] -= quantity
    for name, s in states.items():
        if s["debited"] and s["inflight"] + s["credited"] + s["returned"] + s["lost"] != plans[name]["principal_atomic"]:
            raise ArithmeticError("transfer principal does not conserve")
        if not 0 <= s["provisional"] <= s["inflight"]:
            raise ArithmeticError("provisional value not contained in transit")
    if min(balances.values()) < 0:
        raise ArithmeticError("isolated balance negative")
    return balances, states


def _value(atomic, asset, marks, assets):
    if atomic == 0:
        return Fraction(0)
    mark = marks[asset][0]
    return None if mark is None else Fraction(atomic, 10**assets[asset]["decimals"]) * mark


def _sum_known(values):
    known = [v for v in values if v is not None]
    subtotal = sum(known, Fraction())
    return {"complete": rational(subtotal) if len(known) == len(values) else None,
            "known_subtotal": rational(subtotal), "unknown_components": len(values) - len(known)}


def _mark_views(assets, rates, review, age):
    result = {"USD": (Fraction(1), None, None)}
    for a in assets:
        if a == "USD":
            continue
        row, why = _latest(rates, a, review, age)
        value = None if row is None else row["value"]
        result[a] = (value, None if row is None else row["event"],
                     why or ("explicitly_unavailable_reference" if value is None else None))
    return result


def _status_views(venues, series, review, age):
    return {venue: _latest(series, venue, review, age) for venue in venues}


def _valuation(assets, venues, balances, plans, states, marks, status, review):
    rows, transfers, totals = [], [], {}
    held_values, transit_values, lows, highs, available_values = [], [], [], [], []
    available = {}
    venue_totals = defaultdict(list)
    for (venue, asset), qty in sorted(balances.items()):
        mark = _value(qty, asset, marks, assets)
        row, why = status[venue]
        interval = None if row is None else row["recovery"]
        low, high = (Fraction(0), Fraction(0)) if qty == 0 else (
            (None, None) if mark is None or interval is None else tuple(mark * Fraction(b, BPS) for b in interval))
        # No use of cash at a different venue, base asset or quote denomination.
        withdrawable = 0 if qty == 0 or (row is not None and row["withdrawal"] == "suspended") else (
            qty if row is not None and row["withdrawal"] == "open" and row["custody"] == "normal" else None)
        available[(venue, asset)] = withdrawable
        av = None if withdrawable is None else _value(withdrawable, asset, marks, assets)
        rows.append({"venue": venue, "asset": asset, "native_atomic": qty,
                     "native_major": rational(Fraction(qty, 10**assets[asset]["decimals"])),
                     "withdrawal_state": None if row is None else row["withdrawal"],
                     "market_state": None if row is None else row["market"],
                     "custody_state": None if row is None else row["custody"],
                     "status_unavailable_reason": why,
                     "status_source_at": None if row is None else row["source_at"],
                     "status_observed_at": None if row is None else row["observed_at"],
                     "conditional_withdrawable_atomic": withdrawable,
                     "gross_reference_usd": None if mark is None else rational(mark),
                     "recovery_low_usd": None if low is None else rational(low),
                     "recovery_high_usd": None if high is None else rational(high)})
        held_values.append(mark)
        venue_totals[venue].append(mark)
        lows.append(low)
        highs.append(high)
        available_values.append(av)

    for name, s in sorted(states.items()):
        t, n = plans[name], s["inflight"]
        marked = _value(n, t["asset"], marks, assets)
        interval = t["recovery"]
        low, high = (Fraction(), Fraction()) if n == 0 else (
            (None, None) if marked is None or interval is None else tuple(marked * Fraction(b, BPS) for b in interval))
        transfers.append({"transfer": name, "from_venue": t["from_venue"], "to_venue": t["to_venue"],
                          "asset": t["asset"], "network": t["network"], "principal_atomic": t["principal_atomic"],
                          "state": ("request_only" if not s["debited"] else "inflight" if n else "resolved"),
                          "requested_not_debited_atomic": t["principal_atomic"] if not s["debited"] else 0,
                          "overdue_inflight": n > 0 and review > t["due"],
                          "inflight_atomic": n, "provisional_atomic_subset": s["provisional"],
                          "credit_atomic": s["credited"], "return_atomic": s["returned"],
                          "explicit_loss_atomic": s["lost"], "fee_atomic": s["fee"],
                          "withdrawable_atomic": 0, "inflight_reference_usd": None if marked is None else rational(marked),
                          "inflight_recovery_low_usd": None if low is None else rational(low),
                          "inflight_recovery_high_usd": None if high is None else rational(high)})
        transit_values.append(marked)
        lows.append(low)
        highs.append(high)
    totals["held_reference_usd"] = _sum_known(held_values)
    totals["inflight_reference_usd"] = _sum_known(transit_values)
    totals["gross_claim_reference_usd"] = _sum_known(held_values + transit_values)
    totals["recoverable_low_usd"] = _sum_known(lows)
    totals["recoverable_high_usd"] = _sum_known(highs)
    totals["conditionally_withdrawable_held_usd"] = _sum_known(available_values)
    # Concentration on held gross reference only; transit is deliberately excluded.
    gross = None if any(v is None for v in held_values) else sum(held_values, Fraction())
    totals["venue_held_concentration"] = [
        {"venue": venue, "gross_reference_usd": _sum_known(venue_totals[venue]),
         "held_share": rational(sum(venue_totals[venue], Fraction()) / gross) if gross else None}
        for venue in sorted(venues)]
    totals["valuation_not_nav"] = True
    return rows, transfers, totals, available


def _pair_comparison(pairs, quotes, marks, status, review, age, skew):
    rows, by_base = [], defaultdict(list)
    for key in sorted(pairs):
        venue, base, quote_asset = key
        q, reason = _latest(quotes, key, review, age)
        venue_state, state_reason = status[venue]
        if venue_state is None or venue_state["market"] != "continuous":
            reason = state_reason or "venue_market_not_continuous"
        if q is not None and q["bid"] is None:
            reason = reason or "explicitly_unavailable_pair_quote"
        bid, ask, translated = None, None, None
        if reason is None:
            bid, ask = q["bid"], q["ask"]
            rate, rate_at, mark_reason = marks[quote_asset]
            if rate is None:
                translation_reason = mark_reason
            elif rate_at is not None and abs(rate_at - q["event"]) > skew:
                translation_reason = "pair_reference_source_clock_skew"
            else:
                translated = bid * rate, ask * rate
                translation_reason = None
                by_base[base].append((venue, quote_asset, (q["event"],) if rate_at is None else (q["event"], rate_at), translated))
        else:
            translation_reason = reason
        row = {"venue": venue, "base": base, "quote": quote_asset,
               "bid_quote_per_base": None if bid is None else rational(bid),
               "ask_quote_per_base": None if ask is None else rational(ask),
               "quote_source": pairs[key]["source"],
               "quote_source_at": None if q is None else q["source_at"],
               "quote_observed_at": None if q is None else q["observed_at"],
               "quote_unavailable_reason": reason, "usd_translation_unavailable_reason": translation_reason,
               "quote_reference_usd_per_major": None if marks[quote_asset][0] is None else rational(marks[quote_asset][0]),
               "usd_bid_per_base": None if translated is None else rational(translated[0]),
               "usd_ask_per_base": None if translated is None else rational(translated[1])}
        rows.append(row)
    comparisons = []
    for base in sorted({v[1] for v in pairs}):
        candidates = by_base[base]
        value, reason = None, None
        if len({v[0] for v in candidates}) < 2:
            reason = "fewer_than_two_supported_venues"
        elif max(t for v in candidates for t in v[2]) - min(t for v in candidates for t in v[2]) > skew:
            reason = "venue_and_reference_source_clock_skew"
        else:
            # Cross-reference difference restricted to distinct venues, not two pairs on one venue.
            value = max(a[3][0] - b[3][1] for a in candidates for b in candidates if a[0] != b[0])
        comparisons.append({"base": base, "supported_pairs": len(candidates),
                            "apparent_cross_reference_usd_per_base": None if value is None else rational(value),
                            "unavailable_reason": reason, "executable_arbitrage": None})
    return rows, comparisons


def _reference_report(assets, rates, marks, review, age):
    """Retain explicit provenance for each independently supplied valuation reference."""
    result = []
    for asset in sorted(assets):
        value, _, reason = marks[asset]
        row, _ = (None, None) if asset == "USD" else _latest(rates, asset, review, age)
        result.append({"asset": asset, "usd_per_major": None if value is None else rational(value),
                       "source": assets[asset]["usd_mark_source"], "unavailable_reason": reason,
                       "source_at": None if row is None else row["source_at"],
                       "observed_at": None if row is None else row["observed_at"],
                       "unit_identity_only": asset == "USD"})
    return result


def _conservation(assets, opening, balances, plans, states):
    rows = []
    for asset in sorted(assets):
        start = sum(v for (_, a), v in opening.items() if a == asset)
        held = sum(v for (_, a), v in balances.items() if a == asset)
        inflight = sum(s["inflight"] for k, s in states.items() if plans[k]["asset"] == asset)
        fees = sum(s["fee"] for k, s in states.items() if plans[k]["asset"] == asset)
        losses = sum(s["lost"] for k, s in states.items() if plans[k]["asset"] == asset)
        if start != held + inflight + fees + losses:
            raise ArithmeticError("native asset conservation failed")
        rows.append({"asset": asset, "opening_atomic": start, "held_atomic": held, "inflight_atomic": inflight,
                     "fee_atomic": fees, "explicit_loss_atomic": losses, "identity_error_atomic": 0})
    return rows


def review_venue_liquidity(payload):
    """Fictional native-unit transfer replay and conditional USD/availability review."""
    assets, venues, opening, status_series, rates, pairs, quotes, plans, obs, needs, reviews, age, sa, skew = _parse(payload)
    output = []
    for raw_review, review in zip(payload["reviews"], reviews, strict=True):
        balances, states = _transfer_replay(opening, plans, obs, review)
        marks = _mark_views(assets, rates, review, age)
        status = _status_views(venues, status_series, review, sa)
        rows, transfers, totals, available = _valuation(assets, venues, balances, plans, states, marks, status, review)
        market_rows, fragments = _pair_comparison(pairs, quotes, marks, status, review, age, skew)
        grouped = defaultdict(int)
        for need in needs:
            if need["cutoff"] == review:
                grouped[(need["venue"], need["asset"])] += need["required_atomic"]
        demands = [{"venue": v, "asset": a, "required_atomic": amount,
                    "conditional_local_withdrawable_atomic": available[(v, a)],
                    "shortfall_atomic": None if available[(v, a)] is None else max(0, amount - available[(v, a)])}
                   for (v, a), amount in sorted(grouped.items())]
        output.append({"review_at": raw_review, "holdings": rows, "transfers": transfers, "totals": totals,
                       "native_conservation": _conservation(assets, opening, balances, plans, states),
                       "reference_marks": _reference_report(assets, rates, marks, review, age),
                       "pair_quotes": market_rows, "cross_venue_reference": fragments, "withdrawal_needs": demands})
    return {"schema": "quantai.generated-venue-liquidity-report.v1", "mode": "generated-research-only",
            "input_canonical_sha256": sha(payload), "reviews": output,
            "limits": {"real_account": False, "actual_execution": None, "actual_withdrawal": None,
                       "commercial_data_rights_verified": False, "real_chain_finality_verified": False,
                       "asset_valuation": "independent supplied USD reference, not executable conversion; USD identity only",
                       "custody": "stipulated recovery fractions over current reference marks, not a solvency forecast",
                       "transfer": "observed fictional debit/credit only, no automatic receipt, same asset/network",
                       "availability": "withheld on unknown or impaired open custody; suspended equals zero under scenario; transit never fungible",
                       "pair": "quote denominations explicit; separate common USD normalization and source skew; no routing, tradability or arbitrage",
                       "scope": "nonnegative generated holdings, no liabilities, NAV, actual margin, market action or network access."}}
