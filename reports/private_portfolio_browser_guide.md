# Private portfolio browser intake (M1177–1184)

The `/portfolio/` route implements an independently calculated browser-local version of the native fixed-basket intake contract. It accepts one local JSON document or the hash-pinned generated example. It never trades, connects to a broker or requests market data. Only a long-only fixed snapshot with no liabilities is admitted.

## Use

Prepare your source following [the native portfolio intake guide](private_portfolio_intake_guide.md). Use the generated example to inspect the exact fields and lot/currency conventions. For real private data, keep the input on your own computer and use your own authorized source.

- The reader permits at most 512 KiB UTF-8 JSON without BOM, exactly required fields, 2–16 declared currencies, at most 64 positions and 120 distinct unordered FX pairs. It rejects duplicate decoded keys, including escaped aliases, noninteger JSON tokens where integer values are prescribed, unknown fields, unsafe identifiers, excessive structure, and undeclared currencies.
- Cash, quantities, lot sizes, prices and FX ratios are bounded decimal **strings**. Conversion to integer lots and local minor units is exact; no rounding. BigInt fractions reduce numerator and denominator throughout, including values above binary64 exact-integer range.
- Holdings and valuation UTC must agree. Event must precede or equal observed, which must precede or equal valuation. Freshness at the event-age boundary is inclusive; stale marks and FX rates are not silently reused.
- Fresh direct/reciprocal FX is preferred, otherwise use exactly the declared two-edge anchor. A disagreement between a fresh direct and alternate cross is reported; no arbitrary graph routes or arbitrage claim. Whole-portfolio NAV and all weights are null when any active mark or FX conversion is missing or stale. Complete unaffected currencies can retain their independent values.
- Currency shares and HHI describe currency denomination of the marked basket, not macro/FX exposure, VaR, liquidity or future investment performance.

## Report, exact values and privacy

The complete total NAV, cash and position decomposition, weights and HHI are serialized as exact rational strings. Major-unit display rounds half up for readability only; the table and receipt preserve exact native minor units and fractions. Currency chart bars truncate to basis points and are not rendered for incomplete portfolio totals.

An explicit browser envelope `quantai-private-portfolio-browser-envelope-v1` commits to the sorted-key ECMAScript JSON UTF-8 aggregate body. No floating values occur in this schema, and the canonical native body hash matches Python on every parity fixture. The envelope remains distinct from the native CLI receipt; do not pass it to the CLI as if it were the same receipt file.

No instrument identifiers, raw quantities, raw prices, FX rates or filenames are exported. Exact private aggregate balances, weights, clocks and digests can still be sensitive. Review before sharing; no public publishing is required. The page does not issue network requests or write to persistent storage. Clear/cancel and navigation discard the report, but JavaScript memory is not a secure-erasure guarantee.

The generated input is exactly `scripts/fixtures/private_portfolio_intake_demo.json` SHA-256 `1675960737a2cc37f5d5556fdd892c676381e7e8c9d78bffc23495c35eea00d7`. Example complete NAV: 20,700 USD minor units; cash 13,150; positions 7,550; foreign-denomination fraction 107/207. This is generated arithmetic only.

## Validation

`node apps/web/tests/extension-web-v30.cjs` runs 14 exact fixtures and 58 invalid controls; `pytest tests/test_private_portfolio_web_parity.py` compares the entire decoded body and canonical body hash to Python for 14 valid and 56 hostile fixtures. The optional `--browser` mode uses a built static site and local hidden Chrome. No external deployment, accounts, paid feeds or real customer inputs are involved.
