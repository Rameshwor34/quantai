# Browser-local Portfolio Table Intake (M1609–M1616)

Risk route /portfolio-tables/ is a neutral local CSV/native-JSON adapter for
the existing exact fixed-basket portfolio valuation. It is not a broker or
market-data integration, raw customer format converter, performance report,
financial advice or trading facility. Only generated sources used here.
Native contract and source rights requirements:
reports/private_portfolio_table_intake.md and reports/private_portfolio_intake_guide.md.

1. Choose explicit format: five neutral CSV tables (currencies, cash, holdings,
   marks, directional FX) or exact native portfolio JSON. Separate declaration
   config JSON required either way. Source files must conform to the strict
   native adapter format; no vendor-specific inference. Both generated formats
   are available with no file selection.
2. Choose or drop all required local files. Individual CSV limit 128 KiB,
   native JSON/aggregate source input 512 KiB, config 8 KiB; native instrument,
   currency and quote bounds apply. Choose local-computed pins (not independent)
   or supply every separately retained SHA-256 including config. Pins establish
   bytes, not rights/source authentication or market publication time.
3. Confirm rights and explicit snapshot scope. Every declared currency has
   explicit cash including zeros, each holding has exactly one mark status
   (present or absent), stable instrument identity, positive quantity and
   declared lot size, quote basis, minor precision, same canonical UTC holdings
   and valuation, explicit actual event/observed clock, directional FX.
   Missing quote paths stay unavailable; no unknown values are guessed.
4. Run normalization and valuation. Browser reuses existing exact rational
   portfolio arithmetic (BigInt) with supplied direct/reciprocal or fresh
   fixed-anchor cross only. Canonical normalized source has exact sorted
   currency/cash/instrument/FX identities. Source digests retain original bytes
   and ordering. Incomplete valuation withholds all monetary aggregates,
   including otherwise available individual currency diagnostics. Invalid
   input leaves no result. No valuation/environment/provider/network call.
5. Redacted JSON and print omit money, currency/instrument IDs, timestamps,
   hashes and raw records; counts may still be sensitive. Complete exact NAV
   and cash/position split shown only in private screen detail, excluded from
   print/download summary. No complete monetary detail if incomplete.
6. Normalized source is private, not redacted. To download deliberately,
   enable opt-in in advance to retain normalized bytes in page memory, run,
   then choose Download normalized private JSON. Without this choice the UI
   zeroes the normalized byte buffer and offers no download. Clear/cancel
   discards retained buffer, inputs and results; actual browser memory is not
   guaranteed securely erased. No local/session storage persistence or upload
   is initiated by these workflows after the page is loaded. Only explicitly
   requested browser download writes a local file.

Generated complete CSV and native JSON produce identical normalized JSON 1945
bytes SHA-256 e96227e800930a224d8307eaa35fa6952d38be604f9290af467ffd2d49df8e1f
and native receipt SHA d991f1f75cfc9aca255af825b965acf3a6fbd77ba15c5ba622862d70f092e064.
Exact NAV 20700 USD minor units (207.00 USD), five declared currencies,
three positions, supplied exact marks and directional anchor/reciprocal paths.
The complete adapter receipts differ due to original input pins:

| Case | Complete native-shaped adapter receipt SHA-256 incl LF |
|---|---|
| CSV tables complete | aa5149490560ee953ac56de7cb02aafa06086287ca36bff40f212d4d59d3dbfa |
| Native JSON complete | 2123c3c30a896afa05b6eb7cfd44dfa7144e7ffdf621faa8181c8a1dc41f9558 |
| Native JSON absent mark (generated canonical variant) | dc4d73e12cfe87c77a91f7f098c41f9f4828a5daaa5085093cd98fd8d207acb4 |

These are exact prior native M1569 witnesses, not actual customer balances.
The absent-mark variant matches native incomplete adapter withholding: all
complete portfolio financial fields null, native aggregate null, coverage and
digest only.

| Milestone | Research/industry value |
|---|---|
| M1609 | Bounded explicit source formats, independent per-source and config pins, exact authorized declaration schema; trustworthy byte admission |
| M1610 | Strict CSV currency/cash/holdings sorting, unique identity and explicit zero cash; reproducible normalization without inference |
| M1611 | Explicit present/absent mark and direction-preserving quoted FX validation, same UTC holding/valuation, exact lot/precision via existing engine |
| M1612 | Exact native JSON compatibility, canonical normalized bytes and complete native-shaped receipt digest parity |
| M1613 | Discoverable Risk route, dual mode local file/drop, pin choices and generated demo; accessible private product workflow |
| M1614 | Strict incomplete withholding, invalid/stale-state protection, explicit generated context; avoid false financial valuation |
| M1615 | Redacted JSON/print separate from private complete money; normalized download explicit opt-in only; clear without persistent storage |
| M1616 | Nine full native normalized+adapter receipt matches, 37 shared rejected cases, 40 browser negative controls and offline verification |

Actual generated parity covers full CSV/JSON, reordered table, CRLF,
absent/stale mark, missing FX and exact fractional FX. The independent native
test compares complete canonical adapter receipt bytes and normalized byte
identity, not just selected numerical totals. 37 shared native/browser
rejected controls include duplicates, currency/mark/basis/cash inconsistencies,
invalid price/quantity/clock/FX direction, config conflict, unknown/missing
fields and malformed input; three additional browser pin/size controls.
Deterministic redacted repeat. Native parity + exact parent web_quality and
web_base_path 8/8, Ruff and TypeScript passed; prior catalog v40 exact 22
routes/six groups. Isolated Next static build passed (26 generated static pages including portfolio-tables).
Fresh headless Chrome 390px and 1536px tested keyboard CSV example, native JSON
example exact NAV, deliberate normalized download exact digest, file picker/drop,
bad pin then retry, incomplete monetary withholding, two identical redacted
downloads, print privacy, clear, zero HTTP requests and unchanged local/session
storage keys after the loaded page went offline. No claim is made about first
page load offline or deployed site.

Run:
    node apps/web/tests/extension-web-v45.cjs
    python -m pytest tests/test_private_portfolio_table_web_parity.py
    # after /quantai/app/ base-path build; local Chrome required
    node apps/web/tests/extension-web-v45.cjs --browser

No real personal or customer financial data, live source prices, trading,
broker, paid services, commercial clearance or redistribution rights.
