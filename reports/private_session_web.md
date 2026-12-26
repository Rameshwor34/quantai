# Browser-local Declared Session Ledger (M1521–M1528)

The /session-ledger/ Data route audits neutral private OHLCV against explicitly
caller-supplied session schedules. It is not an official exchange calendar,
holiday data source, DST conversion service, vendor feed, trade or forecast.
The exact neutral session contract is in reports/private_session_ledger.md.
All examples are generated, including illustrative UTC opening shift,
overnight local label, 24h crypto-style calendar and synthetic holiday.
No actual market-calendar claims or rights authentication are made.

1. Choose or drop both authorized local files: neutral OHLCV CSV up to 2 MiB,
   session ledger JSON up to 512 KiB. Exact ledger has named calendars,
   contiguous caller-declared local dates including explicit closed dates,
   unique per-calendar session IDs and UTC open/close bounds. Instrument
   mappings specify calendar, interval, price basis and currency/volume units.
2. Choose local SHA-256 computation (not independent) or compare two separately
   obtained SHA-256 pins. Byte identity is not calendar or source authenticity.
3. Select capture-only (requires both source and calendar capture) or
   retrospective declared rows and calendar (not historical as-issued proof)
   with a canonical UTC cutoff. Adjusted capture-vintage price basis is blocked
   under retrospective mode. All rows are validated even if not yet available.
4. Declare authorized sources/calendar. Run and inspect per-calendar ordinal
   counts, including observed, absent, completed missing, future observed,
   completed-but-unavailable, actual zero-volume and complete instrument/session
   coverage. No available rows means support withheld; invalid inputs have no
   completed result. No partial or extra bar, inferred holiday or interpolation.
5. Redacted JSON and print omit calendar/session/instrument IDs, currency,
   prices, volume amounts, dates and input hashes. Screen-only capture/UTC
   cutoff context is excluded. Counts may nonetheless disclose information.
   Clear/leave to discard state; browser memory is not secure erasure.

The browser core validates exact restricted ASCII CSV and duplicate-rejecting
JSON, Gregorian UTC seconds, caller labels, calendar identity, interval
divisibility and nonoverlap. Numeric price/volume checks use exact scaled
BigInt. Grid anchored at the caller session opening, not UTC epoch.
The supplied timezone is unverified descriptive text and is not used to
reconstruct DST. UTC overnight count includes 24h midnight close. Future
scheduled slots not completed by source capture are not counted as missing
in captured data. 32 calendars, 128 instruments, 2000 labels, 200000 grid
cells and 8192 actual rows bounded before admission. No raw rows or typed row
export in browser; native local private SessionPanel API is separate.

Generated source SHA-256
349bf1dc0af10f488320f014754fd6e3d27c8bc7767fd1452928bb21b040066e
and ledger SHA-256
4c5ccedbc1e473a9a8307a47b42188fbf16f5be17c2d96f045695e81dc394d75.
Three calendars, 60 declared cells total, 12 observed.
Synthetic equity 52 cells with explicitly supplied UTC 14:30→13:30 shift,
two nontrading and one synthetic holiday labels; five crypto-style UTC daily
slots; third calendar three overnight hourly slots with following local label.
At 2026-03-09T14:00:00Z retrospective: 2/3/3 available (8); 48 equity gaps
in capture and one completed unavailable equity row. Capture-only at
2026-03-11T12:00:00Z: 0/0/0 available because calendar capture later. At
2026-03-12T00:00:00Z both captures available: 4/5/3, gaps remain.
Three full canonical browser native-shaped receipt digests exactly match M1489:

| Case | Exact SHA-256 including LF |
|---|---|
| Retro 2026-03-09T14:00Z | 83c0669cc62334fb80528df0319c0410e8361e26a530308678ec23a1ee9cb3a0 |
| Capture 2026-03-11T12:00Z | 08bacb2d9414eaf992debd5b14f5535bde5eef1390b8c56bf590381479398c93 |
| Capture 2026-03-12T00:00Z | 95cca3be25f20b59f53d167d2157ea8092260c42141adfd76bb11991088ccee6 |

| Milestone | Industry/research value |
|---|---|
| M1521 | Exact bounded neutral CSV/strict declared ledger and dual SHA-256 modes; reproducible source byte identity |
| M1522 | Complete local-date labels, explicit closed sessions, unique per-calendar IDs, UTC bounds/opening shifts/overnight handling; no official calendar inference |
| M1523 | Mapped session-relative instrument grids, exact decimals, strict extra/duplicate bars and mismatch checks; defensible market support |
| M1524 | Conjunctive capture clocks, explicit retrospective mode, adjustment-vintage rejection; no as-issued overclaim |
| M1525 | Discoverable Data route catalog, keyboard-accessible file/drop, explicit scope declaration, generated example and clock controls |
| M1526 | Counts-only per-calendar support table, future/late/gap/overnight separation and withheld/stale output guard |
| M1527 | Deterministic redacted JSON/print, screen-only clock context and no raw source IDs/amounts; local privacy-conscious review |
| M1528 | Ten complete native canonical receipt matches, 30 cross-runtime rejection controls, 33 total browser negatives, exact generic checks and offline browser validation |

Actual generated regression matches ten complete native receipts including
late exact boundary, adjusted capture, future calendar slots, CRLF, early
cutoff, prototype-like identifiers, sparse overnight source. Thirty shared
native/browser rejects for malformed/mismatched schedules, extra bars,
duplicates, incorrect timestamps/bounds, invalid OHLC/negative amounts,
wrong calendar, invalid rights or retro adjustment; 33 browser controls
including dual pin and size. Native parity pytest + parent's exact
web_quality/web_base_path 8/8 pass, Ruff pass, typecheck and prior v40 catalog
test exact 20 routes/six categories pass. Isolated static build passed (24 generated static pages including /session-ledger/).
Fresh 390px and 1536px Chrome took the loaded page offline, ran keyboard
generated demo, mixed-grid and overnight counts, separate source/calendar
capture withheld then available, dual file picker/drop, bad pins then retry,
repeat redacted JSON, print privacy and clear. Observed zero HTTP requests
and unchanged local/session storage keys after offline. This is not proof
of first page load offline or a deployed website.

Run:
    node apps/web/tests/extension-web-v41.cjs
    python -m pytest tests/test_private_session_web_parity.py
    # after /quantai/app/ base-path static build, local Chrome required
    node apps/web/tests/extension-web-v41.cjs --browser

No real customer source, broker, actual live prices or trading, paid service,
commercial clearance, source redistribution or external calendar verification.
