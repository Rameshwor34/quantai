import copy
import json

import pytest

from quantai.data.market_capture_store import canonical, digest
from quantai.data.market_snapshot_recovery import (
    MAX_PENDING,
    parse_recovery,
    replay_recovery,
    snapshot_pin,
)

BASE = "2026-01-02T13:00:"
A = {"id": "A", "market": "us_equity", "display": "Fictional Equity", "venue": "Fictional Venue",
     "source": "fictional", "kind": "trade", "unit": "USD", "decimals": 2, "firstSequence": 10}
B = {**A, "id": "B", "market": "index_reference", "kind": "index_value", "unit": "POINTS"}


def t(sec):
    return f"{BASE}{sec:02d}Z"


def ctl(typ, sec, epoch="e1", inst="A"):
    return {"type": typ, "instrument": inst, "epoch": epoch, "receivedUtc": t(sec)}


def tick(typ, seq, sec, *, event=None, epoch="e1", inst="A", price="1000"):
    return {**ctl(typ, sec, epoch, inst), "sequence": seq,
            "eventUtc": t(sec if event is None else event), "priceTicks": price}


def pack(frames, age=30):
    return {"schema": "quantai-market-recovery-v1", "scope": "generated_fictional",
            "header": {"schema": "quantai.market-tape.v1", "session": "generated-session",
                       "declaredMaxAgeSeconds": age, "instruments": [A, B]},
            "frames": frames}


def review(frames, sec=20, *, unpin=False, age=30, pins=None):
    raw = canonical(pack(frames, age))
    header, parsed = parse_recovery(raw)
    if pins is None:
        pins = [] if unpin else [snapshot_pin(header, f) for f in parsed if f["type"] == "snapshot"]
    return replay_recovery(raw, expected_raw_sha256=digest(raw), expected_snapshot_pins=pins, cutoff_utc=t(sec))


def state(*args, **kwargs):
    return review(*args, **kwargs)["instruments"][0]


def init():
    return [ctl("connect", 1), tick("snapshot", 10, 2)]


def test_prefetch_and_atomic_snapshot_buffer():
    frames = [ctl("connect", 1), tick("delta", 12, 2, event=2), tick("delta", 11, 3, event=1),
              tick("snapshot", 10, 4, event=0), tick("delta", 13, 5)]
    for cutoff in (1, 2, 3):
        s = state(frames, cutoff)
        assert s["status"] == "awaiting_snapshot" and s["currentObservation"] is None
    s = state(frames, 4)
    assert s["currentObservation"] == {"sequence": 12, "eventUtc": t(2), "priceTicks": "1000", "ageSeconds": 2}
    assert s["snapshotAnchor"]["sequence"] == 10
    assert state(frames, 5)["currentObservation"]["sequence"] == 13


def test_gap_isolation_and_recovery_not_history_repair():
    frames = init() + [ctl("connect", 3, inst="B"), tick("snapshot", 10, 4, inst="B"),
                       tick("delta", 12, 5), tick("delta", 11, 6, event=4),
                       tick("delta", 11, 7, inst="B"), ctl("connect", 8, "e2"),
                       tick("delta", 99, 9), tick("delta", 13, 10, epoch="e2"),
                       tick("snapshot", 12, 11, event=5, epoch="e2")]
    for sec in (5, 6, 7, 8, 9, 10):
        r = review(frames, sec)
        assert r["instruments"][0]["currentObservation"] is None
        assert r["instruments"][1]["status"] == "continuous"
    r = review(frames, 11)
    s, b = r["instruments"]
    assert s["currentObservation"]["sequence"] == 13 and s["successfulAnchors"] == 2
    assert s["gapCount"] == 1 and s["ignoredOldEpoch"] == 1
    assert b["currentObservation"]["sequence"] == 11 and b["kind"] == "index_value"
    assert not r["historicalContinuityEstablished"] and not r["liveFeedEstablished"]


@pytest.mark.parametrize("frames,reason", [
    ([ctl("connect", 1), tick("delta", 12, 2), tick("snapshot", 10, 3, event=1)], "snapshot_buffer_not_contiguous"),
    ([ctl("connect", 1), tick("delta", 11, 2, event=1), tick("snapshot", 10, 3, event=2)], "snapshot_buffer_not_contiguous"),
    ([ctl("connect", 1), tick("delta", 10, 2, price="999"), tick("snapshot", 10, 3, event=2)], "snapshot_conflicts_with_buffer"),
    (init() + [tick("delta", 11, 3, event=1)], "gap_or_event_clock_reversal"),
    (init() + [tick("delta", 12, 3), tick("snapshot", 12, 4)], "gap_or_event_clock_reversal"),
    (init() + [tick("snapshot", 11, 3)], "unexpected_same_epoch_snapshot"),
    (init() + [ctl("disconnect", 3), tick("delta", 11, 4)], "disconnected"),
    (init() + [ctl("connect", 3)], "reused_or_excess_epoch"),
    (init() + [tick("delta", 11, 3, epoch="unexpected")], "unannounced_epoch"),
    (init() + [tick("delta", 11, 3), tick("delta", 11, 4, event=3, price="1001")], "conflicting_retransmission"),
    (init() + [tick("delta", 15, 3), ctl("connect", 4, "e2"), tick("snapshot", 14, 5, epoch="e2")],
     "snapshot_below_recovery_floor"),
    (init() + [ctl("connect", 3, "e2"), tick("snapshot", 10, 4, epoch="e2", event=2, price="1001")],
     "snapshot_reverses_or_conflicts_with_trusted_frontier"),
    (init() + [ctl("connect", 3, "e2"), tick("snapshot", 11, 4, epoch="e2", event=1)],
     "snapshot_reverses_or_conflicts_with_trusted_frontier"),
])
def test_fail_closed_recovery_reasons(frames, reason):
    s = state(frames)
    assert s["status"] == "withheld" and s["reason"] == reason and s["currentObservation"] is None


def test_unpinned_and_cross_session_snapshot_not_admitted():
    frames = init()
    assert state(frames, unpin=True)["reason"] == "snapshot_not_independently_pinned"
    header, parsed = parse_recovery(canonical(pack(frames)))
    for field, value in (("session", "different"), ("declaredMaxAgeSeconds", 31)):
        other = {**header, field: value}
        assert state(frames, pins=[snapshot_pin(other, parsed[-1])])["reason"] == "snapshot_not_independently_pinned"


def test_snapshot_pins_are_bound_to_receipt_clock_and_epoch():
    header, frames = parse_recovery(canonical(pack(init())))
    for name, value in (("receivedUtc", t(3)), ("epoch", "e2"), ("priceTicks", "1001"), ("instrument", "B")):
        assert state(init(), pins=[snapshot_pin(header, {**frames[-1], name: value})])["currentObservation"] is None


def test_snapshot_later_same_epoch_not_a_recovery_after_unpinned():
    frames = init() + [tick("snapshot", 11, 3)]
    header, parsed = parse_recovery(canonical(pack(frames)))
    s = state(frames, pins=[snapshot_pin(header, parsed[-1])])
    assert s["reason"] == "snapshot_not_independently_pinned"


def test_dedup_does_not_refresh_source_clock():
    frames = init() + [tick("delta", 11, 3), tick("delta", 11, 8, event=3)]
    s = state(frames, 8, age=5)
    assert s["currentObservation"]["ageSeconds"] == 5 and s["retransmissions"] == 1
    s = state(frames, 9, age=5)
    assert s["status"] == "stale" and s["currentObservation"] is None


def test_discard_pre_snapshot_delta_without_history_claim():
    frames = [ctl("connect", 1), tick("delta", 10, 2), tick("snapshot", 11, 3),
              tick("delta", 10, 4, event=2)]
    s = state(frames, 4)
    assert s["discardedPreAnchor"] == 2 and s["currentObservation"]["sequence"] == 11


def test_buffer_limit():
    frames = [ctl("connect", 1)] + [tick("delta", q, 2) for q in range(10, 10 + MAX_PENDING + 1)]
    assert state(frames)["reason"] == "pre_snapshot_buffer_limit"


def test_same_second_atomic_prefix():
    frames = [ctl("connect", 1), tick("delta", 11, 2), tick("snapshot", 10, 2, event=1)]
    assert state(frames, 1)["status"] == "awaiting_snapshot"
    assert state(frames, 2)["currentObservation"]["sequence"] == 11


@pytest.mark.parametrize("field,value", [
    ("scope", "user_declared_authorized_local_only"), ("schema", "v2"), ("frames", [None]),
    ("frames", [{"type": "order"}]), ("frames", [ctl("connect", 2), ctl("connect", 1)]),
    ("frames", [tick("delta", 10, 1, event=2)]), ("frames", [tick("delta", True, 1)]),
    ("frames", [tick("delta", 10, 1, price="0")]), ("frames", [ctl("connect", 1, inst="unknown")]),
    ("frames", [{**ctl("connect", 1), "secret": "x"}]),
])
def test_invalid_schema(field, value):
    d = pack(init())
    d[field] = value
    with pytest.raises(ValueError):
        parse_recovery(canonical(d))


def test_strict_json_and_raw_pin():
    raw = canonical(pack(init()))
    with pytest.raises(ValueError):
        replay_recovery(raw, expected_raw_sha256="0" * 64, expected_snapshot_pins=[], cutoff_utc=t(20))
    with pytest.raises(ValueError):
        parse_recovery(raw.replace(b'"scope":', b'"scope":"generated_fictional","scope":', 1))
    with pytest.raises(ValueError):
        parse_recovery(raw.replace(b'"sequence":10', b'"sequence":10.00000000000000001'))
    with pytest.raises(ValueError):
        parse_recovery(raw.replace(b'"sequence":10', b'"sequence":NaN'))


@pytest.mark.parametrize("pins", [["0" * 64], ["a" * 64, "a" * 64], ["not-a-pin"], [1]])
def test_invalid_snapshot_pins(pins):
    with pytest.raises(ValueError):
        state(init(), pins=pins)


def test_earlier_cutoff_uses_no_future_state():
    frames = init() + [tick("delta", 11, 3), tick("delta", 13, 5), ctl("connect", 6, "e2")]
    a = review(frames, 3)
    b = review(frames[:3], 3)
    assert a["instruments"] == b["instruments"] and a["framesProcessed"] == b["framesProcessed"] == 3
    assert a["rawSha256"] != b["rawSha256"]  # pin binds the complete supplied file, not the prefix


def test_replay_deterministic_and_no_mutation():
    frames = init()
    d = copy.deepcopy(frames)
    assert review(frames) == review(frames) and frames == d
    assert json.loads(canonical(review(frames))) == review(frames)


def test_independently_enumerated_buffer_permutations_and_holes():
    from itertools import combinations, permutations

    # An independently specified prefix oracle: no holes between 10 and highest
    # buffered sequence, irrespective of arrival permutation.
    count = 0
    for n in range(5):
        for subset in combinations(range(11, 15), n):
            for arrival in permutations(subset):
                frames = [ctl("connect", 1)] + [
                    tick("delta", seq, sec, event=seq - 10)
                    for sec, seq in enumerate(arrival, 10)
                ] + [tick("snapshot", 10, 15, event=0)]
                s = state(frames, 15)
                highest = max(subset, default=10)
                contiguous = set(subset) == set(range(11, highest + 1))
                assert (s["status"] == "continuous") == contiguous
                assert s["currentObservation"] == (
                    {"sequence": highest, "eventUtc": t(highest - 10), "priceTicks": "1000",
                     "ageSeconds": 15 - (highest - 10)} if contiguous else None
                )
                count += 1
    assert count == 65


def test_frozen_demo_and_cli_actual_entrypoint(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    source = root / "scripts/fixtures/market_recovery_demo.json"
    report = json.loads((root / "reports/product_market_recovery_demo_review.json").read_text())
    assert report["rawSha256"] == "9071b61b24dc9074f037ead3ee36dba5475003df0308bf3e1048b77d8d2b5edd"
    assert report["snapshotPins"] == [
        "aba7a637ea2be749f2255d1903e1ca34aeb4f48013cb5852fcf7136a6ad0eb8b",
        "0909c77b096d937fb8d5d067b7f495bf85bdff4ed9f89bd53dca98b2733e1a6b",
        "64decb171b61fd6cca132297e76b8eb53e672e722fa9edd05c247209f4fa4747",
    ]
    expected = [
        (None, None), (None, None), (12, None), (12, 10), (None, 10),
        (None, 11), (None, 11), (None, 11), (15, 11), (None, 11), (None, None),
    ]
    args = [sys.executable, str(root / "scripts/review_market_recovery.py"),
            "--source", str(source), "--expected-raw-sha256", report["rawSha256"]]
    for pin in report["snapshotPins"]:
        args.extend(["--expected-snapshot-pin", pin])
    raw = source.read_bytes()
    for prior, expected_seq in zip(report["cutoffs"], expected, strict=True):
        current = replay_recovery(raw, expected_raw_sha256=report["rawSha256"],
                                  expected_snapshot_pins=report["snapshotPins"], cutoff_utc=prior["cutoffUtc"])
        assert current == prior
        assert tuple(i["currentObservation"]["sequence"] if i["currentObservation"] else None
                     for i in current["instruments"]) == expected_seq
    out = subprocess.run(args + ["--cutoff-utc", t(13)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == report["cutoffs"][8]
    invalid = tmp_path / "mutated.json"
    invalid.write_bytes(raw + b" ")
    args[args.index("--source") + 1] = str(invalid)
    out = subprocess.run(args + ["--cutoff-utc", t(13)], capture_output=True, text=True, check=False)
    assert out.returncode == 2 and json.loads(out.stdout)["status"] == "blocked"
