# Market capture: pinned offline disaster recovery

## Scope
The append-only market archive previously verified an available database but had no
portable, pinned restoration path after local storage loss. A new CLI workflow
creates an exact bounded backup of a **declared fictional** session and restores it
into a new SQLite archive. This is a generated-data operational rehearsal, not a
backup policy or operational guarantee for licensed feeds or customer records.

- The snapshot is read in one verified transaction, preserving each original raw
  batch byte-for-byte (including whitespace), its capture declaration, predecessor,
  digest, and exact head. A separate caller-held archive head is mandatory.
- A canonical ASCII JSON envelope carries exact base64 bytes; before building any
  destination, restore checks a **separately retained** SHA-256 of the entire
  backup, schema, ordinal, chain, scope, bytes, and configured bounds. A checksum
  is not a signature; a pin copied from an untrusted replacement is not independent.
- Restore builds a private staging database, verifies complete semantic replay,
  SQLite quick_check, and exact re-serialized backup after reopening the committed
  database. New destination publication uses an exclusive hard link, not an unsafe
  overwrite or partial copy. A filesystem without hard-link support fails closed.
  File sync and an atomic link do not establish physical power-loss durability;
  mount/directory sync, encryption, storage service, retention and operator review
  are distinct production requirements.
- External legacy and pinned durable rights scopes are both refused, even when the
  declared rights record permits local use. A backup extends retention and may
  constitute a separate copy; copying actual feeds, automatic/cloud backup and
  real-account restore are intentionally not enabled. The fictional scope itself
  remains an operator declaration, not provenance authentication.

## Reproduce the CLI recovery
Use the two generated fixtures from [capture store](product_market_capture_store.md)
and a new ignored local file. Keep the receipt head and backup pin independently
of the archive and backup. The example below assumes the generated archive head
is the exact one shown; a stale head will be rejected.

```bash
python scripts/review_market_capture.py backup-generated \
  --db data/demo-capture.sqlite \
  --expected-head 5397d4e59ace894c2b3610669c7ec8238243d7a9201f387d63f24787d3c90279 \
  --out data/demo-recovery.market-backup.json

python scripts/review_market_capture.py restore-generated \
  --db data/demo-restored.sqlite \
  --source data/demo-recovery.market-backup.json \
  --expected-head 5397d4e59ace894c2b3610669c7ec8238243d7a9201f387d63f24787d3c90279 \
  --expected-backup-sha256 c3d66165aabda0b348bb97eb7e0db7c7db57277557238f601da7adfba4f2dc1c
```

## Verification
- Actual CLI generated-fixture rehearsal: two batches, 30 observations across four
  fictional markets, 7,787 raw bytes, 11,232 backup bytes. The source database was
  moved out of the expected location (not deleted) before restore. Capture-only
  replay output and replay receipt compared byte-for-byte before and after restore;
  identical tape SHA-256
  `ab96257c9d3236dc8b03f76855623c7b7ffc27ec762e2a3b487e5f4ebbb55ae4`.
  Sequence-gap, stale and two within-declared-age states remained unchanged.
  The recovered tape remains compatible with the existing Market Terminal importer;
  no new browser or native interface was added.
- 32 new generated tests cover both replay clocks at 16 cutoffs, continuation
  from the restored exact head, genesis, wrong pins, semantic and byte corruption
  even with recomputed backup digest, scope restrictions, invalid tape with a valid
  chain, source tampering, collision and dangling symlink refusal, failed publish
  cleanup, simultaneous restore attempts, actual CLI commands, maximum cumulative
  4 MiB raw/128 batches/1,600 observations and exact replay equivalence.
- No actual-market backup, commercial display, production disaster-recovery drill,
  account/personal data storage, signed release, or licensed streaming claim.
  The 320-findings tracking classification stays unchanged.

- Existing Python/TypeScript capture parity now uses restored archives. Four
  independent generated two-batch snapshots are reconstituted, and 96 cutoff/clock
  replay results are compared exactly with the original databases before checking
  288 instrument states, 1,440 interval windows and 34,560 chart bins. Node
  independently rebuilds the raw batch commitments, chain and canonical backup
  SHA-256 rather than trusting the Python reported digest. The witness remains
  620,152 bytes, within the existing 4 MiB admission cap.
- All 186 focused capture/recovery/source-rights/interval/trial tests passed;
  repository Ruff check passed. Hosted full cross-platform validation is pending.
- Actual Chromium 152.0.7977.0 browser regression: restored-archive witness imported
  successfully in all six retained Market Terminal journeys (320/390/1440 pixels,
  root and scoped). Reused digest-verified optimized artifacts from the preceding
  green CI run because UI code is unchanged; this tested the recovered JSON import,
  exact interval charts, responsive layout, and existing loaded-state accessibility
  checks, not commercial or native release readiness. Independently corrupting the
  supplied backup digest caused the Node compatibility verifier to reject it.
