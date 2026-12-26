# Browser-local Snapshot Bridge Review (M1705–M1712)

Risk route /snapshot-bridge/ reviews a native exact unchanged-endpoint
portfolio bridge receipt from M1665. This is source-free receipt review, not
a source replay, separate market valuation, derivative or broker integration.
See reports/private_portfolio_snapshot_bridge.md. No actual account input,
market data, trading or source-rights authentication. Only three generated
native aggregate receipts are embedded, not original holdings/prices.

## Use

Choose or drop a native bridge JSON receipt <=64 KiB and supply its separate
retained lowercase SHA-256. Confirm rights and understand receipt boundaries.
The browser checks the exact bounded canonical ASCII JSON frame, duplicate/
numeric lexical strictness, independent expected digest, native body digest,
exact schema, declared scope, two endpoint source/adapter/normalized pins,
coverage flags and reason ordering. When complete, it checks each currency
and aggregate rational monetary identity, exact reconciliation residual and
source-free visible limits. It does not read or authenticate the original
snapshots, verify the genuine origin of embedded digest claims, recreate
instrument-level mark changes, prove equal underlying units, establish no
intraperiod activity or verify source quote timestamps. Native instrument
and source-dependent check flags are reported by the producer only; the
browser independently checks visible arithmetic and status consistency.
An intentionally rewritten receipt with all recomputed digests and consistent
arithmetic is not proof of a genuine portfolio. Separately retain genuine
native receipt pins and keep original-source native validation separate.

Three bundled generated demo choices: complete exact bridge; missing current
mark (withheld); changed cash (unsupported flow, withheld). Their pins are
bundled, not independent customer attestation.
For complete receipt, exact display:
- prior/current NAV and total delta in declared base minor units.
- Four additive bars: local price at prior FX, cash FX, opening position FX,
  price × FX interaction. Bar LENGTH represents absolute magnitude relative
  to maximum of these four, not portfolio percentage; sign and exact rational
  value printed, accessible figure label and text. Pure FX subtotal (cash FX
  plus opening position FX) separate, do not add twice.
- Currency rows show exact price, FX subtotal, interaction, endpoints, delta,
  residual and disclosed prior/current route labels. Verify unique ordered
  currency rows, active/inactive NAV signs, zero inactive balances and effects,
  base currency zero FX, declared base identity route, route change flag,
  active/currency counts and every component sum equals aggregate.
- Endpoints delta = current minus prior; pure FX = cash FX plus opening
  position FX; delta = local price plus pure FX plus interaction; residual
  exactly zero. Canonical reduced rational strings validated, no float-money
  tolerance. Because currency precision is not included in the receipt, all
  monetary amounts remain base minor units, no guessed decimal-major conversion.

Withheld receipts have recognized ordered reason codes, empty per-currency
attribution, null every monetary aggregate including both NAVs. Any amount
leak is blocked. Changed flow reason is not a reconstructed cash flow.
Receipt endpoint delta is not realized P&L, return, actual investment
performance, or evidence of no flows/trades. Inactive currencies do not
contribute NAV. Chart/table money only private screen detail, excluded
from print/export. Redacted JSON and print include reason/status/endpoint
counts only, no monetary amounts, dates, currency or source/receipt hashes;
counts/status may be sensitive. Clear or leave to discard browser state:
not a secure erasure promise. No inputs uploaded or persisted.

## Generated exact witnesses

| Demo | Native canonical receipt bytes | Independently computed SHA-256 |
|---|---:|---|
| Complete | 7122 | 7fc07db3d8ebadfae465db168f83347e91938a3e0ce5001628c94253f5e53404 |
| Missing mark | 3319 | 0cce63b23ed5cb83c6cbf299a0fd8d9103d290a7ec4afc287b175792869dac29 |
| Changed cash | 3321 | e991713d384d97fbe9eed10a000523709b290fa66e6b0c009d2bbeddcb761e84 |

Complete generated native NAV prior20700/current23700 base minor units,
delta3000, local price385, cash FX850, opening position FX4900/3, pure FX7450/3,
interaction395/3, residual0. Changed cash or missing mark has every amount null.
The parity test independently regenerates all three complete byte-identical
native receipts from the previously existing generated endpoint fixtures and
compares browser review coverage, status, amounts, reasons, source-replay
false and content digest. It verifies only generated fixtures, not actual
accounts.

| Milestone | Industry/research value |
|---|---|
| M1705 | Separate pinned bounded strict native frame and body digest admission; explicit source-free scope |
| M1706 | Endpoint provenance/coverage shape and identity checks; no claims of authentic source bytes |
| M1707 | Canonical rational visible exact endpoint/delta/price/FX reconciliation, zero residual and no float rounding |
| M1708 | Sorted per-currency sums, base/inactive checks, route flags, strict withholding of every amount on incompatibility/incompleteness |
| M1709 | Discoverable Risk/local_review catalog route, keyboard receipt picker/drop, separate pin and generated complete/missing/flow |
| M1710 | Accessible signed magnitude bars and exact scroll-contained table, units and no performance/flow inference |
| M1711 | Deterministic counts-only redacted JSON/print, private amounts excluded and clear/cancel/no persistent state |
| M1712 | Three fresh native fixture parity matches, 44 corrupt/repinned hostile controls, generic accessibility/base path and offline interaction verification |

The Node tests independently repin altered receipts to challenge semantic
checks (not just original pin rejection), including monetary leaks in withheld
states, wrong component/residual, coordinated row edit, route/coverage/
metadata discrepancy, duplicate/noncanonical bytes, invalid rational and
wrong external pin. Three generated full native byte parity cases complete.
44 hostile controls, prior route catalog test exact 24 routes/six groups,
parent generic web quality/base-path plus parity 8/8, Ruff and TypeScript
passed. Isolated Next static build passed (28 generated pages including snapshot-bridge).
Fresh 390px and 1536px Chrome took loaded page offline and tested keyboard
complete demo, exact interaction/zero residual and accessible chart, both
incomplete and changed-flow withholding, file picker/drop, incorrect pin/retry,
repeat redacted JSON, print exclusion, clear, zero HTTP requests and unchanged
local/session storage keys. No first page load offline or deployment claim.

Run:
    node apps/web/tests/extension-web-v48.cjs
    python -m pytest tests/test_private_snapshot_bridge_web_parity.py
    # after /quantai/app/ base-path build; local Chrome required
    node apps/web/tests/extension-web-v48.cjs --browser

No real customer input, unavailable source data, network market feed,
trade/order/fee, performance claim or commercial clearance.
