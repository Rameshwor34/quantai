# Generated read-only provider status adapter (M1761–1768)

This is a **local synthetic Alpaca Trading v2 order-status subset compatibility exercise**. It does not connect a broker, sign in, create an account, request API keys, call an API, emit orders, simulate actual provider fills, send requests, read market data or support live trading. Only official public documentation was consulted; fixture records were independently generated for this test, not copied from a provider/account response. No paid service or actual financial action. The wrapper explicitly declares generated paper mode; a self-declared label/hash cannot authenticate the origin of actual external records. The narrow adapter is not a general real-account export importer.

## Official documentation and commercial-use caveat

- [Alpaca Paper Trading](https://docs.alpaca.markets/us/docs/paper-trading): describes free paper-only simulation as broadly available internationally, with simulated fills rather than exchange routing, paper-only IEX data entitlement and limitations including market impact, latency-related slippage, queue position and regulatory fees. This is provider documentation, not verified execution performance or permission to use real trading.
- [Get Order by ID](https://docs.alpaca.markets/us/reference/getorderbyorderid-1) and [Get All Orders](https://docs.alpaca.markets/us/reference/getallorders-1): official read-only order-status reference for provider-assigned order ID, client identifier, quantity, filled quantity, average price, timestamps, status and nested order relationships. Documentation/reference metadata only; no request made.
- [Order lifecycle](https://docs.alpaca.markets/us/docs/orders-at-alpaca): explains status distinctions such as received but not routed, pending acceptance, partial, filled, pending cancellation, cancellation, expiration, replaced and day-complete. Day-complete is not universally terminal. [Trading response fields](https://docs.alpaca.markets/us/docs/brokerapi-trading) confirms cumulative quantities/average, and explains asynchronous submission/creation timestamps; no strict assumption that submission always follows database creation.
- [Country availability support](https://alpaca.markets/support/countries-alpaca-is-available) and [non-US account information](https://alpaca.markets/learn/live-trading-account-non-us): actual brokerage availability and onboarding depend on jurisdiction and eligibility. Paper-only global language does not establish Nepal account availability, local regulatory permission, or live brokerage eligibility for this user. No eligibility claim verified via real registration; any future use would require independent current policy/legal eligibility checks and separate user authorization.
- [Redistribution support](https://alpaca.markets/support/redistribute-alpaca-api): official public support page indicates Alpaca API data may not be redistributed. Public documentation availability and a free paper account do not grant client-facing data resale or redistribution rights. Any future commercial deployment would need appropriate contractual rights; no actual provider data is in this fixture or output.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1761 | Read public authoritative status/profile, paper/live limitations, geography and redistribution caveats; documented source links; no provider API. | Scope realistic compatibility without claiming commercial entitlement or account eligibility. |
| M1762 | Strict bounded generated paper environment, canonical IDs, exact field subset, whole-share US-equity limit status only, unsupported notional/fractional/multi-leg/replacement/live rejected. | Clear versioned input compatibility boundary, not undocumented silent coercion. |
| M1763 | Exact reported decimal/cumulative shares, cent-defined limit, UTC update/observation clocks, timestamp and terminal-quantity consistency, no future snapshot. | Preserve cumulative snapshot meaning without rounding, fabricated order events or chronology. |
| M1764 | Explicit neutral read-only observation schema distinct from M1417 lifecycle, conservative state map including unknown/special/pending cancel, never synthesize ACK, fill, cancel or ledger. | Snapshot evidence remains observations, not trade events. |
| M1765 | Local delivery ordinal, exact same-update duplicate idempotence, older update ignored, client/provider identity conflict, cumulative decrease or terminal reopening quarantined. | Stops stale or contradictory snapshots from overwriting known assessment state. |
| M1766 | Independent exact M1417 neutral source and M1256 signal/quote/native receipt pins; compare latest generated snapshot to explicit source order identity, cumulative quantity, reported state and exact weighted-average oracle. | Transparent offline cross-format comparison, not actual provider verification. |
| M1767 | Missing/quarantined, unsupported/unknown, stale-before-source and average-precision discrepancies distinguish withholding; partial coverage never exact-complete claim. | No invented financial totals, no silent precision rounding or fabricated missing source. |
| M1768 | Bounded aggregate/digest receipt without raw IDs, exclusive local output, independently pinned exact verification, 14 focused tests. | Reproducible offline interoperability acceptance with zero execution authority. |

## Narrow neutral observation contract

The input is exact canonical generated local records, profile alpaca-trading-v2-order-status-subset, environment paper. It is a projected subset of order response fields, not a request format, SDK or full provider response schema. Whole US-equity shares in bounded exact decimal strings only; limit price exact integer cents, average retained as exact rational dollars from reported decimal; no floats. Buy/sell, simple, day/gtc only, notional null, no extended-hours, multi-leg or replacement lineage. Unsupported or missing fields fail schema validation. The generated client IDs and UUIDs are fictional. Source update may be fractional UTC seconds, must not exceed local observed arrival, and local delivery ordering must be monotone. Submission timestamp may be earlier than creation; no invented chronological assertion. Cumulative filled quantity cannot exceed requested; partial/filled/canceled/expired/rejected label consistency validated. Average must be positive for known nonzero cumulative fills, null or zero for no fills.

The read-only adapter produces in-memory neutral-order-status-observation.v1 records with reported cumulative shares, arithmetic requested-minus-reported-filled quantity, and explicit reported state. This is not open remaining quantity after cancellation, not reservation, not a fill delta. No neutral lifecycle event emitted; M1417 explicit submit/ack/fill/cancel/fee stream cannot be reconstructed from order snapshots. Reported new is open-like evidence, not proof of exchange acknowledgment; accepted is pre-routing; pending_new is unresolved acceptance; pending_cancel is never canceled. Partial/filled/canceled/expired/rejected remain reported status observations. Done-for-day, replacement, stopped/suspended/calculated, other special states and future unknown tokens remain nonterminal/unsupported/unknown rather than guessing. Same-update exact duplicate does not replace current observation; older unseen snapshot ignored, not refreshed. Same-update conflicting record, changed immutable identity, one client ID with multiple provider IDs, cumulative decrease or later distinct update after observed terminal quarantine affected identity. This is intentionally conservative for generated subset; actual amendments/replacements and provider-specific terminal metadata changes would require separate reviewed support.

The latest snapshot set is compared only to independently pinned **explicit generated neutral evidence**. Exact expected source event lifecycle and fees already exist in M1417; never infer them from snapshots. Use generated client ID correlation, not broker identity assumption. If latest source update predates expected explicit source event, status unknown; missing/quarantined/unsupported state unknown, valid comparable status/quantity or identity difference explicitly discrepancy. Reported weighted average compared to exact independent generated cumulative fill principal/quantity only if quantity and reported state correspond. Rounded average mismatch stays a distinct nonexact comparison; never calculate actual price delta, fees, positions or cash from the reported average. A complete generated coverage declaration cannot certify actual pagination or full account coverage.

## Actual generated witness

21 snapshots for eight generated orders; 19 admitted, one exact duplicate idempotent, one unseen older snapshot ignored. Explicit historical unknown provider token and pending cancellation, accepted/pending_new states retained as distinct. Latest reports two filled, two canceled, four rejected, all eight match independent M1417 explicit generated order quantity/state/weighted-average oracle; nine cumulative reported shares equal nine explicit previously generated source fills. This does not reconcile an actual provider account, prove historical fill events or reconstruct fees/cash/inventory. Lifecycle events created zero, fill events created zero, actual ledger created false. Tests also cover missing snapshot and partial coverage, latest unknown status, old snapshot before expected terminal, same-update conflict, conflicting client identity, terminal reopening/cumulative decrease, average nonexact discrepancy, unsupported fractional/notional/market/multileg/live/missing fields, future/cent precision and no file overwrite.

- Read-only base fa67c738217d6b3a371e5f530858edfe8cb413a5.
- Generated snapshot fixture SHA-256 632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c
- Independent M1417 neutral import receipt 56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12
- Two isolated CLI receipts byte-identical 2,609 bytes, SHA-256 07ec0ce385dec86dd18445487ab0a95c6b96ad3af00dac19f365ebed332f6336
- Independently verified body b0940852fd47ba5fbb5afc16f432a349e2b6b0fe273ee728cc95d670a246fda8
- 14 focused tests passed (0.89s), Ruff clean.

## Local reproduction

```powershell
python -I -B scripts/audit_paper_provider_readonly.py run `
  --fixture scripts/fixtures/paper_provider_readonly.json `
  --expected-fixture-sha256 632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c `
  --neutral scripts/fixtures/paper_neutral_export.json `
  --expected-neutral-sha256 fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --expected-paper-receipt-sha256 3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a `
  --expected-neutral-receipt-sha256 56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12 `
  --out provider-status-new.json
```

Verify same pins, replace run by verify and output with --receipt provider-status-new.json --expected-receipt-sha256 07ec0ce385dec86dd18445487ab0a95c6b96ad3af00dac19f365ebed332f6336. No network or provider request, no existing output overwritten.
