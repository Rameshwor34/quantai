# Market Terminal phase 2: durable private capture and bounded replay

## What was built

A local SQLite capture archive and CLI are connected to the existing browser terminal
via its exact `quantai.market-tape.v1` file contract. This is **not a live market
feed, trading execution service, licensed source, public market-data API, or customer
account store**. The only exercised inputs are fictional generated observations.
Rights, event/receipt timestamps, capture timestamps and initial sequence are
explicit operator declarations, not independent source or legal authentication.

- Append a byte-pinned, nonempty JSON batch to a new local database, one session and
  fixed set of instruments/units/age settings. Raw bytes are kept byte-for-byte, with
  digest and linked batch commitment; source fields are not silently modified.
- Each append requires the exact caller-held archive head, raw SHA-256, rights scope
  and capture UTC. SQLite transaction and unique constraints refuse conflicting or
  stale-head writers; an identical previously committed batch is idempotent only
  with exact matching metadata and the current head. No update, deletion or resequencing.
- Preserve all eligible observations, including duplicate/conflicting/gapped data.
  Further events are withheld by the same Python and browser replay rules; no
  imputed prices or executable quotes, no lost-error masking or silent ordering repair.
- Receipt-time group is atomic across batches. If the next batch overlaps the last
  committed receipt second, reject it: appending a late row to an already frozen
  cutoff would rewrite historical evidence. Backfill must be a separate declared
  capture, not a correction disguised as an append.
- Verify raw bytes, chain links, exact schema, rights and capture clocks on reopen.
  Ordinary SQL update/delete and conflicting INSERT OR REPLACE are blocked by triggers. A privileged/editor with
  database access can rewrite the entire chain; integrity requires a separately
  retained expected head. The chain is not a signature or immutable external custody.
- Default capture-only replay admits only batches whose capture declaration is at or
  before the cutoff, then filters rows by receipt time. Earlier than the first
  admitted batch it returns no tape, not a list of future instruments. Explicit
  retrospective receipt-only mode is available for declared historical analysis
  but is not authenticated historical market availability.
- CLI does not print instrument/price/source rows; replay prints a summary plus
  expected export digest. An explicitly requested browser-compatible file is newly
  created, never overwritten. The browser still uses receipt-time replay of the
  imported prefix; it cannot re-enforce the archive's capture clock when a user
  rewinds the imported tape. Keep the CLI receipt alongside it and use capture-only
  CLI output for conservative as-of evidence.
- Limits: one declared session, 32 instruments, 1,600 cumulative events, 128 batches,
  384 KiB final canonical tape, 4 MiB raw input budget, 8 MiB database/page budget.
  Exact UTF-8/JSON validation, duplicate/forbidden keys rejected, no nonfinite or
  lossy tick units. Positive integer price strings remain exact; index value is not
  a trade. SQLite DELETE journal, FULL sync, read-only replay and an explicit
  write transaction. Local file permissions, encryption, physical storage loss,
  multi-tenant access, backup/restore, signatures and actual provider recovery
  remain distinct release gates. A crash during export can leave a private temporary
  file; no secure erasure claim.

## Reproduce the exact generated example

From repository root, use an ignored local data directory or a location outside the repository. Choose a **new local filename** and keep the receipt hashes
separately from that database. The two committed fictional batches are 17 and 13
events, with SHA-256 values pinned below. No network, trading or customer source
is required.

```bash
python scripts/review_market_capture.py init --db data/demo-capture.sqlite
python scripts/review_market_capture.py append --db data/demo-capture.sqlite \
  --source scripts/fixtures/market_capture_demo_batch_01.json \
  --expected-raw-sha256 37aa0af759fd8c1287f3961ec0a1ff414a2d93c1c38ef3fc1109ce9b421d1272 \
  --expected-head 0000000000000000000000000000000000000000000000000000000000000000 \
  --rights-scope generated_fictional --captured-at-utc 2026-01-02T12:00:47Z
python scripts/review_market_capture.py append --db data/demo-capture.sqlite \
  --source scripts/fixtures/market_capture_demo_batch_02.json \
  --expected-raw-sha256 11677081e7374434dd7707ae947488710db2aba36460ff20928653bc510f1baa \
  --expected-head ba73b2493d28e8cb4c7acc4d999a15dbe0b1054397b9a5dcb3abf6dc116f72a2 \
  --rights-scope generated_fictional --captured-at-utc 2026-01-02T12:01:27Z
python scripts/review_market_capture.py replay --db data/demo-capture.sqlite \
  --expected-head 5397d4e59ace894c2b3610669c7ec8238243d7a9201f387d63f24787d3c90279 \
  --cutoff-utc 2026-01-02T12:01:27Z --export-private-tape data/demo-terminal-import.market-tape.json
```

The export SHA256 is
`ab96257c9d3236dc8b03f76855623c7b7ffc27ec762e2a3b487e5f4ebbb55ae4`.
Load it at **Market Terminal → Authorized JSON tape → Review local capture**
after checking the local rights declaration. There are no actual Bitcoin, index,
US equity or Nepal equity prices here: all four instrument IDs/values are fictional.
The conservative cutoff at 12:00:46Z withholds all 30 rows; 12:00:47Z admits only
17 (13 withheld); 12:01:27Z admits all 30 but the US sequence-gap and stale Nepal
observation are still withheld as current status. The TypeScript browser permits
rewinding that exported receipt-prefix and explicitly labels it private declared
capture, not a verified live market price. For a different cutoff or future data,
replay again with an independent expected head rather than reusing this result.

## Verification

- 37 Python tests passed on SQLite 3.55.0/Python 3.12.16, including append/reopen,
  idempotence and conflict, invalid digest/metadata, rights/capture/receipt frontier,
  exact numeric and JSON validation, bounded combined tape, two competing threads
  with same head (one wins, one refused), normal update/delete and conflicting replacement refused, tampering
  detected against independent head, dropped trigger/schema/truncated chain rejected,
  abrupt child exit after SQL INSERT before COMMIT followed by successful recovery,
  full CLI source→archive→read-only replay→new local file, no overwrite/ghost append.
  Abrupt exit test is not evidence of power-loss durability under real hardware.
- Independent TypeScript generated four tapes (baseline, contradictory duplicate,
  event-time reversal, initial sequence anomaly); Python stored/reopened/split each
  into two batches and produced 96 cutoff-and-clock cases. TypeScript independently
  reconstructed admissible source events and re-decoded each exported JSON exact
  digest; 72 available cases and 24 no-capture cases, 288 reconciled per-instrument
  states including all accepted rows and count/age/status fields. Python result
  reproduced byte-for-byte after the bounded-chain optimization. Input SHA256
  `7bfe8e3ebe0b99c1bba71c0170f92b7cea481f6b7d25ad1ce057035c4d876e38`,
  receipt SHA256 `5f94a015b027e9a5aa90fefc284d3432b2f0d1a79d3a28476a86496aca7cd33d`.
- Actual Chromium 158 static root and scoped builds from the prior exact Market
  Terminal commit imported the actual Python SQLite-derived export at 320, 390 and
  1440px; all 6/6 full browser journeys passed. The first generated price, final
  generated historical price, gap withholding and stale age-out were matched. Local
  import had no external requests, mutating HTTP calls or uncaught errors; no physical
  device, real feed, actual user, screen-reader, or production claim. Scoped receipt
  SHA256 `7c15c6509474faaef8891f87277f8eb4ac452c687f8aa93e8365323c0d24a33e`,
  root `64d18778b203b92f57b31ce458f470cbdf381711c9f9f323e848e2c8561dc1c5`.
- Existing CI extended to run the independent generated parity and archived-export
  import on both static builds; actual hosted success remains pending. No frontend
  source, historical finance artifacts or audit classifications changed.

## Bounded performance experiment and limitations

The maximum local generated tape contains 1,600 rows. Retain exact raw source bytes
and validate every batch hash, metadata, event sequence and timestamps before/after
append, but the first implementation unnecessarily serialized each accumulated
prefix during verification. Since the header is invariant and each batch appends
at least one event, the final canonical byte bound implies all earlier prefix byte
bounds. The optimized version retains per-batch input/schema/metadata/clock/hash checks
and cumulative count, verifies the final byte bound, and compares already-validated
canonical UTC strings for the replay filter. No verification state or exported
value changed. The baseline and optimized results and exact reverse patch are in
the companion performance evidence. This is a local, bounded engineering measurement,
not a claim of 5x superiority over competitors, market performance or streaming scale.

Final guarded before/after measurement: four serial pairs alternating order, identical
1,600 generated events partitioned into 128 batches, both versions retain the same
insert-frontier trigger. All 40 full replay repetitions returned byte-identical
canonical tape (207,189 bytes, SHA256
`62da3938602d974bd503792a979069afa86e3dbc295519eeb68f05f4ee787224`).

| Pair | Prior append (s) | Optimized append (s) | Prior median replay (ms) | Optimized median replay (ms) |
|---|---:|---:|---:|---:|
| 1 | 13.976 | 2.484 | 248.9 | 47.6 |
| 2 | 14.934 | 2.645 | 444.6 | 45.3 |
| 3 | 14.687 | 3.113 | 335.0 | 53.1 |
| 4 | 14.836 | 2.620 | 292.2 | 48.7 |

Median paired speed ratio **5.636x append wall time** and **6.156x complete replay**
on this bounded generated workload, not against another product. Retain the earlier
exploratory 1/8/32/128-batch runs (at one batch the optimized append was slower,
0.0402s vs 0.0275s) and pre-guard pair results; no sweeping claim about all workloads.
Actual current host, no simultaneous browser workload during final pairing. The
reproducibility patch maps final optimized source SHA-256
`55ecb6c35fc0203e12a6cda7dc07ed48ca94e7d985da00c5b2d89685d0495294` to guarded
prior source SHA-256 `7e0ded9a315768b58309fdf3200086d61837dac0bec16b399ee83169c972db75`.
To rerun the original measured pair, use the exact reviewed pre-rights-admission
revision `3e27078415b6676b8431855edd11f676a334c920` in a separate local checkout
(the later rights gate changes the optimized source bytes). In that checkout,
use a trusted temporary copy (do not overwrite source):

```bash
cp src/quantai/data/market_capture_store.py /tmp/market_capture_store.py
patch -o /tmp/market_capture_before.py /tmp/market_capture_store.py reports/market_capture_preoptimization.patch
python scripts/benchmark_market_capture_comparison.py --baseline-source /tmp/market_capture_before.py --out /tmp/capture-paired.json
```

Next substantive work: provider-specific rights clearance, authenticated receipt
metadata and capture clocks, append/replay beyond one bounded session, separate
data retention and access policy, snapshots/reconnect recovery for native sequence
semantics, independent market-data comparisons and measurable long-running service
reliability. Do not silently convert this bounded QA archive into a public live service.

## Hosted integration finding: run 52790653144 (December 30, 2026)

The preceding Market Terminal commit `b394a9a` failed two independent gates after
the hosted queue cleared. Secret scanning passed; the web job stopped in
`offline-worker.cjs` because the exact route catalog contained Market Terminal
but the service worker's canonical document allowlist omitted it. The Python
unit selection failed `test_every_table_scrolls_inside_its_own_box_on_a_phone`
because the new table and its already scrollable wrapper shared one source line,
not the checked preceding lines. Native jobs were skipped; this run produced no
hosted Market Terminal browser verification. See
[the original failed run](https://github.com/Rameshwor34/quantai/actions/runs/52790653144).

The corrective candidate adds the missing canonical route for root and scoped
recovery, retains the real horizontal scrolling wrapper on a separate line
rather than weakening the static rule, and adds a browser check opening the
actual event table, inspecting its computed overflow, checking document width,
and exercising keyboard scrolling on both narrow viewports. The earlier
failed run remains part of the evidence; it is not a passed hosted release.

Local corrective verification passed: all five Python web-quality tests plus
37 capture-store tests; the locked-dependency Node offline worker, extension
scripts v1–v77 and market tape controls; scoped and root static production builds;
96 independent generated Python/TypeScript cutoff comparisons (same exact prior
witness SHA-256); both 323-file public artifact receipts. Browser recheck passed
all six complete Chromium journeys, including the newly opened table and
archive export import. Mobile tables overflow their own focusable scroll
region, not the document, and ArrowRight moved the scroll position. Actual
geometry and per-build receipt hashes are preserved in
`reports/product_market_capture_repair_browser_review.json`. These local results
do not replace the full hosted job, native builds or accessibility certification.

## Hosted integration finding: run 52812009177 (December 30, 2026)

The repaired commit `8763f10` passed the hosted secret-scan and complete
lint/test jobs. Three downloaded, digest-verified artifacts independently agree:
7,847 unit tests and all 26 mandatory leakage tests passed, with one
policy-admitted optional-generated-graph skip, zero errors/failures. The reported
PR checkout was `e82af96371a2773523190d952ab1bdb886592737`; 323 committed public
artifact bytes remained pinned. The archived validation, selection reconciliation
and skip-policy ZIP SHA-256 values are respectively
`6fec4e2a2e0f6def80e1e3e0969e206854213097e030bba5617222e89f8ddf37`,
`2f14756427b4b2ae90ab11645923e2ebfd7ccb4f712fdc41c9590afaa5012236`, and
`c2ce4613e7b0a162234cc79cf6fd011495a2c63d59a4300df13c9ee324f76a58`.
These are aggregate JUnit-derived receipts, not independent proof of research
validity.

The same run's web job passed the Node static suite but failed during Python
parity import, before actual browser and native verification: the data package
imports the manifest reader requiring PyYAML, absent in that isolated hosted
web job. The failure was reproduced in a fresh Python 3.12 virtual environment,
not just explained from the logs. The workflow now creates a dedicated minimal
parity environment, installs PyYAML constrained to the existing 6.0.5 project
pin, checks its dependencies, and executes parity before the costly web build.
The exact revised workflow block ran in a fresh isolated environment with no
other research dependencies, returned 96 cases / 288 states and the unchanged
witness SHA-256 `5f94a015b027e9a5aa90fefc284d3432b2f0d1a79d3a28476a86496aca7cd33d`.
No test or admission condition is weakened. The [failed hosted run](https://github.com/Rameshwor34/quantai/actions/runs/52812009177)
remains recorded; it cannot establish browser/native success. The revised job
requires new end-to-end hosted verification.

## Hosted layout finding: run 52816522328 (December 30, 2026)

The hosted dependency fix worked. The digest-verified parity ZIP
(`0ce8afe7e9e6264552e9e5e7a530b8084128995421738e30b86610a4802cc0d3`)
contains all 96 cutoff/clock cases and 288 instrument states; secret scanning and
the lint/test job passed. A separate hosted scoped-browser ZIP
(`d8d8eb545f5a443bfae2cbc4d4406e24f3224bb515c450711f5f23a69c61945d`)
contains 182 navigation records with no reported issues, ten successful workflow
checks and two of three Market Terminal journeys. The third failed, honestly:
Chromium 151.0.7922.34 at 320×568 placed the direct-entry primary button at
y=589–625 with a 198px workspace notice; no hit without scrolling. The 390px and
desktop journeys passed actual archive import (exact prior SHA), table scrolling
and loaded automated accessibility checks. Root and native jobs did not run.

The corrective layout keeps the title and read-only badge together, moves the
primary and secondary actions ahead of descriptive material, and gives both
buttons a 44px minimum touch target. It does not remove any safety/rights
information, change the replay algorithm, hide a failed result or weaken the
existing direct-entry assertion. A separate 320px expanded-notice stress state
increases the shared notice minimum height to 214px (16px beyond the failed
hosted observation), then checks a genuine hit with no scrolling before
restoring the normal layout. Both static builds passed all six Chromium
152.0.7977.0 journeys with the new assertion and unchanged archive import.
The exact hosted 151 download was unavailable in the local environment, so
this is nearby-version testing, not the definitive hosted run. The actual
geometry and expanded-notice results are in
`reports/product_market_capture_compact_entry_review.json`; both builds retain
all 323 historical artifact bytes. The offline-worker and five Python web-quality
checks also passed. The [failed prior run](https://github.com/Rameshwor34/quantai/actions/runs/52816522328)
is preserved; hosted Chromium 151 and native packaging must be retested.

## Hosted web success and native source staging finding: run 52822367453

The compact entry correction passed actual hosted Chromium 151.0.7922.34 at
both deployment scopes. Independently retrieved and digest-verified browser
ZIPs (scoped `bc84e9480b1e9e25a3e38b9ba6d065b33dc8bf0ee64052fb279736bfe255934a`,
root `95c4c7a57f849b112e970a355200755d7877363132d1a8e34cb4ed141619906f`) reconcile
364/364 navigation checks, 20/20 workflows, 60/60 representative automated
accessibility states (not all pages/manual conformance), 38 keyboard-scroll
regions and 6/6 Market Terminal complete journeys with the identical archived
export. The actual 320px primary target is y=427–471; under the deliberate
214px notice stress it is y=443–487, genuinely hittable at zero scroll in both
builds. The hosted parity artifact again contains 96 cutoff/clock cases and 288
matched instrument states. Secret-scan and lint/test passed.

A downstream source-preview gate then rejected the generated root artifact
because the Market Terminal route was absent from the separately reviewed
publish/native root allowlist. The exact rejected hosted root ZIP (SHA256
`230119149a685d9d5585b542d35e6703cf92051105f3366b9d97a19a045fd539`) was
retrieved and reproduced the rejection locally. The fix explicitly admits only
the new reviewed route, not arbitrary directories, and adds a fail-fast
source/catalog/allowlist equality check before every web CI build and to
publish/native staging; omission, duplicate and unreviewed-route negative
controls remain fail-closed. The exact hosted scoped and root artifacts now
pass revised validation. Local Android and iOS source scaffolds copied the
identical 529-file, 16,487,612-byte root preview (stage SHA256
`19fab251aae24478097d6bc656b13ca98745bc9226277ba25f33f43c58e1b7d9`, plus
the two official runtime shims) and desktop source preflight passed official
schema and permission-policy checks. Native source-only receipt SHA256
`97fa0cb3dd01a86c9cf131e71566a73336db0ce77895721b633ee777ecee745a`.
28 focused native/publication/web checks, 62 source-preview policy checks and
Ruff also passed. Actual receipts are preserved in
`reports/product_market_capture_native_source_repair_review.json`.
No underlying financial artifact changed. The previous hosted job failed
source staging, so compiled native builds were skipped; source-only previews
are not installed app, physical-device, signed-store or usable live data
certification. The [preceding run](https://github.com/Rameshwor34/quantai/actions/runs/52822367453)
remains a failed full pipeline.

## Later recovery extension

The declared-fictional-only, independently pinned local backup/restore workflow is documented in [market capture disaster recovery](product_market_capture_disaster_recovery.md). It does not close the actual-feed or production durability gates above.
