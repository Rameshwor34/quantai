"""Local, stipulated market benchmark accounting; never execution or source admission."""

from fractions import Fraction


def _integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 10**12:
        raise ValueError("expected bounded integer")
    return value


def _fields(row, fields):
    if not isinstance(row, dict) or set(row) != set(fields.split()):
        raise ValueError("unexpected record shape")


def _fmt(x):
    return None if x is None else str(x)


def benchmark_review(p):
    """Compare supplied fills to support-gated market VWAP and quote midpoint TWAP.

    Clocks are fixture-relative milliseconds, half-open window [start, end).
    Completeness flags are supplied stipulations, not provider verification.
    """
    _fields(
        p,
        "scope venue instrument currency start_ms end_ms cut_ms observation_complete "
        "trade_complete quote_complete auction_excluded side intent_lots trades quotes fills",
    )
    if p["scope"] != "fictional_intraday_benchmark" or p["side"] not in ("BUY", "SELL"):
        raise ValueError("unsupported scenario")
    for name in ("venue", "instrument", "currency"):
        if not isinstance(p[name], str) or not 1 <= len(p[name]) <= 64:
            raise ValueError("invalid identity")
    start, end, cut = (_integer(p[k]) for k in ("start_ms", "end_ms", "cut_ms"))
    if not start < end <= cut:
        raise ValueError("window not closed at review cut")
    for key in ("observation_complete", "trade_complete", "quote_complete", "auction_excluded"):
        if type(p[key]) is not bool:
            raise ValueError("completeness and session flags must be explicit")
    intent = _integer(p["intent_lots"], 1)
    ids = set()

    def observed(row, fields, timestamp):
        _fields(row, fields)
        ident = row["id"]
        if not isinstance(ident, str) or not ident or ident in ids:
            raise ValueError("invalid or duplicate event identity")
        ids.add(ident)
        t = _integer(row[timestamp])
        a = _integer(row["observed_ms"])
        if not start <= t < end or a < t:
            raise ValueError("wrong-window or noncausal event")
        return a <= cut

    def rows(key):
        value = p[key]
        if not isinstance(value, list) or len(value) > 10000:
            raise ValueError("invalid or unbounded record collection")
        return value

    traded = gross = late_trades = 0
    for row in rows("trades"):
        current = observed(row, "id time_ms observed_ms price_minor lots", "time_ms")
        price, lots = _integer(row["price_minor"], 1), _integer(row["lots"], 1)
        if current:
            gross += price * lots
            traded += lots
        else:
            late_trades += 1

    quotes = []
    late_quotes = 0
    for row in rows("quotes"):
        current = observed(row, "id start_ms end_ms observed_ms bid_minor ask_minor", "start_ms")
        left, right = _integer(row["start_ms"]), _integer(row["end_ms"])
        bid, ask = _integer(row["bid_minor"], 1), _integer(row["ask_minor"], 1)
        if not left < right <= end or bid > ask:
            raise ValueError("invalid quote interval or crossed quote")
        # The interval closure must be observed before it can support a TWAP.
        if row["observed_ms"] < right:
            raise ValueError("quote interval closure not yet observable")
        if current:
            quotes.append((left, right, Fraction(bid + ask, 2)))
        else:
            late_quotes += 1
    quotes.sort()
    prior, support, weighted = start, 0, Fraction(0)
    gap = False
    for left, right, midpoint in quotes:
        if left < prior:
            raise ValueError("overlapping quote intervals")
        gap |= left != prior
        duration = right - left
        support += duration
        weighted += duration * midpoint
        prior = right
    gap |= prior != end

    filled = fill_gross = fees = late_fills = 0
    for row in rows("fills"):
        current = observed(row, "id time_ms observed_ms price_minor lots fee_minor", "time_ms")
        price, lots = _integer(row["price_minor"], 1), _integer(row["lots"], 1)
        fee = _integer(row["fee_minor"])
        if current:
            filled += lots
            fill_gross += price * lots
            fees += fee
        else:
            late_fills += 1
    if filled > intent:
        raise ValueError("observed fills exceed intent")
    session_ok = p["observation_complete"] and p["auction_excluded"]
    vwap = (
        Fraction(gross, traded) if session_ok and p["trade_complete"] and traded and not late_trades else None
    )
    twap = (
        weighted / support
        if session_ok and p["quote_complete"] and not gap and not late_quotes and support
        else None
    )
    avg = Fraction(fill_gross, filled) if filled and not late_fills else None
    side = 1 if p["side"] == "BUY" else -1

    def compare(benchmark):
        if avg is None or benchmark is None:
            return {"net_execution_cost_minor": None, "net_cost_bps": None}
        cost = side * (fill_gross - benchmark * filled) + fees
        return {
            "net_execution_cost_minor": _fmt(cost),
            "net_cost_bps": _fmt(cost * 10000 / (benchmark * filled)),
        }

    return {
        "scope": p["scope"],
        "identity": [p["venue"], p["instrument"], p["currency"]],
        "side": p["side"],
        "eligible_window_ms": [start, end],
        "cut_ms": cut,
        "market_trade_lots_at_cut": traded,
        "quote_support_ms": support,
        "late_trade_count": late_trades,
        "late_quote_count": late_quotes,
        "late_fill_count": late_fills,
        "vwap_minor": _fmt(vwap),
        "midquote_twap_minor": _fmt(twap),
        "fill_average_minor": _fmt(avg),
        "filled_lots_at_cut": filled,
        "unfilled_intent_lots_at_cut": intent - filled,
        "filled_only_vwap_comparison": compare(vwap),
        "filled_only_twap_comparison": compare(twap),
        "whole_intent_cost": None,
        "source_validated": False,
        "execution_authorized": False,
    }
