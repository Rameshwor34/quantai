# Offline forward-paper immutable checkpoint and recovery (M1209–M1216)

This module complements the existing generated forward-paper scheduler and
local paper journal without changing their APIs. It is verify-and-recompose:
a checkpoint contains aggregate state, source/cutoff commitments and trace
digests, not serialized mutable engine state. Exact earlier fixtures are
still required. Recovery deterministically replays the prefix and extended
fixture, not constant-time state restoration or distributed crash recovery.
No live feed, broker, credentials, real orders, recommendations, cloud fees,
or paid data. Included fixtures are generated known arithmetic; a locally
supplied fixture is not authenticated provider data or verified strategy causality.

| Milestone | Deliverable | Industry/research value |
|---|---|---|
| M1209 | Independently pinned signal/quote fixture and complete observed boundary | Reproducible as-of evidence without reordering late inputs |
| M1210 | Immutable aggregate checkpoint, exact full-input and cut-prefix hashes | Preserve already supplied source rows rather than raw engine state |
| M1211 | Exact canonical original fixture reconstruction and independent checkpoint verification | Detect altered source, registry, pins and fabricated aggregates |
| M1212 | Strict append-only extension after prior combined frontier | Prevent same-clock insertion and rewriting earlier supplied future rows |
| M1213 | Chronological decisions, separate late rejects and paper event trace prefixes | Verify causal replay despite late-rejection reporting order |
| M1214 | Independent recomposition with uninterrupted final receipt equality | Reproduce actual generated partial fills, reservations and halt |
| M1215 | Tamper, invalid cutoff, wrong pin and no-overwrite controls | Fail-closed recovery |
| M1216 | Bounded aggregate local receipts, repeat exact witness and guide | Portable evidence without raw events or live actions |

## Contract

* Independently pin exact input files. Existing fixture schemas permit
  canonical JSON with or without final newline; signal fixture also embeds
  the quote file/body pins. Registry and policy are included in their
  canonical commitments. Alternate same-ticker sources remain ignored for
  scheduling but are still exact committed input rows.
* Cut must be an actual complete observed selected scheduler boundary in
  bounded UTC-Z time. Quote arrival and signal availability clocks at/before
  cutoff must comprise contiguous leading input prefixes. Reject a subsequent
  row with <= cutoff time after one beyond cut rather than reorder history.
  Require both nonempty prefixes, and cut equal to the prefix scheduler's
  last chronological input. No fabricated clock ticks.
* Commit original entire supplied row counts, file and canonical hashes,
  combined frontier (maximum claimed quote arrival or signal availability),
  plus cutoff-prefix counts and canonical hashes. Cutoff reconstruction
  consists of the exact leading rows and a deterministic canonical-newline
  quote prefix file pin. Existing aggregate checkpoint includes separate
  chronological decision, late-rejection and actual paper trace digests.
  Previously supplied **future rows after cutoff remain pinned too**.
* On recovery, verify external checkpoint file pin, reconstruct original
  entire input pair from recorded full counts, and recompute original
  canonical body and raw-file representation hashes. Restore earlier quote
  file/body pins only for exact earlier canonical signal reconstruction.
  Rebuild the checkpoint independently from those inputs, require exact
  bytes, not merely a self-hash match. No serialized engine restoration.
* All appended raw signal/quote arrivals must occur strictly after the old
  entire combined input frontier, not merely after cutoff. No same-time
  injection. Earlier rows must match, including those supplied beyond
  cutoff. Later deliveries of duplicate/conflicting or out-of-order market
  records remain subject to existing admission; a later suffix's internally
  out-of-order signal may be rejected by the scheduler. They cannot rewrite
  earlier events.
* Rebuild the exact cutoff from the extended input and compare committed
  canonical prefix identities and aggregate. Independently replay the old
  entire pair and new full pair. Compare chronological decision and late
  signal rejection traces separately as exact prefixes because the existing
  scheduler reports late rejects at the end. Require exact paper-engine
  event prefix too; verify both earlier cut and original entire input trace
  prefixes. The returned final nested aggregate is the same uninterrupted
  schedule from the extended pair, with no state deserialization.
* Existing input bounds, 128 KiB checkpoint/256 KiB continuation. Canonical
  newline output; exclusive fresh local file creation and readback;
  no source or older output mutation, repair, overwrite or automatic partial
  cleanup. Local path guards are not a hostile-filesystem sandbox, and a
  checkpoint without original source files cannot restore a simulator. Hashes
  are commitments, not third-party signatures or encryption/anonymization.
  No raw quotes, individual positions, order/signal IDs or fill/event traces
  are in these aggregate receipts.

## Generated hand checks and exact witness

The new forward_checkpoint_quotes.json and forward_checkpoint_signals.json
are generated exact leading prefixes of the existing forward-paper demo,
7 quote rows and 9 signal rows at 09:00:12 UTC. Later full demo adds four
quote rows and twelve signal rows. The alternate SIP row is included in
the committed source rows but ignored for decisions.

* Cut 09:00:04 (independent test using full pinned inputs): two generated
  buy lots filled at 1,000 cents plus 4 fee; three remaining, reserved
  3×1,002 = 3,006 cents; cash 97,996 and observed bid NAV 99,976 cents.
* Cut 09:00:10: five buy lots filled, accepted sale three remains open
  under existing inventory reservation rules, cash 94,990. Cut 09:00:12:
  sale two already filled, one remains open; cash 96,976, observed bid NAV
  99,961 cents, no halt. No serialized reservation passed to continuation.
* Exact cut and original input trace prefixes: 9 chronological decisions,
  zero late rejects, nine paper events. Later halt cancels residual sale
  without liquidation. Final cash 96,976, last-engine-clock bid NAV
  99,946, final upstream NAV null. The final body equals uninterrupted
  forward-paper receipt d135d859e26fc23cafa46e2504b8d346cf7af7abca1ee80d4549977ab93a9c4e.
* Negative controls alter prior raw quote lexical representation, signal,
  registry, previously supplied future row, cutoff, pins and aggregate
  (including recomputed malicious self-hash). Same/frontier/older append
  fails. Later delivered duplicate, conflict and out-of-order suffix does
  not rewrite earlier actual paper events. Earlier late-rejection subgroup
  remains an exact prefix despite new chronological decisions.

14 focused local tests passed, repository-configured Ruff passed. Two
separate local isolated Python CLI checkpoint/verify/resume executions produced
identical 4,396-byte checkpoints, file SHA-256:
1a91f58c1359684b927b55319f93f086b5704a9758b5b3c778e31e31aa0cea6f;
internal e8c82a3a16b9a0a1808b357d13348c2e39e059768aea87bb866e43bc14614c4d.
Identical 4,255-byte continuation receipts:
1dbca617236978e1085713575d65c9e2d0d245c47e6efbe012f496334d54162f;
internal 7308413f66e7f68fb0f939468e9fc97dbb53acd0ee9b42cbc208775d7686106e.
Both outputs independently reverified from fixture files.

Cut prefix canonical signal body:
0ec7d913339609b88280836c56e8eab9cc8b0ee872b0e3aacc210560dca7e888.
Canonical quote body:
65d2d28abf069bdb1d1893203af3355e439f22e1176455e136c3975a40f608ca.
Chronological decision prefix:
5a292067be7c5fc131c245370943dffac402da96fd538f2d44e1b7914e594e4d.
Empty late-rejection subgroup:
4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945.
Paper event prefix:
6c77a5e460c90e153427fe5881bdea3a9b3e00c3a8bb4f1f9cfac567e6c0af69.

## Reproduce locally

From repository root choose an existing parent and **fresh output files**.
All earlier source fixture files stay read-only.

```powershell
$ps = '63afdccad61c806055ac2ad681c2992f0f9fd334559ebea6d6b25eda3cc50de5'
$pq = '1772dd93fd16139e91901e9889e55c993f4ab007f07ce3277262ba3c0b8c7dea'
$fs = '19ca2f73c6eda9db5d5f46f08ae9d5abd9acab0a875522ad76864a38bc48faf5'
$fq = '4632e21af67990d15685f3e82bdaa0d1106e3f462cd76bfbbfdc2ff31daf3fbe'
$cp = '1a91f58c1359684b927b55319f93f086b5704a9758b5b3c778e31e31aa0cea6f'
$rc = '1dbca617236978e1085713575d65c9e2d0d245c47e6efbe012f496334d54162f'
$prefix = @('--signals','scripts/fixtures/forward_checkpoint_signals.json','--expected-signals-sha256',$ps,'--quotes','scripts/fixtures/forward_checkpoint_quotes.json','--expected-quotes-sha256',$pq)
$full = @('--signals','scripts/fixtures/forward_paper_signals.json','--expected-signals-sha256',$fs,'--quotes','scripts/fixtures/forward_paper_quotes.json','--expected-quotes-sha256',$fq)
python -I -B scripts/audit_forward_checkpoint.py checkpoint @prefix --cutoff '2026-01-01T09:00:12Z' --out artifacts/checkpoint-fresh.json
python -I -B scripts/audit_forward_checkpoint.py verify-checkpoint @prefix --checkpoint artifacts/checkpoint-fresh.json --expected-checkpoint-sha256 $cp
python -I -B scripts/audit_forward_checkpoint.py resume @full --checkpoint artifacts/checkpoint-fresh.json --expected-checkpoint-sha256 $cp --out artifacts/continuation-fresh.json
python -I -B scripts/audit_forward_checkpoint.py verify-resume @full --checkpoint artifacts/checkpoint-fresh.json --expected-checkpoint-sha256 $cp --receipt artifacts/continuation-fresh.json --expected-receipt-sha256 $rc
```
