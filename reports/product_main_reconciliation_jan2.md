# January 2 review integration with independently advanced main

## Branch boundary

The owner approved merging into main only after the planned work, including
authorized live-market functionality, is properly finished. During this review
milestone **no main ref or live deployment was changed**. Direct Git inspection
identified additional main PRs 12–22, with current base
`3ccef3b86bc529c4fbf431f53981616674b21346`, including Trading Desk, fictional
whole/fractional depth and venue review, local paper rehearsals and a separate
private Alpaca-paper console. Main has 42 changed files since the original
review base `4815a803f655e1b7cfab3efed100d0e04d036694`. Preserve this work rather
than replace it with the older review tree.

The NRB reference milestone `df0e51875f55efa411aeeaadbc714e45715f6d9a` was
pushed separately to review, with 12 verified local browser journeys. Its
merge-tree with new main exposed a single .gitignore conflict: preserve both
private NRB JSON and paper SQLite ignore patterns. Merge the latest main **into
review**, not review into main, with both histories retained.

## Integration findings and fixes

1. The Trading Desk was added to the navigation catalog but not the reviewed
   public/native route allowlist or network-only recovery worker's exact
   document-route list. The existing checks correctly reject the combined
   candidate until lists match; merely adding the route to the catalog would
   not be sufficient. Include only the named Trading Desk route, keep exact
   allowlist equality, worker canonical router-document conversion and no-cache
   restrictions. Do not relax global route checks or allow arbitrary files.
2. A real generated Trading Desk browser journey exposed the automated
   accessibility violation `scrollable-region-focusable` after fractional
   depth results rendered. Give the whole-unit and fractional allocation
   scroll containers accessible names, focusable regions and visible keyboard
   focus outlines. Check both actual rendered states, not the empty shell.
3. Paper transport's existing free IEX/paper-only egress fence now rejects
   invalid port syntax, URL normalization (leading space/control/empty delimiter)
   and any noncanonical order quantity/limit tokens or non-boolean
   extended-hours value. The fixed paper request builder already emits exact
   whole-share strings, exact two-decimal prices, regular-hours limit buy only.
   Tighten independent validation rather than adding any transport or endpoint.
   No live-money host, new asset classes, account keys or external requests.

Independent generated Python regression coverage: 35 paper-only cases, exact
egress refusal before HTTP, fresh and future/stale nanosecond quote conditions,
malformed JSON, immutable confirmed simulated intent, ambiguous acknowledgement,
persistent journal reopen, wrong account scope, reconciliation, partial fill,
cancel fence, terminal conflict and independent fill-activity quantity comparison.
No real provider request or account was made. This is a durable local prototype,
not an authenticated real exchange or production-paper service.

Existing route/public/native and NRB tests included: total 102 focused Python
tests passed (35 + 23 + 44), pinned Ruff whole repository passed. Existing
network-only worker checks now match all 43 catalog routes, including Trading
Desk. Local pre-accessibility-fix root native static staging verification
matched all 323 public historical artifacts, original digest
`ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418`.
This pre-fix staging receipt is not the final combined candidate.

The new Trading Desk browser workflow uses only fictional examples and tests
actual section links, USD notional/fee, 8 matched units and USD 80.40 principal,
separate paper match and cancel, receipt download/replay and tampered receipt
rejection, fractional EUR 30.92 vs 30.95 and signed -0.03 modeled cost
difference, withholding after changing B depth, clear/reload, actual Paper Lab
navigation, no remote requests, responsive viewports and focusable depth tables.
Pin actual axe-core A/AA checks on empty, whole-depth and fractional-depth
states. These do not establish human accessibility certification.

A direct comparison of the 42 main-changed paths found 36 byte-identical in
the review merge and precisely six expected combined/modified paths:
.gitignore, README.md, routeCatalog.ts, DepthSweepPanel.tsx,
FractionalDepthPanel.tsx and connected_paper/provider.py. No other main feature
was discarded, reimplemented or overwritten.

## Remaining gates

The [official Alpaca paper](https://docs.alpaca.markets/us/docs/paper-trading)
and [market data](https://docs.alpaca.markets/us/docs/about-market-data-api)
docs confirm account-specific basic IEX data and simulated orders. A real
paper-only account and entitled keys must be configured by the operator
privately, never pasted into chat or code; a quote/account read and sandbox
reconciliation remain unverified with actual provider responses. IEX is a
single exchange, not all US prices, an S&P index feed or NEPSE. Broker and
commercial entitlement, complete authorized continuous quotes, operations,
security, signed releases and financial/legal/store eligibility remain open.
The production merge gate in `product_final_merge_acceptance.md` applies.

## Final local combined-candidate verification

- Both export bases built successfully after the depth-region fix. The scoped
  static app check and final root native static package check passed.
- Six Trading Desk and six NRB generated browser journeys (320, 390, 1440 px;
  root and scoped), 24 targeted direct/directory navigation checks across
  Trading Desk, Market Terminal and Paper Lab at 390/1440 px, no broken page,
  overflow, uncaught error or unexpected network request.
- 18 actual axe-core 4.14.1 scans across Trading Desk initial, whole-depth and
  fractional-depth states found zero automated violations; explicit DOM focus
  of both rendered table regions succeeded. The color-contrast rule was marked
  incomplete and its targets recorded for manual review, so accessibility is
  not certified. Trading Desk root/scoped receipts are byte-identical, SHA-256
  `032b9f9e05a0288deaeec0a1accb7e79069842589909fa052907a89e372859ea`.
  NRB generated receipts match the preceding milestone byte-for-byte.
- Final root static native stage 533 files, 16,783,163 bytes, digest
  `e8d189550938462a20d15393df608404da6bbe1fa0f8afc86f3c2a1f3678573d`.
  All 323 historical artifacts reproduced the original digest
  `ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418`.
- 102 focused Python checks and full pinned Ruff passed again after the
  integration guards. Hosted four-platform CI still needs to run against the
  exact new review/merge candidate. No final merge or deployment approval
  follows from successful local checks.
