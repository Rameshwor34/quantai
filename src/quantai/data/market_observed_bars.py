"""Exact observed price/index bins from a validated market replay prefix.

No volume, official candles, session or complete market-data claim.
"""
from datetime import UTC, datetime

from quantai.data.market_capture_store import replay_state, require, stamp

INTERVALS = (15, 30, 60, 300, 3600)
WINDOW = 24
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _millis(utc: str) -> int:
    delta = stamp(utc) - EPOCH
    return (delta.days * 86400 + delta.seconds) * 1000


def observed_bar_window(view: dict, cutoff_utc: str, interval_seconds: int) -> dict:
    """Reference implementation, using per-bin accepted-event selection."""
    require(type(interval_seconds) is int and interval_seconds in INTERVALS,
            "unsupported interval")
    cutoff = _millis(cutoff_utc)
    step = interval_seconds * 1000
    end = (cutoff // step + 1) * step
    start = end - WINDOW * step
    points = []
    for tick in view["accepted"]:
        event, received = _millis(tick["eventUtc"]), _millis(tick["receivedUtc"])
        require(event <= received <= cutoff, "bar input exceeds evidence clock")
        points.append((event, int(tick["priceTicks"])))
    bars = []
    # Independent reference: scan all admitted events for each bin;
    # optimized TypeScript assigns events to bins with an index.
    for lo in range(start, end, step):
        hi = lo + step
        prices = [p for t, p in points if lo <= t < hi]
        vals = [prices[0], max(prices), min(prices), prices[-1]] if prices else [None] * 4
        bars.append({
            "startMillis": lo, "endMillis": hi, "count": len(prices),
            **dict(zip(("open", "high", "low", "close"),
                       [str(v) if v is not None else None for v in vals], strict=True)),
            "cutoffInside": lo <= cutoff < hi,
        })
    return {"intervalSeconds": interval_seconds, "cutoffUtc": cutoff_utc,
            "olderAccepted": sum(t < start for t, _ in points), "bars": bars}


def replay_observed_bars(tape: dict, cutoff_utc: str, interval_seconds: int) -> list[dict]:
    """Build one bounded interval window per instrument at a receipt cutoff."""
    return [observed_bar_window(v, cutoff_utc, interval_seconds)
            for v in replay_state(tape, cutoff_utc)]
