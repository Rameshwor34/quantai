# Market Terminal phase 3: rights-bound durable capture admission

## Why this gate exists

An accessible API, a customer file, or even a paid data subscription does **not**
establish rights to retain raw observations forever, publish them externally,
sell analytics, train a model, or redistribute the data. Those uses are separate.
An append-only archive cannot meet a source requirement to remove inputs or
backups at expiry/termination. Do not put revocable or retention-limited data
into that archive in the first place.

The preceding hosted CI run
[52827134253](https://github.com/Rameshwor34/quantai/actions/runs/52827134253)
passed the web and three native development targets; the independently reproduced
same-run evidence is in `product_market_terminal_hosted_ci_52827134253.json`.
This next milestone changes the local research archive admission, not a live
brokerage, paid feed, data entitlement, commercial service or signed app.

## Local admission lanes

`src/quantai/data/market_source_rights.py` accepts bounded UTF-8 JSON metadata
(maximum 32 KiB) pinned to independently supplied exact SHA-256 bytes. No provider
network call, credential or actual contract is read by the tool. The metadata
is an **operator declaration**, not an authenticated grant, legal advice or an
independent assessment of contractual text. Two distinct evidence hashes refer to
the terms and the claimed permission that the operator has reviewed and retained
separately. Neither their contents nor legal sufficiency is verified.

The record names a provider alias, exact session and source/venue pairs, and the
SHA-256 of the immutable full tape header (all instrument identities, kinds,
units, decimals, initial sequences and declared age limit). It also names an
explicit authorized observation date interval, declared review/effective/expiry
and revocation UTCs, retention class, and individually permitted uses. Unknown
fields/types/uses, duplicate keys or pairs, zero placeholder pins and invalid
dates fail closed. Each source batch matches the exact header, source set,
observation interval, original captured clock and separately supplied rights
review clock; local rights review time is not an independently authenticated
wall clock. The rights decision must not be inferred from a historical replay
cutoff.

| Declared case | Result |
|---|---|
| Generated fictional tape, no external rights record | Unchanged bounded fictional archive path; fictional declaration is not source authentication. |
| Reviewed written permission declaration, indefinite nonrevocable local retention, explicit local analysis and durable raw retention, exact scope and clock binding | May enter durable local archive, with exact metadata digest bound into the chain. |
| Metadata review alone | Candidate only, no source capture yet bound. |
| Revocable cache with separately declared local analysis and cache use | `revocable_store_required_not_implemented`; no durable write. |
| Memory-only authorization | `memory_only_no_archive`; no durable write. |
| Expired/revoked/unverified/mismatched rights or no durable-retention declaration | Block; do not ingest or rewrite the archive. |

A finite expiry or a declared revocation **even in the future** prevents admission
to the durable lane. The current implementation deliberately does not build a
revocable cache: encryption, authenticated revocation/expiry jobs, provenance,
copy inventories, backup deletion and independently verified recovery/deletion
would be required separately. A valid payload, permissive declaration or provider
identifier cannot turn those requirements into a grant. No public/commercial
display, raw redistribution, derived export, AI training, actual provider
entitlement, or revocable storage is enabled even if the input declares those
uses; all such flags remain false.

For external local input, `--rights-scope user_declared_authorized_local_only`
now requires the exact rights document, independently held SHA-256 and a separate
rights review UTC. The new linked batch chain binds
`user_declared_durable_v1:<rights-record-sha256>`; a different record cannot be
used to extend or replay an existing capture. Reopening requires the original
metadata with matching pin and a scoped replay decision. Legacy unbound
external captures are preserved but replay/append are withheld; this version
does not silently upgrade or delete them. Generated replay remains byte-for-byte
compatible. Local browser file export requires an additional explicit
`local_raw_export` declaration. This controls the normal CLI's file publication;
it is not DRM or an OS-level security boundary preventing a privileged caller
from redistributing a returned local byte string.

Keep rights documents private (the `*.market-rights.json` pattern is ignored by
Git), alongside the independent expected archive-head and record pins. The
archive does not store the actual rights document or an authenticated contract,
nor verify whether an operator truthfully labels generated material. It does not
support real feeds, customer/tenant identity, signed grants, current external
revocation lists, data access authentication, real legal-hold decisions,
encryption, secure erasure or commercial approvals. A real provider integration
must acquire lawful access and written rights, and implement independently tested
retention and access controls before ingestion. Existing local legal restrictions
including Nepal's restrictions on crypto transactions are not altered by this
market-data research tool.

## Fictional, reproducible demonstration

The committed `scripts/fixtures/market_rights_demo.json` is a fabricated
permission exercise for the same generated 30 observations in the prior capture
demo. Its evidence hashes deliberately hash *fictional* strings; they are not a
license. Exact metadata SHA-256:
`99e1acee4be1446201a1ecdad95aec2630e897152a439ae86825eadb874066a2`.
The normal `generated_fictional` demonstration in
`product_market_capture_store.md` still works unchanged. To exercise the new
metadata review without reading any market data:

```bash
python scripts/review_market_capture.py review-rights \
  --rights-record scripts/fixtures/market_rights_demo.json \
  --expected-rights-sha256 99e1acee4be1446201a1ecdad95aec2630e897152a439ae86825eadb874066a2 \
  --rights-as-of-utc 2026-01-02T13:00:00Z
```

It reports `durable_candidate_needs_exact_capture_binding` and every actual
provider/commercial authorization gate remains false. In a **new** local
database only, append the two existing generated fixture batches with the three
same rights flags and scope `user_declared_authorized_local_only`. For the first
batch use independent genesis and raw pins from the earlier demo; use the new
first head `9e4ea1e6186c0490557f54c6619b60d92dafa71b8c2fa080816193d9cac1954d`
for the second. The final rights-bound head is
`987529d8acbade42a90565d2f1cecbe3ae5b3b02108a43793874706c9b3c2dab`.
Replay with that head, the same exact rights flags, capture-only cutoff
`2026-01-02T12:01:27Z` and optional new local export. The exported bytes are the
same `ab96257c9d3236dc8b03f76855623c7b7ffc27ec762e2a3b487e5f4ebbb55ae4`
as the generated-only path, with 30 observations and the same two within-age,
one sequence-gap and one stale state. Actual CLI receipts are in
`product_market_rights_demo_review.json`.

## Verified constraints, not provider approvals

Previously reviewed official source policies, checked December 30, 2026:
- [NEPSE terms](https://nepalstock.com.np/terms-of-use): restrictions on reuse,
  storage, derivation and external display beyond permitted personal access;
  obtain explicit written permission before any such source is connected.
- [Coinbase market data terms](https://www.coinbase.com/legal/market_data):
  internal research access does not convey external application, redistribution
  or machine-learning usage permission. No Coinbase data was fetched.
- [CoinGecko API terms](https://www.coingecko.com/en/api_terms) and
  [commercial/custom license comparison](https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses):
  display and redistribution are different permissions; active-access caching,
  refresh, encryption and termination-deletion conditions need separate review.
- [S&P DJI data licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing/):
  access to public index levels is not a real-time display/license for a paid
  application. Actual provider and commercial quote permission remain absent.

No real data, customer document, paid account, market-data provider credentials,
or trading/broker/wallet connection has been used. These conditions are reasons
to block automatic integration, not a substitute for checking actual agreed
terms and applicable law before accessing any source.

## Verification and remaining gates

45 rights-admission tests (fictional only) plus all 37 pre-existing durable
archive tests passed: indefinite-vs-finite retention, active/expired/revoked or
unreviewed records, exact source/venue/session and tape header pin, out-of-scope
observation intervals, source/contract changes, duplicate/hostile JSON, missing
metadata, old unbound archive refusal without deletion, exact independent head,
idempotence, and local export refusal without a separate grant. Actual CLI
metadata review → two exact fictional append batches → independently pinned
replay export reproduced the existing browser tape bytes. Generated
TypeScript/Python replay parity still returns 96 cutoff/clock cases, 72 available
and 24 withheld, 288 matched instrument states, exact witness SHA-256
`5f94a015b027e9a5aa90fefc284d3432b2f0d1a79d3a28476a86496aca7cd33d`.
Ruff and existing 22 hostile browser tape controls passed. No real customer,
external rights approval, provider deployment, physical-device, store/billing,
live or research-performance claim. The Q106 and Q291 audit items remain partial
evidence gates; independent license/consent, revocable storage, authenticated
clocks, live feed/data accuracy, and OS-level deletion are not verified.
