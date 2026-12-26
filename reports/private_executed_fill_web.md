# Browser-local executed-fill reconciliation (M1321–M1328)

The Executed Fill Ledger at /ledger/ is a private offline bookkeeping review,
not a broker interface, order entry surface, mark-to-market tool or performance
report. The generated example is available without a source upload; use it
first. For a private source, choose or drop a single bounded neutral JSON file
described by reports/executed_fill_intake.md and the generated native fixture.
Do not upload a broker file with an undocumented schema.

1. Choose either local SHA-256 computation (not independent) or compare a
   separately retained source pin. A pin proves byte identity, not authenticity.
2. Confirm authority and the declared supported spot accounting scope. One
   account currency, signed quantity, nonnegative fee, positive price,
   explicitly complete opening and closing snapshots, no external flows,
   transfers, corporate actions, leverage, short positions, or FX conversions.
3. Reconcile. A blocked malformed source shows no result; a valid execution
   replay that differs from a declared closing snapshot displays a mismatch
   and the exact cash difference privately, never a repaired balance.
4. Download/print the redacted counts-and-status summary or clear private state.
   Financial amounts, currency codes, hashes, dates, quantity, raw execution
   and instrument IDs are not included in that export. Even counts or status
   can be sensitive. Browser memory is not secure erasure; use a trusted
   local environment. The private exact cash replay is screen-only.

Source files are bounded to 1 MiB, at most 4096 fills and 256 instruments,
strict ASCII JSON without duplicate keys. The browser parses lexical integer
sequence tokens, exact decimal strings, and explicit Gregorian UTC timestamps
to six fractional digits. Quantity/price use 10^12 integer scaling, cash and
notionals use 10^24 scaling; conversion to reduced rational strings is exact.
The browser's native-shaped receipt is not offered as a downloadable private
financial file; the separate redacted envelope has a canonical body digest.
Native Python verification is independently available, not claimed from a
browser match alone.

| Milestone | Delivered and research/industry value |
|---|---|
| M1321 | Bounded exact ASCII JSON, duplicate and fractional-sequence rejection; browser-local input validation before trusting source data |
| M1322 | Exact UTC microsecond sequence, instrument/ID, declared currency and scope parity; preserves source order and prevents inferred FX or fills |
| M1323 | Fixed-scale BigInt exact signed spot replay, conservation and declared snapshot reconciliation; no floating rounding drift |
| M1324 | Supplied versus computed SHA-256 gating, generated pinned source, full canonical native receipt parity; reproducible intake lineage |
| M1325 | Accessible route, file/drop, explicit source declaration, generated example and clear/cancel state, private reconciliation details; usable without terminal knowledge |
| M1326 | Mismatch never repaired; rejected data withholds outputs, exact screen-only detail, clear retry and stale async generation guard; truthful operational handling |
| M1327 | Deterministic redacted JSON/print, private-route prefetch disabled, no raw amounts/IDs/hashes in redacted export; supports controlled review |
| M1328 | Node generated parity/negative controls, native cross-runtime regression, static build and offline keyboard/mobile Chrome proof; verifiable product behavior |

## Evidence

The exact bundled generated source SHA-256 is
7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e.
The browser canonical native-shaped receipt SHA-256 is
4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837
(including LF). Generated example exact close 9647/10, three fills, three
declared instruments and zero discrepancy. Seven admitted generated cases
matched native Python full canonical receipts, including mismatch and exact
small fee variants, equal-time and microsecond ordering, and a prototype-like
identifier safely held in a Map. Native/browser 32 matching rejections; JS test
35 rejected cases including independent pin and byte bounds. Redacted export
deterministic, no financial fields or identifiers. Native parity pytest 1 pass
and Ruff pass; isolated Next build emitted static /ledger route; typecheck pass.
A fresh headless Chrome profile tested 390px/mobile and 1536px width, keyboard
activation of the generated example, exact arithmetic, redacted repeat export,
print privacy, file picker and drop, bad pin/retry, mismatched snapshot, clear,
and measured zero HTTP requests/storage-key changes after taking the loaded
page offline. This is not evidence that a fresh first page load works offline.
The test serves the locally built static site, not a deployed website.

Run:
    node apps/web/tests/extension-web-v35.cjs
    python -m pytest tests/test_private_executed_fill_web_parity.py
    # after a /quantai/app/ base-path static build; local Chrome required
    node apps/web/tests/extension-web-v35.cjs --browser

No actual customer source, financial order, broker connection, paid software,
network market data or commercial clearance established.
