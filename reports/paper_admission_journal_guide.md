# Local immutable generated identity registry journal (M2009–2016)

The original M1057 paper journal appends bytes inside one mutable file and refuses torn records or stale writer locks; it does not independently know a valid tail was removed. M2000 implements only in-memory identity registry checkpoint reconstruction. This distinct journal uses immutable local per-event preparation and committed segments with an independent retained high-water anchor; it persists synthetic identity commitments through interruption, not financial orders. It requires a local filesystem with same-directory hard-link support and fails closed otherwise.

| Milestone | Acceptance and value |
|---|---|
| M2009 | Bind existing generated M2000 event fixture and explicit independent retained anchor plan (genesis, 6, 7, 8, 33). Verifiable identity-registry reconstruction. |
| M2010 | Canonical bounded event segments hash-link exact ordinal, predecessor, fixture event, registry post-state and observed result; no duplicated/skipped/reordered/tampered record accepted. |
| M2011 | Exclusive write of a preparation file, flush/fsync, readback, then atomic no-overwrite same-directory hard-link publication of complete bytes. Retain preparation evidence. Not a power-loss guarantee. |
| M2012 | Explicitly separate verified committed high-water anchor from next exact prepared/unpublished file. Old anchor refused after commit; prepared file does not silently advance state. |
| M2013 | Resume only exact preparation and independently expected next tip on another process, persistent source/identity/epoch commitments retained. Abrupt process exit after preparation is tested. |
| M2014 | Damaged/torn unpublished file preserved; no overwrite, truncation, deletion or auto repair. Explicit fork of exact verified committed prefix to a separate new directory, refuse nested/reused target, original evidence unchanged. |
| M2015 | Detect whole-tail rollback against externally retained count/tip, altered record, fake copied rather than linked publication, unexpected entries and stale retries. |
| M2016 | Portable redacted immutable receipt from actual verified on-disk journal, no output inside journal, exclusive output, exact re-verification across two independently constructed journals. No actual orders, accounts, credentials, fees, or paid dependency. |

Preparation and record are intentionally retained as two directory entries referring to the same immutable file; this is a cooperating-process local integrity witness, not OS-enforced immutability, a distributed lock, hostile filesystem sandbox, transaction log, or power-loss guarantee. A noncooperating writer can modify files; exact retained anchors and record comparison detect changes only when the independently trusted fixture and anchor are retained. Directory publication durability after sudden power loss is not guaranteed. A missing genesis or damaged committed segment fails closed rather than allowing fork. Torn pending data may be explicitly forked only from a verified committed prefix; preserve original evidence. Never clear a pending file or infer that an order was absent.

All fixture events are synthetic M2000 identity-registry records; the journal does not add or emit any real or simulated order, calculate balances or make admission decisions. Existing M2000 registry owns the event semantics and authorization remains false.

Example from repo root (use separate nonexistent output directory):

    python -I -B scripts/audit_paper_admission_journal.py create --plan scripts/fixtures/paper_admission_journal_plan.json --expected-plan-sha256 94f9aa7ba978036179d77e03150e25724b4dde80ec1378cc80b16d5f34426c55 --fixture scripts/fixtures/paper_admission_fence.json --journal local.generated.journal

Same common arguments for advance --ordinal 0 --target-ordinal 6; prepare --ordinal 6; recover --ordinal 6; verify --ordinal 7. The independent plan contains both retained prior and candidate next anchors; recovery requires both. Continue with advance --ordinal 7 --target-ordinal 33. Write a receipt outside the journal with receipt --ordinal 33 --out local.generated.receipt.json. Verify with verify-receipt --ordinal 33 --receipt local.generated.receipt.json --expected-receipt-sha256 HASH. A torn unpublished preparation requires a new separate journal directory via fork --ordinal 6 --target local.generated.fork; it never changes or deletes the old directory.

Generated witness: one complete journal resumed from exact preparation after checkpoint 6, another independently reconstructed from a committed prefix with a deliberately damaged unpublished preparation and advanced to 33. The journals' exact final tipped registry state and receipt are identical, while damaged source evidence is retained. Tests include an actual subprocess os._exit(73) after fsynced preparation and before publication, then recovery in a separate process; this is not a host power-outage test.
