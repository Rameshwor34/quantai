from datetime import UTC, datetime, timedelta

import pytest

from quantai.data.market_capture_store import canonical, parse_tape, replay_state
from quantai.data.market_observed_bars import INTERVALS, observed_bar_window, replay_observed_bars


def z(dt):
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")


def fixture():
    origin = datetime(2026, 1, 2, 12, 0, tzinfo=UTC)
    rows = [
        (1, 0, 1, "999999999999999"),
        (2, 0, 2, "1"), # same-second event order uses accepted sequence
        (2, 0, 2, "1"), # duplicate
        (3, 30, 35, "100"),
        (4, 30, 36, "120"),
        (6, 120, 121, "999"), # missing sequence 5: not admitted
        (7, 121, 122, "9999"),
    ]
    tape = {"schema": "quantai.market-tape.v1", "session": "generated", "declaredMaxAgeSeconds": 25,
            "instruments": [{"id": "X", "market": "crypto", "display": "Demo", "venue": "FICTIONAL",
                             "source": "GENERATED", "kind": "trade", "unit": "USD",
                             "decimals": 2, "firstSequence": 1}],
            "events": [dict(instrument="X", sequence=i, eventUtc=z(origin + timedelta(seconds=e)),
                            receivedUtc=z(origin + timedelta(seconds=r)), priceTicks=p)
                       for i, e, r, p in rows]}
    return parse_tape(canonical(tape))


@pytest.mark.parametrize("interval", INTERVALS)
def test_windows_preserve_exact_prefix_and_bounds(interval):
    t = fixture()
    for cutoff in ("2026-01-02T12:00:00Z", "2026-01-02T12:00:01Z", "2026-01-02T12:00:02Z",
                   "2026-01-02T12:00:34Z", "2026-01-02T12:00:35Z", "2026-01-02T12:00:36Z",
                   "2026-01-02T12:02:02Z", "2026-01-03T00:00:00Z"):
        v = replay_state(t, cutoff)[0]
        w = replay_observed_bars(t, cutoff, interval)[0]
        assert len(w["bars"]) == 24
        assert sum(b["count"] for b in w["bars"]) + w["olderAccepted"] == len(v["accepted"])
        assert sum(b["cutoffInside"] for b in w["bars"]) == 1 and w["bars"][-1]["cutoffInside"]
        assert all(b["endMillis"] - b["startMillis"] == interval * 1000 for b in w["bars"])
        assert all(b["high"] is None and b["low"] is None and b["open"] is None and b["close"] is None
                   for b in w["bars"] if b["count"] == 0)
        assert all(p not in [b["high"], b["low"], b["open"], b["close"]]
                   for p in ("999", "9999") for b in w["bars"])


def test_exact_boundary_late_receipt_and_duplicate():
    tape = fixture()
    pre = replay_observed_bars(tape, "2026-01-02T12:00:34Z", 30)[0]["bars"]
    assert pre[-2]["count"] == 2
    assert (pre[-2]["open"], pre[-2]["high"], pre[-2]["low"], pre[-2]["close"]) == (
        "999999999999999", "999999999999999", "1", "1")
    assert pre[-1]["count"] == 0 and pre[-1]["cutoffInside"]
    post = replay_observed_bars(tape, "2026-01-02T12:00:36Z", 30)[0]["bars"]
    assert post[-1]["count"] == 2
    assert (post[-1]["open"], post[-1]["high"], post[-1]["low"], post[-1]["close"]) == (
        "100", "120", "100", "120")


@pytest.mark.parametrize("interval", [0, 20, True, 30.0])
def test_reject_unsupported_intervals(interval):
    with pytest.raises(ValueError, match="unsupported interval"):
        replay_observed_bars(fixture(), "2026-01-02T12:00:36Z", interval)


def test_refuses_future_received_tick():
    view = replay_state(fixture(), "2026-01-02T12:00:36Z")[0]
    with pytest.raises(ValueError, match="evidence clock"):
        observed_bar_window(view, "2026-01-02T12:00:34Z", 30)
