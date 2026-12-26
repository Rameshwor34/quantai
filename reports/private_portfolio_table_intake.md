# Private neutral portfolio table adapter (M1569–M1576)

A private offline bridge from a customer-owned neutral table set to the
existing exact native fixed-basket portfolio intake. It does not support any
real broker/vendor export schema, fetch prices or FX, infer missing positions
or cash, place orders, calculate P&L or advise trading. Source authorization,
account completeness, currency precision, clock, holdings/marks and FX rights
are user declarations, not independently verified. Example entirely generated.
See reports/private_portfolio_intake_guide.md for the native contract.

## Explicit schema and inputs

Choose csv_tables or native_json explicitly (no autodetection). The separate
strict declaration config is mandatory in either mode: source authorization,
all cash and holdings declared fixed-long-only/no liabilities, one explicit
mark status per holding, supplied directional FX only, major-currency/underlying
unit convention, base and distinct anchor currencies, same holdings and valuation
canonical UTC second, maximum mark and FX ages. Independently retain every
exact source file pin and the configuration pin. Pins establish byte identity
only, not ownership, authenticity or source publication time.

CSV mode requires exactly five separate restricted ASCII CSV tables with these
headers and either consistent LF or CRLF line endings. No quoting, inferred
columns, whitespace trimming, exponent syntax or silent duplicate identities.

    code,minor_digits
    currency,amount_major
    instrument,currency,quantity_units,units_per_lot,quote_basis
    instrument,status,currency,price_major,price_basis,event_at,observed_at
    from_currency,to_currency,to_major_per_from_major,event_at,observed_at

Tables are respectively currencies, cash, holdings, marks, FX. All cash currencies
must be explicitly listed, including zeros; no absent cash row silently becomes
zero. Native currency precision is declared 0–4, not ISO verified. Stable
instrument IDs are unique native uppercase letters/digits/hyphens/underscores
(first character letter). Holdings positive quantity/lot size exactly divisible
into integer lots; no rounding, shorting or leverage. Exactly one marks row
for every holding: present requires all supplied fields, absent requires
all five quote fields blank. Mark currency and price basis match holding.
Exact per-lot mark in minor units, price basis major_per_unit or major_per_lot.
No orphan mark or presumed mark absence. FX row declares target-major per
one source-major, event and observation UTC. Duplicate unordered pairs,
same-currency pair, invalid ratio, future and inconsistent clocks rejected.
Missing FX paths stay unavailable. The native engine can use exact reciprocal
or declared fresh fixed-anchor cross of supplied quotes; no new source quote
is created. Native freshness and integer/rational constraints apply unchanged.

Native JSON mode requires exact native schema, no extra/missing fields,
the same explicit configuration, all declared cash rows including zero,
and nested null mark for absence. The adapter does not accept arbitrary JSON
or brokerage reports. Both modes validate and deterministically sort currencies,
cash, holdings and directional FX identities into canonical native JSON+LF;
decimal text remains supplied (no rounding or FX invention). Reorder equivalent
tables produce same normalized bytes, but original digest still differs.
Bound each table to 128 KiB, aggregate source set to 512 KiB, config 8 KiB,
native JSON 512 KiB, native instrument/currency/FX count limits. Native source
contract exact, no economic identity/corporate-action matching inferred.

## Native valuation, withholding and private export

The same existing exact intake.validate_portfolio and receipt_bytes execute
against normalized bytes in both modes. Adapter has no separate valuation
formula. Full native receipt embedded only if complete; on incomplete basket
all complete-portfolio financial metrics are null, native aggregate entirely
withheld (including otherwise available per-currency monetary diagnostics).
Coverage and exact native receipt hash remain; no valuation is inferred.
Return status 3 for withheld structurally admitted input, 2 for blocked invalid
input/pin/file operation and 0 for complete or successful receipt verification.
No implicit cash margin, fees, P&L, arbitrage, commercial clearance, or
investment recommendation. Native normalized source and complete aggregate
are financially sensitive. Stdout emits aggregate receipt; no files written
without explicit --write-normalized or --write-receipt to a new private path.
Choose one write only. Normalized output contains only provided material,
not redaction; do not send to shared/public destinations. It can represent
valid incomplete source; this is not a valuation. No overwrite; independent
--verify-receipt and --expected-receipt-sha256 recompute against same pinned
original source/config, including incomplete status.

## Milestones

| Milestone | Acceptance and research/industry value |
|---|---|
| M1569 | Exact bounded source set + independent per-file/config digests and explicit rights/snapshot declarations; auditable ingestion |
| M1570 | Strict neutral currencies/cash/holdings tables and explicit all-currency balances; avoids guessed zero cash or identity collisions |
| M1571 | Explicit present/absent marks, complete status per holding, unit/currency/basis matching and exact native lot/minor arithmetic |
| M1572 | Directional supplied FX pairs, age/as-of, native reciprocal/anchor routing only; no synthetic quotes |
| M1573 | Explicit native JSON alternative, exact metadata agreement and deterministic canonical native shape; equivalent formats portable/reproducible |
| M1574 | Exact full native valuation receipt parity, incomplete aggregate/financial results withheld entirely; no false whole-basket NAV |
| M1575 | Aggregate receipt with original/normalized/native digests and opt-in atomic new normalized/receipt export + pinned verify |
| M1576 | Seven generated source/config fixtures, 38 adversarial/regression tests, Ruff and three twice-repeat actual CLI cases |

## Generated input and reproducibility

All fixture paths under tests/fixtures/private_portfolio_table_*_synthetic.*.

| Source | Bytes | SHA-256 |
|---|---:|---|
| config JSON | 614 | 14b31385172d6d065cb34d09e03cf9b44a09aba53fdaf2084348d12c98ef5170 |
| currencies CSV | 48 | 01cd182f78e3212c22d3834594a6b2cf3b92c79e90c3c869df5da9f7eff69c58 |
| cash CSV | 64 | 77dae54d762b613b2ffa9b010f97f421b3ba4aea61beda88463588217c3eb02c |
| holdings CSV | 155 | 5158779b2837870dce47c2782fe5b99bf4c0a70301f4749b8cbd448854ea6833 |
| marks CSV | 315 | 0258722c420eecbddc60dae06d127460a05388840b7673f3c9975bee1f886376 |
| FX CSV | 233 | 1e623236b6206ed276403e2910b662b73f21ba33b92277bdf496e1eceb61d8b5 |
| native JSON | 2765 | 44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342 |

CSV CLI: python -I scripts/intake_private_portfolio_tables.py --format csv_tables
plus --config and --expected-config-sha256; for each of currencies, cash,
holdings, marks and fx supply --NAME PATH and --expected-NAME-sha256 PIN.
Native generated command:

    python -I scripts/intake_private_portfolio_tables.py --format native_json --config tests/fixtures/private_portfolio_table_config_synthetic.json --expected-config-sha256 14b31385172d6d065cb34d09e03cf9b44a09aba53fdaf2084348d12c98ef5170 --native-json tests/fixtures/private_portfolio_table_native_synthetic.json --expected-native-json-sha256 44194616a9f9d6076eb279c1effe564a2883517d177434a28c1122359aa71342

## Actual generated repeated witnesses

Both formats normalize to same 1945-byte native source SHA
e96227e800930a224d8307eaa35fa6952d38be604f9290af467ffd2d49df8e1f.
Full native receipt SHA d991f1f75cfc9aca255af825b965acf3a6fbd77ba15c5ba622862d70f092e064.
Identical native aggregate exact NAV 20700 minor USD (207.00 USD), 5 declared
currencies incl explicit zero CAD and GBP cash, 3 positions, supplied FX
direct/reciprocal/anchor. Original source receipts differ appropriately because
formats and raw pins differ. Three independent CLI cases each twice-repeat exact:

| Case | Receipt bytes | SHA-256 |
|---|---:|---|
| CSV complete | 6476 | aa5149490560ee953ac56de7cb02aafa06086287ca36bff40f212d4d59d3dbfa |
| Native JSON complete | 6090 | 2123c3c30a896afa05b6eb7cfd44dfa7144e7ffdf621faa8181c8a1dc41f9558 |
| Native JSON absent mark (generated temporary canonical variant) | 1652 | dc4d73e12cfe87c77a91f7f098c41f9f4828a5daaa5085093cd98fd8d207acb4 |

Absent mark variant replaces generated first position mark with null.
Native normalized source SHA
0349fc5576dcb9c1de81728b11a5f7e85fbf87686027af53e0f0f668d6ad54e3
(1807 bytes); exact underlying native receipt SHA
a0daf096f2ee20e6e31a3cae45de6c1c662119a02678e1bfbcfdf15050648a4a;
adapter status 3, NAV null and no complete native monetary aggregate.
38 focused tests and Ruff passed including deterministic native parity,
incomplete/stale/missing FX, duplicates and clocks, file opt-in no-overwrite,
pinned verification. No actual customer data, trading, paid service, market
data acquisition or source rights authentication.
