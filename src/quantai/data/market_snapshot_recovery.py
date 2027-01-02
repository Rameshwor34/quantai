"""Generated, provider-neutral observation recovery rehearsal (not a live adapter).

An independently pinned snapshot is a latest-observation anchor, not an order
book, permission to ingest, or evidence of missing historical transactions.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal

from quantai.data.market_capture_store import (
    ID,
    MAX_EVENTS,
    MAX_SEQUENCE,
    MAX_TAPE_BYTES,
    SHA,
    TICKS,
    _bad_constant,
    _object,
    canonical,
    digest,
    exact_keys,
    integer,
    match,
    parse_tape,
    require,
    stamp,
)

SCHEMA = "quantai-market-recovery-v1"
RECEIPT = "quantai-market-recovery-replay-v1"
MAX_PENDING = 128
MAX_EPOCHS = 128


def parse_recovery(raw: bytes) -> tuple[dict, list[dict]]:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_TAPE_BYTES, "bounded recovery bytes")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                          parse_constant=_bad_constant, parse_float=Decimal)
    except (UnicodeDecodeError, RecursionError, ValueError, ArithmeticError) as exc:
        raise ValueError("invalid recovery JSON") from exc
    data = exact_keys(data, {"schema", "scope", "header", "frames"})
    require(data["schema"] == SCHEMA and data["scope"] == "generated_fictional",
            "generated rehearsal only")
    h = exact_keys(data["header"], {"schema", "session", "declaredMaxAgeSeconds", "instruments"})
    # Existing strict header validation accepts exact integral JSON numbers.
    # Normalize only the three documented integer fields before serialization.
    require(type(h["instruments"]) is list and 1 <= len(h["instruments"]) <= 32, "bounded instruments")
    instruments = []
    for item in h["instruments"]:
        item = exact_keys(item, {"id", "market", "display", "venue", "source", "kind", "unit",
                                 "decimals", "firstSequence"})
        instruments.append({**item, "decimals": integer(item["decimals"], 0, 8, "decimals"),
                            "firstSequence": integer(item["firstSequence"], 1, MAX_SEQUENCE, "sequence")})
    normalized = {**h, "instruments": instruments,
                  "declaredMaxAgeSeconds": integer(h["declaredMaxAgeSeconds"], 1, 86400, "age")}
    try:
        header = parse_tape(canonical({**normalized, "events": []}))
    except (TypeError, ValueError, RecursionError, ArithmeticError) as exc:
        raise ValueError("invalid recovery header") from exc
    del header["events"]
    ids = {i["id"] for i in header["instruments"]}
    require(type(data["frames"]) is list and len(data["frames"]) <= MAX_EVENTS, "bounded frames")
    frames = []
    latest = None
    base = {"type", "instrument", "epoch", "receivedUtc"}
    for f in data["frames"]:
        require(type(f) is dict, "invalid frame")
        typ = f.get("type")
        require(typ in ("connect", "disconnect", "delta", "snapshot"), "unknown frame")
        f = exact_keys(f, base | ({"sequence", "eventUtc", "priceTicks"} if typ in ("delta", "snapshot") else set()))
        inst = match(f["instrument"], ID, "instrument")
        require(inst in ids, "unknown instrument")
        epoch = match(f["epoch"], ID, "epoch")
        received = stamp(f["receivedUtc"])
        require(latest is None or received >= latest, "reversed receipt clock")
        latest = received
        row = {"type": typ, "instrument": inst, "epoch": epoch, "receivedUtc": f["receivedUtc"]}
        if typ in ("delta", "snapshot"):
            require(stamp(f["eventUtc"]) <= received, "event after receipt")
            row.update(sequence=integer(f["sequence"], 1, MAX_SEQUENCE, "sequence"),
                       eventUtc=f["eventUtc"], priceTicks=match(f["priceTicks"], TICKS, "price"))
        frames.append(row)
    return header, frames


def snapshot_pin(header: dict, frame: dict) -> str:
    """Canonical normalized frame + immutable complete header, not raw JSON bytes."""
    return digest(canonical({"schema": SCHEMA, "header": header, "snapshot": frame}))


def observation(frame: dict) -> tuple[int, str, str]:
    return frame["sequence"], frame["eventUtc"], frame["priceTicks"]


@dataclass
class State:
    initial: int
    epoch: str | None = None
    epochs: set[str] = field(default_factory=set)
    status: str = "not_connected"
    reason: str = "no_connection"
    highest: int = 0
    recovery_floor: int = 0
    frontier: tuple[int, str, str] | None = None
    last_trusted: tuple[int, str, str] | None = None
    anchor: dict | None = None
    pending: dict[int, tuple[int, str, str]] = field(default_factory=dict)
    accepted: dict[int, tuple[int, str, str]] = field(default_factory=dict)
    ignored_old_epoch: int = 0
    retransmissions: int = 0
    discarded_pre_anchor: int = 0
    recovery_count: int = 0
    gap_count: int = 0

    def halt(self, reason: str) -> None:
        self.status, self.reason = "withheld", reason
        self.pending.clear()
        self.frontier = None

    def observe(self, f: dict, header: dict, pins: set[str]) -> None:
        typ, epoch = f["type"], f["epoch"]
        if typ == "connect":
            if epoch in self.epochs or len(self.epochs) >= MAX_EPOCHS:
                self.halt("reused_or_excess_epoch")
                return
            # Delayed frames from an old epoch cannot become new observations.
            self.epochs.add(epoch)
            self.epoch = epoch
            self.recovery_floor = max(self.initial, self.highest)
            self.pending.clear()
            self.accepted.clear()
            self.frontier = self.anchor = None
            self.status, self.reason = "awaiting_snapshot", "connection_needs_pinned_anchor"
            return
        if epoch != self.epoch:
            if epoch in self.epochs:
                self.ignored_old_epoch += 1
            else:
                self.halt("unannounced_epoch")
            return
        if typ == "disconnect":
            self.halt("disconnected")
            return
        if self.status not in ("awaiting_snapshot", "continuous"):
            # No same-epoch catch-up after a gap/disconnect, even if late missing rows arrive.
            if typ == "delta":
                self.highest = max(self.highest, f["sequence"])
            return
        obs = observation(f)
        seq, event, _ = obs
        if typ == "snapshot":
            if self.status != "awaiting_snapshot":
                self.halt("unexpected_same_epoch_snapshot")
                return
            pin = snapshot_pin(header, f)
            if pin not in pins:
                self.halt("snapshot_not_independently_pinned")
                return
            if seq < self.recovery_floor:
                self.halt("snapshot_below_recovery_floor")
                return
            if self.last_trusted is not None and (event < self.last_trusted[1]
                    or (seq == self.last_trusted[0] and obs != self.last_trusted)):
                self.halt("snapshot_reverses_or_conflicts_with_trusted_frontier")
                return
            if seq in self.pending and self.pending[seq] != obs:
                self.halt("snapshot_conflicts_with_buffer")
                return
            prefix = sorted((q, item) for q, item in self.pending.items() if q > seq)
            previous = obs
            admitted = {seq: obs}
            for q, item in prefix:
                if q != previous[0] + 1 or item[1] < previous[1]:
                    self.gap_count += 1
                    self.halt("snapshot_buffer_not_contiguous")
                    return
                admitted[q] = item
                previous = item
            self.discarded_pre_anchor += sum(q < seq for q in self.pending)
            self.pending.clear()
            self.accepted = admitted
            self.anchor = {"sha256": pin, "sequence": seq, "receivedUtc": f["receivedUtc"]}
            self.highest = max(self.highest, previous[0])
            self.frontier = self.last_trusted = previous
            self.status, self.reason = "continuous", "pinned_anchor_and_contiguous_suffix"
            self.recovery_count += 1
            return
        # Delta: sequence frontier cannot be refreshed by an exact retransmission.
        self.highest = max(self.highest, seq)
        seen = self.pending if self.status == "awaiting_snapshot" else self.accepted
        if seq in seen:
            if seen[seq] != obs:
                self.halt("conflicting_retransmission")
            else:
                self.retransmissions += 1
            return
        if self.status == "awaiting_snapshot":
            if len(self.pending) >= MAX_PENDING:
                self.halt("pre_snapshot_buffer_limit")
                return
            self.pending[seq] = obs
            return
        assert self.frontier is not None
        # A delayed pre-anchor tick cannot support retrospective continuity.
        if self.anchor is not None and seq < self.anchor["sequence"]:
            self.discarded_pre_anchor += 1
            return
        if seq != self.frontier[0] + 1 or event < self.frontier[1]:
            self.gap_count += 1
            self.halt("gap_or_event_clock_reversal")
            return
        self.accepted[seq] = obs
        self.frontier = self.last_trusted = obs

    def result(self, cutoff: str, age: int) -> dict:
        status, reason, latest = self.status, self.reason, None
        if self.status == "continuous":
            assert self.frontier is not None
            seq, event, price = self.frontier
            elapsed = int((stamp(cutoff) - stamp(event)).total_seconds())
            if elapsed > age:
                status, reason = "stale", "observation_aged_out"
            else:
                latest = {"sequence": seq, "eventUtc": event, "priceTicks": price, "ageSeconds": elapsed}
        return {"epoch": self.epoch, "status": status, "reason": reason,
                "currentObservation": latest, "snapshotAnchor": self.anchor,
                "gapCount": self.gap_count, "successfulAnchors": self.recovery_count,
                "ignoredOldEpoch": self.ignored_old_epoch, "retransmissions": self.retransmissions,
                "discardedPreAnchor": self.discarded_pre_anchor}


def replay_recovery(raw: bytes, *, expected_raw_sha256: str, expected_snapshot_pins: list[str],
                    cutoff_utc: str) -> dict:
    require(type(raw) is bytes and 0 < len(raw) <= MAX_TAPE_BYTES
            and digest(raw) == match(expected_raw_sha256, SHA, "raw pin"), "independent raw pin mismatch")
    require(type(expected_snapshot_pins) is list and len(expected_snapshot_pins) <= MAX_EVENTS,
            "invalid snapshot pins")
    pins = {match(p, SHA, "snapshot pin") for p in expected_snapshot_pins}
    require(len(pins) == len(expected_snapshot_pins) and "0" * 64 not in pins, "duplicate/zero snapshot pin")
    cutoff = stamp(cutoff_utc)
    header, frames = parse_recovery(raw)
    states = {i["id"]: State(i["firstSequence"]) for i in header["instruments"]}
    processed = 0
    for f in frames:
        if stamp(f["receivedUtc"]) > cutoff:
            break
        states[f["instrument"]].observe(f, header, pins)
        processed += 1
    return {"schema": RECEIPT, "scope": "generated_fictional_only_no_provider_or_history_repair",
            "session": header["session"], "headerSha256": digest(canonical(header)),
            "rawSha256": expected_raw_sha256, "cutoffUtc": cutoff_utc, "framesProcessed": processed,
            "instruments": [{"id": i["id"], "source": i["source"], "venue": i["venue"],
                             "kind": i["kind"], "unit": i["unit"], "decimals": i["decimals"],
                             **states[i["id"]].result(cutoff_utc, header["declaredMaxAgeSeconds"])}
                            for i in header["instruments"]],
            "historicalContinuityEstablished": False, "actualProviderEntitlementEstablished": False,
            "liveFeedEstablished": False}
