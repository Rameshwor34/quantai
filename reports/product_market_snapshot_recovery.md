# Market Terminal phase 4: independent snapshot and reconnect rehearsal

This is a bounded **generated** test of the future source adapter boundary, not
a provider adapter, trading tool, licensed feed, exchange order book, or history
repair. The previous local-only tape and rights-bound archive remain unchanged:
the browser cannot import arbitrary files in this distinct recovery format. A
separate interactive Market Terminal panel now presents the exact precomputed
generated Python report at all eleven receipt cutoffs. The rehearsal remains
deliberately not an external-input or persistence path. Real
provider integration must implement, document and test its specific protocol
and rights first; no synthetic identity, independently supplied hash or
self-declaration authenticates an exchange or grants data rights.

## Contract

`src/quantai/data/market_snapshot_recovery.py` reads at most 384 KiB, 32
predeclared instruments and 1,600 frames, using the existing strict normalized
tape header and exact integer tick/sequence/UTC rules. It requires the exact
input byte SHA-256 and separately retained snapshot pins. Pins bind a normalized
snapshot frame (instrument, epoch, sequence, price, event and receipt UTCs) and
the entire immutable header (session, identities, kinds, units, decimal scales,
initial sequences, declared age). The raw input SHA also identifies the suffix,
so full-file pins differ between a prefix-only input and a longer recording.
The predeclared header is known at every cutoff; this exercise does not
establish the clock on which an actual capture first became accessible.

The replay consumes frames in declared nondecreasing receipt-clock order and
uses all records in a same-second group atomically at a cutoff. A cutoff before
the snapshot cannot expose its price even when its event timestamp is earlier.

| Condition | Behavior |
|---|---|
| New connection | Unique per-instrument epoch; discard prior working buffer and withhold until pinned anchor. |
| Delta before snapshot | Buffer at most 128 distinct sequences; exact repeated observations do not refresh age. |
| Snapshot | Must be independently pinned and at or ahead of initial/previous observed sequence floor; no clock reversal or conflict against the last trusted observation. |
| Buffered events after anchor | Order by sequence, require contiguous increment and nondecreasing event UTC before making any suffix current. Discard earlier observations, count them, do not claim continuous history. |
| Live-style delta after anchor | Require next sequence and nondecreasing event time; exact observation retransmission ignored, conflicting retransmission halts. |
| Gap, buffer hole, conflict, clock reversal, invalid/unpinned snapshot | Suppress the current observation; delayed missing rows or another snapshot in the same epoch do not repair the state. Isolate to that instrument. |
| Disconnect or explicit reconnect | Suppress until a fresh epoch with a matching independently pinned latest-observation snapshot and reconciled buffer. Old-epoch frames cannot alter new epoch; unknown/reused epochs fail closed. |
| Age greater than declared limit | Report stale, no current observation; exactly at limit is still eligible. Retained anchor is provenance, not current price. |

A source-issued latest-observation anchor is **not** a book snapshot, a verified
trade, or proof that all earlier trades exist. The same source-session monotonically
increasing sequence model is stipulated; source-specific reset, wrap-around,
multi-channel identifiers, book deltas, bid/ask depth, exchange clock uncertainty,
network reconnect/backoff, rate limits, sequence overlap ranges, authenticated
venue identity, synchronized executable state, and fills are absent. A source
that resets its sequence needs a separately identified and verified model, not
relaxation of the recovery floor. No actual provider access, market data,
authorized retention, external transfer, AI training, or trading is enabled.

## Reproducible generated review

`scripts/fixtures/market_recovery_demo.json` contains 14 generated frames across
a fictional equity and index reference. In `reports/product_market_recovery_demo_review.json`
the eleven fixed receipt cutoffs preserve all unavailable states and one genuine
synthetic gap before recovery. An old epoch's sequence 99 is ignored while the
new epoch awaits anchor 14; after applying buffered delta 15, A's current sequence
is 15. B remains available through A's gap and reconnect and eventually ages out.
A disconnects once more. Neither has a current observation at the last cutoff.

Run the actual CLI with pins fixed in the generated evidence:

```bash
python scripts/review_market_recovery.py \
  --source scripts/fixtures/market_recovery_demo.json \
  --expected-raw-sha256 9071b61b24dc9074f037ead3ee36dba5475003df0308bf3e1048b77d8d2b5edd \
  --expected-snapshot-pin aba7a637ea2be749f2255d1903e1ca34aeb4f48013cb5852fcf7136a6ad0eb8b \
  --expected-snapshot-pin 0909c77b096d937fb8d5d067b7f495bf85bdff4ed9f89bd53dca98b2733e1a6b \
  --expected-snapshot-pin 64decb171b61fd6cca132297e76b8eb53e672e722fa9edd05c247209f4fa4747 \
  --cutoff-utc 2026-01-02T13:00:13Z
```

The pins for the fictional fixture are published only to reproduce this exercise;
a real independent pin must not simply be computed from untrusted input and
accepted as authorization. The CLI reports withheld instruments as meaningful
outcomes and rejects invalid bytes or pins with exit 2, without leaking input
paths or payloads. The generated test suite also examines all 65 permutations of
all subsets of four buffered post-anchor sequence numbers against an independent
contiguity oracle, plus hostile raw and snapshot pins, same-second prefix,
late delta, cross-session, clock and stale cases. The new 41 focused tests and
82 previous rights/archive tests passed locally (123 in total); hosted validation
for this exact revision is a separate gate.

Audit Q106 stays `partial_evidence_gate`: actual rights-cleared source protocol
and chronology, executable simultaneous quotes/depth and native fill calibration
remain absent. Q291/Q298 and the prior 323 financial research artifacts remain
unchanged. No scientific validity, commercial or release claim.

## Generated browser viewer

The Market Terminal panel reuses the committed generated report directly: one
select and previous/next/reset controls; separate equity and index status cards,
current value/sequence only when admitted, previous anchor separately identified,
old-epoch gap counts, and a provenance hash. It is not an interactive adapter or
a Python/TypeScript recovery algorithm parity claim. Both scope and root
production exports, plus actual Chromium 152 at 320, 390 and 1440, passed all
six existing Market Terminal journeys including the existing local archive
import and all eleven generated recovery cutoffs (132 instrument-state
comparisons total). It retained explicit withheld values, no overflow, no
external/write requests and zero detected tagged accessibility violations in
the selected loaded scan; incomplete manual contrast reviews remain.

Hosted run 52841959707 for the preceding core failed one mobile
touch-to-keyboard focus test (181/182). No blank destination was observed.
The empty diagnostic trace was caused by a noninvoked init-script function,
independently reproduced in Chromium 152. The corrected harness invokes the
script, checks trace installation, activates the actual page and verifies
document/trigger focus before a native Space key, retaining actual touch,
keydown, keyup, zero-detail click and focus events. This is a test-readiness
and diagnostic correction, not proof of the timeout's application root cause.
The corrected local Chromium 152 harness passed 364/364 full root/scoped
navigation checks and forty additional independent focus journeys, all
with actual event traces. The core hosted lint job separately passed 7,961
Python tests (all 26 leakage; one policy-admitted skip), but its web failure
skipped native builds. The exact failed hosted receipt and local positive/negative evidence are
preserved in `product_market_recovery_ui_review.json`. Hosted verification of
the viewer and corrected harness is a separate gate.
