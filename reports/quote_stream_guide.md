# Generated quote stream normalization (M1129–M1136)

This is a fixture-only evidence module for later broker-neutral **paper**
research. It does not authenticate to Alpaca or any provider, open a network
socket, fetch data, use credentials, place orders, simulate real fills, or
establish legal eligibility or data access rights. All six included input
streams are generated solely to exercise documented message shapes. A source
label on a user-provided fixture does not prove that its contents are generated
or authenticated. The existing paper-order and public API modules are
unchanged. No new paid dependency, market feed, or account was used.

| Milestone | Deliverable | Industry/research value |
|---|---|---|
| M1129 | Explicit source/feed/schema, price currency, versioned size units and bounded generated envelopes | Prevents assumed identity, permission and unit equivalence |
| M1130 | Three documented quote shapes parsed without binary floating point | Preserves decimal market inputs and refuses malformed fields |
| M1131 | Exact nanosecond event and independent arrival clocks | Prevents future and stale records from masquerading as current |
| M1132 | Isolated per-source/feed/instrument admission and strict clocks | Prevents silent reordering, duplicate/conflict replacement and feed merging |
| M1133 | Crossed, zero side, stale, future and malformed quarantine with deterministic accounting | Measurable reasons rather than invented liquidity |
| M1134 | Exact whole-lot and cents/tick projection with synthetic bounded capacity | Fail-closed integration with existing paper Quote contract |
| M1135 | Source-separated quote-only paper replay and aggregate digests | Tests contract compatibility without order submission |
| M1136 | Fresh local CLI, independently pinned receipt, exact tests and repeatability | Portable review evidence without data release or live connectivity |

## Official documentation inspected 26 December 2026

* [US stock real-time quote definitions](https://docs.alpaca.markets/us/docs/real-time-stock-pricing-data): the quote shape has keys
  T, S, bx, bp, bs, ax, ap, as, c, z, t. Prices are JSON numbers;
  sizes are integral round-lot counts. IEX, SIP and delayed SIP are distinct
  feeds and are never treated as equivalent. This implementation supports only
  the v2 shapes for these three named feeds. It does not claim subscription
  eligibility.
* [International stock v3 quote definitions](https://docs.alpaca.markets/us/docs/real-time-stock-data-v3):
  quote keys T, S, bp, bs, ap, as, t. Prices are string decimal values, sizes
  integer strings, and symbols have a primary-listing MIC suffix; market
  currency is local to each traded instrument. Feed-specific MIC constraints
  follow the documented exchange-specific feeds versus EuroCTP. The docs
  specify the size field's representation, not actual per-listing lot
  metadata, so this fixture separately stipulates shares or round lots.
  The documented international feeds require subscriptions; no live access
  is attempted or proposed as a free source.
* [Crypto real-time quote definitions](https://docs.alpaca.markets/us/docs/real-time-crypto-pricing-data):
  quote keys T, S, bp, bs, ap, as, t. Prices and quantities are JSON numbers;
  size refers to the pair's base asset, not a multiplied lot count. Location
  is kept separate (us, us-1, eu-1) rather than inferring stable provider
  identity. The crypto fixture is historical-style generated research only,
  not an exchange connection or transaction.

An envelope stores exact original payload JSON text and a separately supplied
arrival clock; the parser never treats the market event time as a known
arrival/publication time. The input fixture's source is explicitly
`alpaca-doc-shaped-generated`; price currency and
`generated-unit-declaration-v1` size unit/multiplier are independently named
synthetic metadata. An assumed round-lot size of 100 in the example is **not**
an asserted exchange rule for all listings or dates. US quote venue/tape and
condition codes contribute to normalized identity but are not interpreted as
firm/executable quotes. The adapter does not reproduce market microstructure.

## Causal and exact contract

* UTC Z timestamps only, from 1970 through 2100, with 0–9 fractional digits.
  Validate full calendar/time, retain exact integer nanoseconds and normalized
  nine-digit representation. Other RFC3339 offset formats and leap-second
  encodings are refused rather than silently approximated. Monetary/size JSON
  numeric lexemes are bounded unsigned fixed decimal notation (up to 12
  integral and 9 fractional digits); exponent notation, booleans, unexpected
  fields and duplicate JSON keys fail. V3 sizes require integer strings
  specifically. Since each value is decoded to exact rational, lexical
  decimal equivalence does not depend on binary float.
* State is one explicit source/schema/feed/instrument tuple, not a merged
  ticker. Every subsequent observed arrival in that stream must strictly
  increase; malformed payloads with valid envelope clocks still advance
  arrival chronology. Nonfuture parsed quotes occupy their market timestamp
  identity and nonfuture newest times advance its high-water mark, including
  quarantined crossed/zero/stale quotes. A nonfuture older unseen market
  timestamp is quarantined. Future events never advance market identity or
  high-water. Same market timestamp and exact normalized content with same
  wire bytes is duplicate; same semantics differing lexical bytes is semantic
  duplicate relative to the original. Distinct content at that time is a
  conflict, even if the original was invalid. The prior historical normalized
  record is not retrospectively replaced. All admission categories exclusive.
* Freshness is based on exact arrival nanoseconds minus event nanoseconds,
  including the boundary; future event negative age, stale positive excess,
  either-side zero price/size, and crossed bid above ask are not admitted.
  Locked bid equal ask is admitted as hypothetical quote, not proof of fills.
* No quote sequence number is present in these reviewed shapes. The receipt
  explicitly reports gap status unknown; count ratios, arrival clocks and
  digest consistency do not establish stream completeness. No invented
  sequence detection or reconnection.
* Normalized price is currency major per declared native unit. Native size
  = wire value times explicit source units per wire size. Paper projection
  supports USD only: cents per paper lot = exact price × 100 × native units
  per paper lot. Both prices must be integer cents and exact multiples of
  declared paper tick; both native sizes must divide evenly into paper lots.
  Exceeding the existing paper price/quantity envelope is refused even if a
  smaller cap could fit. A nonzero subsecond event **or arrival** is refused,
  because truncation could change order relative to whole-second paper
  instructions. No rounding/lossy order inference or native fractional
  quantity support is claimed.
* Each exact eligible side uses min(exact displayed lots, explicitly
  specified synthetic capacity cap). This is a hypothetical quantity cap,
  not true venue depth, fill probability, queue position or execution quality.
  Each USD source/feed/instrument has its own separate quote-only PaperEngine
  harness. No orders/fills are input or output; non-USD streams are not
  represented as USD instruments. No live price feed, trading adapter or
  operational availability implied.

Limits: 32 declared streams, 10,000 envelopes, 4 MiB fixture, 4,096-byte
per-message text, 128 KiB aggregate receipt. No raw quote/position rows or
symbols are exported by this receipt; source/feed/schema/unit metadata,
counts, sequence digests, maximum admitted ages and hypothetical capacity sums
are present. Explicitly pin fixture and receipt file digests and use a fresh
local output file. Local path checks are cooperative integrity checks, not a
hostile filesystem sandbox or third-party signature.

## Generated witness and independent acceptance checks

26 generated envelopes across six streams. 14 admitted; 12 not admitted:
exact-wire duplicate 1, semantic duplicate 1, malformed payload 2, crossed 1,
zero side 2, arrival nonincreasing 1, future event 1, market out-of-order 1,
stale quote 1, timestamp conflict 1. The four exact paper quotes consist of
IEX 2, SIP 1 and generated crypto 1 in separate harnesses. Other ten
admitted quotes refused by the paper boundary: non-USD 2, fractional price
cents 2, fractional lots 2, subsecond clock 2, off-tick 1, out of paper
bounds 1. No order or fill occurred. Synthetic bid/ask capacity sums each
26 lots in aggregate (IEX16, SIP8, crypto2); these sums are unit-tagged
per stream in the receipt, not cross-asset economic capacity.

Hand arithmetic example: USD bid 12.34 per unit and ask 12.35, paper
lot 10 native units imply respectively 12,340 and 12,350 cents per
paper lot; one/two assumed 100-unit source round lots map exactly to
10/20 paper lots before hypothetical cap 8. A separate generated quote
uses paper lot three with a source size 100, refused rather than rounding
100/3 lots. Crypto input with fractional cents, fractional asset size, or
nonzero nanos is rendered ineligible for the integer paper contract.

The fixture's canonical document SHA-256
`e41dd41946db0dd0b24afb464413f422b4b5c0b82133b76eb902931c34460629`.
Two local isolated `python -I -B` executions independently produced identical
7,385-byte aggregate receipts, file SHA-256
`0b52ddf8d76036db3ea7d2c9cebf6a5219f4d665824a7b709b9d3c05249ca979`,
canonical embedded body SHA-256
`60e41a52a801f964dae2fdb6e028daed7f6288a69ba97b1a05b7dd3aa8872b4b`.
13 focused local tests passed and repository-configured Ruff passes, including
negative clock, decimal, malformed-field, duplicate, conflict and
out-of-order tests, same-symbol distinct feed isolation, stale boundary,
no-future-poison, exact projection and no-overwrite CLI tests.

Run from repository root, choosing a fresh local output path with an existing
parent directory:

```powershell
$pin = 'df257f0e0e0da07dc01d17d36237ddfd7bd6071ec8dc5ceaf14938461b218e91'
python -I -B scripts/audit_quote_stream.py run --fixture scripts/fixtures/quote_stream_demo.json --expected-fixture-sha256 $pin --out artifacts/quote-stream-fresh.json
python -I -B scripts/audit_quote_stream.py verify --fixture scripts/fixtures/quote_stream_demo.json --expected-fixture-sha256 $pin --receipt artifacts/quote-stream-fresh.json --expected-receipt-sha256 0b52ddf8d76036db3ea7d2c9cebf6a5219f4d665824a7b709b9d3c05249ca979
```
