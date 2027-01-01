"""Generated-only Python SQLite capture/TypeScript replay cross-check fixture."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data import market_capture_store as store  # noqa: E402
from quantai.data.market_capture_recovery import backup_generated, restore_generated  # noqa: E402
from quantai.data.market_observed_bars import INTERVALS, observed_bar_window  # noqa: E402


def utc(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def witness(input_path: Path) -> list[dict]:
    fixtures = json.loads(input_path.read_text("utf-8"))
    if not isinstance(fixtures, list) or len(fixtures) != 4:
        raise ValueError("four generated fixtures required")
    records = []
    with tempfile.TemporaryDirectory(prefix="quantai-capture-parity-") as directory:
        for i, fixture in enumerate(fixtures):
            original = store.parse_tape(store.canonical(fixture))
            receipts = list(dict.fromkeys(row["receivedUtc"] for row in original["events"]))
            if len(receipts) != 8 or len(original["events"]) != 30:
                raise ValueError("incorrect generated fixture shape")
            split = next(j for j, row in enumerate(original["events"]) if row["receivedUtc"] == receipts[4])
            batches = [original["events"][:split], original["events"][split:]]
            captures = [utc(store.stamp(batch[-1]["receivedUtc"]) + timedelta(seconds=15)) for batch in batches]
            db = Path(directory) / f"fictional-{i}.sqlite"
            head = store.initialize(db)["head_sha256"]
            for batch, capture in zip(batches, captures, strict=True):
                raw = store.canonical({**original, "events": batch})
                result = store.append(db, raw, expected_raw_sha256=store.digest(raw), expected_head=head,
                                      rights_scope=store.RIGHTS[0], captured_at_utc=capture)
                head = result["head_sha256"]
            times = sorted(set(receipts + captures + [
                utc(store.stamp(receipts[0]) - timedelta(seconds=1)),
                utc(store.stamp(receipts[-1]) + timedelta(seconds=original["declaredMaxAgeSeconds"] + 1)),
            ]))
            cases = []
            backup, payload = backup_generated(db, expected_head=head)
            recovered = Path(directory) / f"recovered-{i}.sqlite"
            restore_generated(recovered, payload, expected_head=head,
                              expected_backup_sha256=backup["backup_sha256"])
            for cutoff in times:
                for clock in store.CLOCKS:
                    before = store.replay(db, expected_head=head, cutoff_utc=cutoff, clock=clock)
                    receipt, raw = store.replay(recovered, expected_head=head, cutoff_utc=cutoff, clock=clock)
                    if (receipt, raw) != before:
                        raise ValueError("restored archive replay differs from original")
                    state = store.replay_state(store.parse_tape(raw), cutoff) if raw is not None else None
                    cases.append({"cutoff": cutoff, "clock": clock, "receipt": receipt,
                                  "raw": raw.decode("ascii") if raw is not None else None,
                                  "state": state, "observed_bar_digests": {
                                      str(interval): store.digest(store.canonical([
                                          observed_bar_window(v, cutoff, interval) for v in state]))
                                      for interval in INTERVALS
                                  } if state is not None else None})
            records.append({"original": original, "split": split, "captures": captures, "cases": cases,
                            "recovery": {"backup": backup, "compared_cutoff_clock_cases": len(cases)}})
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generated-tapes", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.generated_tapes.stat().st_size > 4 * store.MAX_TAPE_BYTES:
        raise ValueError("fixture exceeds bounds")
    records = witness(args.generated_tapes)
    with args.out.open("xb") as target:
        target.write(store.canonical(records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
