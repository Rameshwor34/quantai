# Market Terminal: first bounded read-only replay (2026-12-30)

The requested direction is a multi-market research and intelligence product for Bitcoin,
S&P 500, US equities and the potential NEPSE secondary-market use case. This milestone
does **not** retrieve recent quotes or trade, and introduces no ticker feed, data redistribution,
order entry, accounts, keys, provider subscription, live execution or commercial clearance.

## Contract and visible behavior

- New `/market-terminal/` route and home/directory links. The initial screen explicitly
  withholds prices. Local generated or authorized imported captures are separately labelled.
- `quantai.market-tape.v1`: one capture/session, 32 instruments, 1,600 observations,
  384 KiB, versioned exact-key schema and bounded duplicate-key-rejecting JSON parser.
  Each instrument declares distinct ID, venue, source ID, market class, observation kind,
  price unit, decimal scale and expected initial sequence. Index points are not trades.
  Each observation has positive decimal integer tick units encoded as a string, native
  sequence, distinct canonical Gregorian UTC event and receipt seconds. This rejects
  absent/incompatible fields, unsafe integers and reversed receipt clocks.
- Reconstruct prefix using only receipts at or before selected cutoff. Later faults cannot
  retroactively contaminate an earlier replay. A matching duplicate (same instrument,
  sequence, event time and price units) does not advance the prefix; an inconsistent duplicate,
  a future sequence gap or reversed event time quarantines the suffix. Initial sequence is a
  declaration, not authenticated completeness. No guess at missing ticks. No snapshot recovery
  or sequence wrapping within a capture. Replay-age threshold applies to event time, not receipt.
- Watchlist hides stale/gapped/conflicting values; accepted prefix remains explicitly historical
  in the sequence-order trace and table. No volume, OHLC, bid/ask, market depth, fill, return,
  market status, time-scaled chart, execution or signal is inferred. The final age-out cutoff
  advances only the hypothetical replay clock.
- Generated tape: 30 events, four fictional instrument series (BTC-style, US equity, Nepal equity,
  S&P-style index). At the last receipt, BTC and index pass the replay-age limit, US equity
  is quarantined because sequence 6 is missing, Nepal equity is stale. BTC exact retransmission
  counted once. At the age-out cutoff, all remaining marks withheld.
- Browser import requires a rights declaration, rejects invalid capture without retaining prior
  result, reads in memory only. No actual employer/customer files, uploads, data export, client
  persistence or secure-erasure claim. Inspect authorized source-specific format before use.

## Future adapters and commercialization gates

- [S&P DJI data and index licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing/)
  and [NYSE redistribution policy](https://www.nyse.com/publicdocs/nyse/data/External_Redistribution_of_Real_Time_NYSE_Proprietary_Data_Products.pdf)
  distinguish public display from licensed reuse. Index observations cannot stand in for tradable
  security quotes. For NEPSE, [official FAQ](https://nepalstock.com.np/faq) lists data/research and
  broker channels; no commercial stream or redistribution right was established.
- [Nepal Rastra Bank 2025 virtual asset report](https://www.nrb.org.np/contents/uploads/2026/01/FIU-Nepal-Strategic-Analysis-Report-2025-on-VA.pdf)
  describes Nepal's restrictions. Keep crypto as market-data research; no wallet, exchange order,
  payments or transactions. Determine venue, activity, user jurisdiction, product scope and data
  licensing before commercial use. Technical feasibility is not legal approval.
- [Coinbase exchange feed documentation](https://docs.cdp.coinbase.com/exchange/websocket-feed/overview)
  describes sequence gaps and out-of-order messages; real providers have distinct sequence and
  timestamp semantics, sometimes different per channel/partition. The current toy contract is
  not a provider-specific adapter, and no connection was attempted.
- Next engineering acceptance: authorized captured events with source bytes/hash and clock evidence,
  provider-specific snapshot and sequence reconciliation, restart/recovery, streaming persistence,
  backfill, market-calendar semantics, freshness/late-arrival SLO and measured latency at load.
  Add public display only after verified rights/entitlements; keep production commercial hosting
  separate from Pages, per the product plan.

## Test scope and audit mapping

Q106: receipt-bounded ordered observations and explicit gap/error/age withholding on a
fictional tape; remains partial, because no rights-cleared actual exchange quotes, real
capture clock error or synchronized executable depth/fill evidence. Q298: new responsive
home-to-terminal route, watchlist, replay and import interactions; physical device, assistive
technology, independent user evaluation and commercial readiness remain outside this scope.
All prior historical evidence and tracker states preserved.

## Narrow-screen regression found during actual QA

Initial local scoped browser build rendered the terminal, but full-page screenshot
inspection revealed the shared private-workspace wrapper squeezed the explanatory
text alongside its reset button at 320px. Independent direct-document geometry
measured a 466px privacy notice and the first action at y=801..837 in a 568px
viewport. At 390px the notice was 226px; desktop 82px. The same shared wrapper affects
all local validation/review routes. The correction stacks text and reset on smaller
screens, keeps the button keyboard/focus semantics and all data-retention warnings, and
preserves horizontal layout on larger screens. The terminal container aligns with
existing site gutters; the primary action is before the explanatory paragraph.

Initial actual browser assertion incorrectly matched title-case rendered badge text
(the component applies uppercase); the test was corrected to compare case-insensitively
without changing any gap/stale predicate. All three browser cases passed after that
correction. The system chromium wrapper also lacked its executable; a registry-distributed
Chromium 158.0.8127.0 ran the independent browser checks. Neither is a native-device
or production claim.

Final scoped browser geometry (Chromium 158): 320x568 notice 182px, button y=517..553
entirely inside viewport with direct document scrollY=0 and real hit-test true; 390x844
notice 166px, button y=462.5..498.5; 1440x960 notice 82px, button y=346.5..390.5.
Three actual home clicks, direct loads, generated replay/filter/age-out, authorized fictional
local import and rejection, reload, no outgoing external requests/mutating HTTP calls, no
uncaught JS errors and no observed horizontal overflow passed. Loaded axe-core 4.14.1
scans found no tagged violations in these three states, with manual contrast review still
required (7/8/46 incomplete occurrences). Targeted real directory navigation, five direct
and five clicked destinations at 390px, passed 10/10. All 323 pinned public artifacts
matched SHA-256 snapshot ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418.
Scoped terminal receipt SHA-256 670f3418e4fc16b9d6a3720bcc470ee16929456851e9cad17e5422333635a306.
This is local static browser QA; hosted CI, assistive technology and native hardware
require separate evidence. Full-catalog browser CI now rejects local-workspace banners
above 250px on tested widths <=390; exact terminal CI verifies direct action visibility.

Final root-package static browser build also passed 3/3 cases, with identical initial
direct geometry, watchlist/clock semantics and axe rule results to scoped export. No
observed external/harmful request, mutating HTTP call, JavaScript error or overflow in
either tested export. Root receipt SHA-256 e165228e1714f8285f0b5f25a31462a23139cdc3949c5f81b8701f3244e08f8b.
Scope/root total 6/6 targeted full browser journeys; 323 public files verified again on
root. Both production exports built and typechecked. Unit fixture covers 22 malformed
inputs, exact arithmetic format, causality/prefix accounting, stale and three sequence
anomalies. Existing v40, v49, v66 and v77 regression scripts passed. Ruff checks of both
browser scripts passed. CI workflow is configured to repeat targeted entries on each
base, full-catalog navigation and native compile/runtime verification; no new hosted
acceptance is implied at commit time.
