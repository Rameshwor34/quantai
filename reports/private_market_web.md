# Private browser market intake (M1401–M1408)

Market Data Intake at /market-intake/ audits bounded, normalized, authorized
OHLCV CSV and explicit metadata JSON locally. The generated example can be
run without choosing local files; it is the same synthetic native fixture,
not market data. The native interchange format is in
reports/private_market_ohlcv.md. Do not upload proprietary or unverified
data sources. No raw rows, financial trade, vendor access, return prediction,
benchmark or commercial clearance is provided.

1. Choose or drop both local files (CSV up to 2 MiB and metadata up to 64 KiB).
   Metadata is exact strict JSON, including units, rights declaration, UTC
   calendar/interval, capture time, source-reported availability, and corporate
   action price basis. The CSV must contain exact bounded numeric strings.
2. Compute two local pins (not independent) or compare separately obtained
   SHA-256 pins. They are byte identity, not authentication or rights checks.
3. Choose capture-only (conservative) or retrospective declared row availability
   (unverified) and explicit canonical UTC as-of cutoff (YYYY-MM-DDTHH:MM:SSZ).
   Adjusted price vintage is admitted only under capture-only, not historical
   retrospective mode. Capture is not equivalent to first publication.
4. Confirm rights and scope. Run and review counts of available, missing,
   late, future, zero-volume and matching support slots. No available rows
   means support is withheld; a malformed input has no completed output.
5. Download or print the redacted summary. The private source-clock metadata
   display is screen-only. No identifiers, prices, volume amounts, currency,
   dates, hashes or raw rows are included in the redacted export. Counts can
   still disclose information. Clear/leave to discard page state; browser
   memory is not secure erasure.

The neutral format requires UTC aligned 1m, 5m, 15m, 1h or 1d bars; nominal UTC
weekday grid only for 1d. It is not an exchange schedule, holiday calendar or
DST model. Exact positive OHLC and nonnegative volume are verified using scaled
BigInt decimals and canonical Gregorian UTC dates. No imputation is undertaken.
A support receipt includes captured archive counts even for future observations;
these are descriptive audit counts, not deployable model features. The browser
does not produce a raw-bar or typed-row export. The native typed private
AvailablePanel is a separate local research API.

The generated example defaults to retrospective mode at Jan 3 12:00 UTC, or
choose capture-only and optionally another as-of to compare. It has four UTC
daily slots x two instruments, six observed cells, two gaps, one real zero
volume. At Jan 3 12:00 retrospective: two available, one fully matched slot,
one missing completed, one delayed, three future; capture-only at that cutoff:
zero available; capture Jan 6: six available, two fully and two partially
matched slots. Each exact generated native-shaped canonical browser receipt
uses the same digests as native M1361:

| Case | Canonical SHA-256 including LF |
|---|---|
| Retrospective Jan 3 | 994cb2ebdb824242409714d1ba42979642893edec436456cc7d11af9f06633ea |
| Capture-only Jan 3 | 556e2cadecf1a1aeb8cd68b60c8ddc7344017b5d52dbedea324683545a4e3d1c |
| Capture-only Jan 6 | 8fe281e7bf51c02f9d901c7e9a83f99faf50d172f38027cf36442472053e3ba4 |

| Milestone | Acceptance and value |
|---|---|
| M1401 | Bounded strict CSV and duplicate-rejecting metadata, dual independent/source-computed hash modes; private format and byte-identity integrity |
| M1402 | Canonical Gregorian UTC grid, interval/weekday rules, unique order; avoids invented exchange sessions and misaligned source rows |
| M1403 | Exact scaled BigInt OHLC/volume admission and instrument-specific declared units; prevents rounding and invalid bar inputs |
| M1404 | Capture-only and retrospective cutoff logic with adjusted-vintage block; explicit historical leakage boundary |
| M1405 | Keyboard-accessible private route, file picker/drop and dual declarations, generated example and cutoff control; usable without terminal |
| M1406 | Counts-only support table, explicit withheld status, no stale or invalid results, clear/cancel; differentiates gap, future and late availability |
| M1407 | Deterministic redacted JSON and print, private detail excluded, local-only navigation prefetch disabled; supports controlled review |
| M1408 | Eleven full native canonical receipt matches, 33 cross-runtime rejects, 36 browser negatives, exact quality/base-path, TypeScript and offline verification |

Native/browser eleven complete receipt byte matches cover exact capture/retro
cutoffs, adjusted capture, nominal weekdays, intraday bars, CRLF, before-grid
cutoff and prototype-like identifiers safely held in a Map. 33 negative fixtures
match native rejection (36 browser controls including dual pin and size checks).
The deterministic redacted repeat and exact native synthetic digests were
verified. Parent web_quality and web_base_path plus parity regression passed
8/8 and Ruff passed. Isolated TypeScript and Next static build passed (21 static pages incl /market-intake/).
Fresh generated-only headless Chrome at 390px and 1536px ran keyboard example,
capture withheld comparison, dual file picker/drop, wrong pin then retry, repeated
redacted JSON, print exclusion, and clear with zero HTTP requests and unchanged
local/session storage keys after the loaded page was taken offline. This does
not claim a fresh first page load works offline or that a deployed site exists.

Run:
    node apps/web/tests/extension-web-v37.cjs
    python -m pytest tests/test_private_market_web_parity.py
    # following /quantai/app/ base-path build, local Chrome required
    node apps/web/tests/extension-web-v37.cjs --browser

No actual customer files, vendor/network feed, trading orders, paid services,
financial performance or commercial redistribution rights demonstrated.
