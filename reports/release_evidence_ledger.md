# Local historical release evidence ledger

Maintain a compact, reproducible sequence of exact historical source/test
handoffs, without treating document successors or current HEAD as tested.
A release engineer supplies the prior reviewed archive, seven evidence-role
pins, runner declaration, and independently retained handoff digest for
each entry. Native handoff verification rechecks committed archive bytes,
modes, selected checker identity, original JUnit, selection, reconciliation,
and skip-policy inputs. No test pass or release status is inferred from a
ledger hash alone.

The input recipe schema is `quantai-release-evidence-ledger-input-v1`.
It contains only `schema` and an ordered `entries` array (one to eight).
Every entry contains exactly these keys:
`revision, archive, archive_sha256, inventory_sha256, evidence_dir,
evidence_pins, platform, handoff, handoff_sha256`.
The evidence-pins object uses the seven roles already documented in
[release test handoff](release_test_handoff.md). Paths are strict relative
paths within an explicitly supplied local base; the receipt omits paths and
raw test names. Preserve all originating artifacts privately and supply
independent reviewed SHA-256 pins, not digests guessed from a failed run.

Genesis admits exactly one entry. To append, supply the complete recipe
including the new entry, the old receipt and its independently retained pin.
Exactly one new entry may be appended. All prior entries are recomputed;
their canonical ledger bytes must equal the externally pinned predecessor.
No duplicated revision, package, inventory, handoff, or complete role-set
identity; adjacent revisions must follow an exact non-merge linear Git
history of at most 64 commits. Reverse, divergent, missing, and merged
ancestry refuse, not a best-effort merge. An identical individual role
(e.g. JUnit bytes) across revisions is allowed and does not substantiate
independent executions. Intermediate revisions are not labeled tested.

Example (substitute actual independently reviewed pins and local paths):

```powershell
python scripts/review_release_evidence_ledger.py --repo . --base C:\evidence --recipe C:\evidence\genesis.json --recipe-sha256 <recipe-pin> --write C:\evidence\ledger1.json
python scripts/review_release_evidence_ledger.py --repo . --base C:\evidence --recipe C:\evidence\append.json --recipe-sha256 <new-recipe-pin> --predecessor C:\evidence\ledger1.json --predecessor-sha256 <old-ledger-pin> --write C:\evidence\ledger2.json
python scripts/review_release_evidence_ledger.py --repo . --base C:\evidence --recipe C:\evidence\append.json --recipe-sha256 <new-recipe-pin> --predecessor C:\evidence\ledger1.json --predecessor-sha256 <old-ledger-pin> --verify C:\evidence\ledger2.json --receipt-sha256 <new-ledger-pin>
```

Persistence never overwrites. Each entry has an exact digest linked to the
previous entry digest; the canonical receipt commits all entries. No timings,
paths, or pooled test counts. This is append-only relative to the independently
pinned predecessor; it is not a globally immutable log, cryptographic runner
authentication, signer proof, semantic test equivalence, current test
execution, package deployment, commercial clearance or release authority.
Missing evidence or changed checker source requires separate explicit review.

## Local historical witness (2026-12-26)

Two exact independent genesis replays and two exact independent append
replays used prior *actual reported* M2560 and M2600 handoffs. The cumulative
receipt does not assert an independently rerun test suite or a current
revision result. Source/test scope:

| Tested revision | Unit reported / passed / skipped | Leakage reported / passed |
| --- | --- | --- |
| 75a4464d008c2d00acaddba7b8e260f2c8f2e38f | 5315 / 5313 / 2 | 26 / 26 |
| cfef44906081f482399c09091abc7791266f6b2c | 5377 / 5375 / 2 | 26 / 26 |

No failures/errors in those separately admitted reported suites. M2560
handoff SHA-256 `03bf05e6e993f25b8484b52c7fe9659b136c800b45a093c19bcbe7012f4062b8`;
M2600 `8f84a94843f8dc57bbceb9fdf9f07190af15da671f33d787d42cf2c70487102b`.
Genesis exact replay 2372 bytes,
`62245f727f9f6a988db58441aaf798689226b0dd4f7e7f692dd3dd857073b4d5`.
Append exact replay 3989 bytes,
`dc2530052ed33729ac02ef18a9c1efecacd8484f314267bbe0791a568a4fd5c3`.
Eight verified linear commits between tested revisions; ordered-revision
list digest `41240398e1c9761945ae11ffacf3603bf0d1239399b012ae1f648adff2752ff8`.
The original local archives, evidence and recipes remain private. This is
historical evidence bookkeeping, not new test execution or release authority.
