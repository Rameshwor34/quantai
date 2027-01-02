# Nepal Rastra Bank reference FX review

## Scope and source

The [NRB Forex API v1 documentation](https://www.nrb.org.np/api-docs-v1/) documents
a keyless date-range endpoint, its response fields and pagination. The [official
daily table](https://www.nrb.org.np/forex/) distinguishes the fixed INR quote
from open-market rates for NRB's own purposes; other banks' quotes may differ.
These are dated indicative reference amounts, not a NEPSE feed, real-time bids,
live securities prices, tradable FX fills or settlement data. The documentation
does not specify the timezone or first availability of the source's civil
publication/modified labels. Their strings are retained as labels, never
converted to UTC or used to infer historical information availability.

Jan 2, 2027 private technical probe, one TLS HTTPS request to the fixed documented
endpoint via the new bounded CLI, no credentials, redirect, paid fallback or
automatic polling: 5 dates Dec 29–Jan 2 inclusive, 22 distinct currencies,
110 currency-date observations, 10,771 bytes. Exact response SHA-256
`99a206b1bf655f227914ca419747a8743cfce120855e2786140beff58f82a78b`,
device receipt 2027-01-02T08:10:34.475442Z. No original quote values retained by
that CLI invocation. A separate local evaluation with page size 10 had the same
date and quote counts, 10,771 bytes, original SHA-256
`ced9b6132dd13f9c8e627f65286c2bc4302c398221d44172b61fb6aaf0675751`;
independent Python/TypeScript full normalized result digest agreed:
`f18fe5287e9242fa25a2eddd21b127741a3ffa6369cdd2ce9a27c2776c0abe08`.
No actual quote values are committed or published by this milestone. The API
documentation and published rates support a bounded private technical review;
commercial publication, retention, model-training and distribution rights
are not established by a public endpoint. Do not treat a captured date as an
as-issued historical vintage.

## Private workflow

With the project installed, opt into a single private reference request:

```bash
python scripts/probe_nrb_reference_fx.py --from 2026-12-29 --to 2027-01-02 --private-review
```

The CLI prints metadata and a digest, not prices. Only if you have separately
confirmed private retention rights, add `--out /your/private/folder/source.nrb-reference.json`
to save exact response bytes without overwriting an existing file. The extension
is Git-ignored. Never use a private source file in public Git or shared deployment.

Open Market Terminal → Nepal Rastra Bank FX reference. Select the original
JSON, enter its separately obtained SHA-256, and explicitly consent to private
review. Select a currency and date label; compare the quoted source quantity
and exact normalized NPR per **one** foreign-currency unit. The interactive view
includes buying/selling points, normalized spread, original quote quantities,
source clock labels, and a table spanning requested calendar days. No line
interpolates missing days. Missing dates/currencies remain missing, including
an absent currency on a day with other available currencies. No direction,
recommendation, amount to trade or executable costs are inferred. The UI makes
zero external requests and has no export/cache/upload path. Clearing, changing
or revoking consent removes view state; this is not secure erasure of OS copies.

## Admission and arithmetic

- At most 128 KiB and 31 requested calendar dates; one complete first page only,
  exact request echo, total count, links and pagination consistency. Strict JSON
  object fields, duplicate/hostile keys and invalid encoding rejected.
- Exact calendar dates in the declared range, ordering, future Nepal civil-date
  checks, source clock labels valid without asserting the clock's timezone;
  separate device receipt in the CLI. No invented holiday calendar.
- Each admitted currency has the known unit reviewed from the official table;
  unknown/duplicate currency, unit drift, nonpositive or crossed prices, non-cent
  decimal strings and unsupported schema withhold the file. Missing individual
  currencies and dates are permitted and displayed as missing.
- Convert source NPR cents per U foreign units to integer ten-thousandths
  NPR per one unit by multiplying cents by `100 / U`. U is exactly 1, 10
  or 100; no binary floating-point rounding of normalized currency amounts.
  Independent Python integer and browser calculations must agree exactly.

## Tests

44 Python tests plus independent TypeScript mutations, duplicate/hostile
JSON, digest and Kathmandu date-boundary guards. The generated-only fixture
has two dates, a missing intervening date and a currency absent on the
second date; its normalized digest is pinned in both runtimes. CLI mock
checks the exact source, single request and explicit no-overwrite behavior.
Actual endpoint receipts are private technical checks, not licenses.
Browser tests use a separate Decimal oracle, generated and actual local
source workflows, 320/390/1440 px viewports, exact per-unit buy/sell/spread
values, invalid digest and unit rejection, consent revocation, clear/reload,
no overflow/uncaught error/external requests. The checked-in browser tests
use generated data only.

This improves Nepal-specific market reference coverage; does not complete
any of the live-market, broker, authorization, production storage, signed
release or commercial launch blockers.

Local candidate verification completed Jan 2: root and scoped builds succeeded;
12 Chromium journeys (six generated, six private actual-file) at the three
viewports checked 720 exact displayed normalized table cells (270 generated,
450 actual). Each selected corresponding date/summary; no unexpected external
requests or errors. Generated receipt SHA-256
`025a5bd68c412f3fdf2a94dc8e5b376ecd73ebabf1dee9bba1fd42e5aa282409`,
actual-file receipt SHA-256
`82cf40dad11254af193c1e1f86162230d377f6336f930130d8cf42a51a2efad2`.
Root/scoped receipts matched byte-for-byte for each source. This verifies
the NRB candidate UI, not a physical device, commercial release or latest
main reconciliation.
