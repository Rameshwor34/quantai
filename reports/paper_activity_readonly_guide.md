# Generated legacy account activity read-only adapter (M1833–1840)

This local synthetic account-activity interoperability exercise is distinct from M1768 order-status snapshots. It observes explicit provider-like transaction deltas and account-level fee records, compares them to independently verified neutral generated fill history, and withholds any complete generated ledger comparison if evidence is missing or unsupported. No actual brokerage account, credentials, requests, HTTP/SSE client, live venue data, actual trades, fees, cash, positions, or financial actions. Only public documentation was browsed. Generated records were hand-authored, not actual provider exports or copied example payloads.

## Official public documentation

- [Alpaca Account Activities](https://docs.alpaca.markets/us/docs/account-activities): legacy trade activity uses FILL and provides individual execution quantity, cumulative quantity, leaves quantity, price, side, symbol, transaction time, order ID, fill/partial-fill type and opaque activity ID. Nontrade activity has a separate signed net amount/date shape, with USD FEE among supported provider types. Date may describe activity or settlement, not exact fill time.
- [Retrieve Account Activities](https://docs.alpaca.markets/us/reference/getaccountactivities-2): read-only activity listing and pagination via activity IDs; date filters refer to creation date rather than settlement; nontrade fee creation can occur the following day. This is why the generated example uses explicit next-day fee records and does not attach a guessed fee to each fill. No endpoint called. [Current general activity reference](https://docs.alpaca.markets/us/reference/getaccountactivities) also lists CORR and other activity types.
- [Activity SSE](https://docs.alpaca.markets/us/docs/activity-sse): newer interface has trade corrections/busts and financial activity semantics, distinct from order lifecycle status updates. This adapter intentionally does not implement that stream, correction/bust reversal, or synthesize accept/cancel/expiry/replacement status from financial activity.
- [Paper Trading](https://docs.alpaca.markets/us/docs/paper-trading) and [data redistribution support](https://alpaca.markets/support/redistribute-alpaca-api): paper-only simulation does not imply real fill quality or commercial redistribution entitlement. Provider docs state API data may not be redistributed. No real data or provider account used. Nepal/live jurisdiction eligibility and any commercial data rights remain separately unverified, no actual account creation or brokerage action.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1833 | Official current public legacy activity semantics, fee/date/pagination and unsupported correction boundary; strict generated paper-only mode. | Defines realistic read-only subset without claiming brokerage integration or data entitlement. |
| M1834 | Exact bounded synthetic FILL shape with opaque activity ID, generated UUID, whole-share delta/cumulative/leaves, exact cent price, source and local observation clocks. | No rounding or fabricated fills from cumulative value. |
| M1835 | Distinct neutral account-activity observation schema, exact duplicate idempotence, conflicting identity quarantine, per-order cumulative continuity and source clock checks. | Dedup and missing-first-fill detection without silently repairing history. |
| M1836 | Explicit separate USD FEE debit observations with settlement/date semantics; unknown/correction/fee-credit types unsupported, named and block account completeness. | Fee totals are observed, not guessed or attributed by timing. |
| M1837 | Independent M1768 order UUID/client identity and M1417 explicit neutral execution source plus M1256 underlying receipt pins; compare per-order explicit deltas, cumulative, leaves, side/price and source synthetic time. | Reproducible broker-neutral evidence comparison, not actual account verification. |
| M1838 | Separate raw unique fill delta shares, reported cumulative highwater diagnostic, known-prefix/unquarantined fill quantities and exact matched deltas. | Missing predecessor leaves cumulative claim unverified; unknown/contradictory suffix cannot become an invented execution. |
| M1839 | Conditional generated aggregate cash/positions only if full explicit fill, fee and account scope match, no unsupported corrections/identity conflicts. No missing fee assumed zero or per-fill fee allocation. | Honest financial reconciliation boundary, no actual account ledger fabricated. |
| M1840 | Bounded aggregate receipt without raw IDs, independent exact source/output pins, no overwrite, 14 tests and repeat proof. | Reproducible low-cost offline acceptance artifact. |

## Input and inference boundary

The schema is quantai.generated-account-activity.fixture.v1, mode offline-generated-readonly, profile alpaca-legacy-v2-account-activity-subset, paper environment. It is a deliberately narrow projected subset of legacy activity responses, not an SDK, HTTP request schema, actual account export or general provider importer. Explicit local delivery ordinal orders arrivals, not a provider sequence; opaque ID is never parsed as timestamp/sequence or used to infer missing pagination. FILL quantity is explicit delta, cumulative is reported cumulative claim and leaves is arithmetic reported unfilled quantity, not proof an order is open/cancelled. Whole-share positive delta, exact integer-cent price, explicit fill/partial type must agree with leaves. Per-order prefix accepts only cumulative equal to sum previously accepted explicit deltas plus current delta, same mapped source order identity/side/symbol/quantity/limit and observation ordering; no source-time reversal or delta after reported full completion. Missing predecessor/cumulative contradiction quarantines order, no reordering or synthetic fill. Exact duplicate activity ID/object is idempotent; differing content quarantines affected order or fee scope. Known pre-quarantine history remains diagnostic, not full evidence.

Nontrade subset is explicit type, opaque ID, date and signed USD cent amount. FEE debit (negative or explicitly zero net amount) observed separately. Positive credit unsupported in this narrow debit-only profile. CORR/bust/correction and unknown nontrade retained as unsupported evidence, not interpreted or automatically reversed. Fee date is not a fill timestamp, no per-order attribution or invented allocation. Missing fee rows yield null explicit total, not zero. Partial fee coverage or unsupported/contradictory activities makes full fee support unknown. Complete explicit differing fee sum is reported discrepancy, not silently corrected to expected.

M1768 status source provides independently verified generated UUID-to-client-order identity map. It does not synthesize activity deltas. M1417 provides explicit expected fill deltas; comparison in this fixture declares source observation and generated transaction times aligned, not a real-world assumption that source observation time equals provider execution. Independently verify M1768, M1417 and M1256 source receipts/pins first. Match explicit per-order delta/side/price/time/cumulative/leaves/type in causal observed order; no matching by price/symbol coincidence alone. Exact complete fill agreement requires declared complete generated fill scope and no quarantined/extra/missing/discrepant deltas. Report raw unique explicit delta shares separately from reported cumulative highwater sum (diagnostic, not execution proof), known prefix and matched explicit delta totals.

Only a complete declared generated account scope with exact matching explicit fill deltas, complete explicit aggregate USD fee match, and no unsupported/correction/fee conflict may reconcile fictional cash and holdings using independent source starting cash. No actual account read or ledger created. No per-fill fee attribution even when aggregate fee matches; if any required evidence absent, conditional generated account ledger is null. No automatic ledger repair, trade or financial recommendation.

## Actual generated witness

Ten raw activity rows; eight unique IDs; six explicit FILL deltas totaling nine shares; two independent next-day USD fee debit records (-10¢ and -8¢) and two exact redeliveries. All six explicit deltas match pinned neutral source; buy principal 5,000¢, sell principal 2,485¢. Explicit aggregate fee 18¢ equals source ledger fee. Complete generated scope conditionally reconciles fictional starting cash 6,000¢ to 3,467¢; ALPHA2/BETA1 retained, no per-fill fee attribution. Four source orders explicitly filled, four source orders no expected fills. This is synthetic evidence only.

Adversarial tests: remove first partial and its redelivery, unique explicit shares8 while highwater9; unknown cumulative gap, no complete ledger. Missing fee rows null, not zero. Partial fee/account coverage keeps ledger null even if observed amount matches. Explicit +1¢ changed total fee is discrepancy. Correction/unknown nontrade or positive fee credit blocks ledger. Conflict duplicate fee makes observed aggregate unknown; conflict FILL quarantines order. Valid changed exact price detected; no alternative fills. Fractional/unsupported/future/live input rejects.

- Read-only base 1ff3de0772a17acce1900506e67185ecca853f15 plus M1768 staged dependency.
- Generated activity fixture SHA-256 216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e
- Independently rederived M1768 status receipt b0940852fd47ba5fbb5afc16f432a349e2b6b0fe273ee728cc95d670a246fda8
- Independently rederived M1417 neutral receipt 56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12
- Two isolated CLI receipts byte-identical, 3,048 bytes, SHA-256 08fb5e6ede21babea593dadf00ab85d4dd1b222db77d9b797d83fc0985c7d0d9
- Independently verified body 27fbbde9548f355d524a5bf795d1940caf8cf699c91818a3510fa60173ddd91d
- 14 focused tests passed (1.52s), Ruff clean.

## Local replay

```powershell
python -I -B scripts/audit_paper_activity_readonly.py run `
  --fixture scripts/fixtures/paper_activity_readonly.json `
  --expected-fixture-sha256 216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e `
  --status scripts/fixtures/paper_provider_readonly.json `
  --expected-status-sha256 632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c `
  --neutral scripts/fixtures/paper_neutral_export.json `
  --expected-neutral-sha256 fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --expected-paper-receipt-sha256 3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a `
  --expected-neutral-receipt-sha256 56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12 `
  --expected-status-receipt-sha256 b0940852fd47ba5fbb5afc16f432a349e2b6b0fe273ee728cc95d670a246fda8 `
  --out activity-new.json
```

Verify same pins, replace run by verify and output with --receipt activity-new.json --expected-receipt-sha256 08fb5e6ede21babea593dadf00ab85d4dd1b222db77d9b797d83fc0985c7d0d9. No existing output overwritten or external access.
