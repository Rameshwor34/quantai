# Generated cross-venue and currency exposure reconciliation (M1713–1720)

This is an offline **pre-trade exposure review simulation**, not an order submission engine, actual reservation, broker/FX service, venue, real holdings, execution clearance or financial recommendation. It differs from the earlier single portfolio risk circuit by explicitly maintaining independent venue and currency evidence, conditional exposure intervals and separate local policy limits. It builds on the independently pinned M1680 synthetic USD status trace and a separate declared generated JPY minor-unit ledger. No actual market data, network, credentials, real trades, paid services, FX conversion, cross-venue transfers or currency netting.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1713 | Source-pinned M1680 generated status receipt independently rederived, exact as-of wire prefixes, separately declared JPY account and minor-unit metadata. | Reproducible multi-venue evidence rather than accepting self-asserted account status. |
| M1714 | Independent local currency explicit event ledger, source/observation clocks, complete declared watermarks, expected cash/holdings/fee/quantity independently reconciled. | Keeps USD cents and JPY zero-decimal minor units distinct, no hidden conversion. |
| M1715 | Fresh complete current inventory versus possible remaining open/pending intent exposure bounds; separate historical-prefix holdings. | Distinguishes current confirmed source position from contingent exposure. |
| M1716 | Closed generated authorization envelope for uncertain but uncontested prefix; contradiction quarantine means null current and possible bounds. | No falsely exact exposure from delayed/unknown state; explicitly conditional finite bounds only where independently declared. |
| M1717 | Hypothetical accepted and pending buy obligation upper amounts from limit × residual plus declared fee cap; unknown reserve bound on contradiction; isolated cash suitability only on fresh complete ledger. | Conservative local principal/fee feasibility, not actual broker funds reserved. |
| M1718 | Fresh exact source-local generated mark, no future/stale substitution; per-venue and per-currency gross/reservation interval aggregates and limit classification. | No cross-currency sum, no offsetting separate venue exposure; unknown totals remain null with partial known contribution. |
| M1719 | Explicit readiness Boolean conditions including cross-venue logical intent uniqueness, source freshness, local/currency gross and obligation limits, isolated cash; all true eligible manual review only. | Ensures bounded exposure review cannot authorize actual execution. |
| M1720 | Bounded aggregate receipt, independent source/output pins, no existing output overwrite, 13 focused tests and two exact repeat witnesses. | Deterministic auditable research result with zero cost or network. |

## Bound contract

All monetary values are nonnegative integer declared local minor units: USD 2 decimals (cents), JPY 0 decimals (yen). The M1680 neutral source's cents are retained only as USD. Independent JPY records explicitly carry *_minor fields; the adapter translates field names internally for unit-agnostic integer ledger arithmetic, never changes numerical units or treats yen as cents. Source events and expected full ledger are independently checked by both lifecycle reconciliation and explicit event aggregation. Watermarks are explicit generated assertions through known rows, causally validated; not live coverage guarantees.

Inventory is long-only. Let H denote known prefix held lots, B/S upper remaining possible buy/sell lots. With fresh complete watermark, H is exact at that generated source assessment; B/S sum open accepted and pending requested residual lots. Under the assumption of no other new order, inventory interval is [max(0,H-S), H+B]. Current holdings remains separately exact. With stale/incomplete but uncontested prefix, H is historical, not current. B/S are independently declared total authorized generated buy/sell lot budgets minus known filled quantities. Bounds are explicitly **conditional** on that closed generated authorization envelope and long-only model; not actual exposure guarantees or proof venue enforced limits. Known submitted volume, price and explicit generated fees must fit the independently declared envelope. Any source contradiction makes current and possible interval unknown (null), even if historical prefix known. No assumption that unknown status is cancelled. No cross-netting same symbol across venues.

For buys, compute possible obligation upper from open accepted and pending residual × (explicit limit + fee cap) on fresh complete source; uncertain conditional envelope uses remaining buy budget × (declared max limit + fee cap). This is a hypothetical upper principal/fee obligation, not actual reservation or guarantee of execution. Lower obligation bound is zero, historical accepted obligation upper and known pending upper separately retained. Contradiction gives null upper bound. Compare isolated cash to possible obligation only when account source is fresh complete; never use another venue's cash. No real fees inferred.

Value lot intervals at latest explicitly source-bound local generated mark only if observed by assessment and source-market time fresh. This is fixed-mark valuation of possible lots at a synthetic observation, not a bound on future market price. Missing/stale mark yields null monetary interval; source confirmed lot interval may remain known. Currency aggregation adds same-currency nonnegative gross exposure and obligations across separate venues; never subtracts positions or converts currencies. If any component unknown, aggregate complete upper/lower null, with known lower contribution and unknown count separate. A known lower contribution exceeding limit is sufficient for lower-bound excess within model, otherwise possible upper excess, unknown or within. Limits are inclusive-cap interpretation (exceeds strictly above limit), explicit local policy not regulation. Review checks all source ledgers fresh, no duplicate logical intent across venues, per-venue and per-currency gross/obligation bounds within local caps, and each isolated cash sufficient. Even if all true, manual exposure review eligibility only, execution authorization always false. No actual broker or pre-trade enforcement.

## Actual three generated assessments

| Wire | USD gross interval (cents) / obligation upper | JPY gross interval (yen) / obligation upper | Review |
|---:|---|---|---|
| 9 | Conditional 200–700 / 510; limits 500 and 450 breached by possible upper. Primary gap: historical1 lot, current unknown, conditional1–6. | 0–4750 / 4040; gross limit4000 exceeded by possible upper. Current1 lot, possible0–5. | Hold unknown/limits. |
| 14 | Fresh exact gross300 / 0 after explicit source reconciliation; both USD limits within. | 0–4800 / 4040; accepted buy obligation upper2020, pending upper2020; gross limit4000 exceeded. | Hold JPY currency gross limit despite isolated checks pass. |
| 28 | Primary contradiction: null complete gross and obligation upper; secondary known lower contribution100. | Lot interval0–5 still supported by local ledger but stale mark yields gross null; obligation upper4040 remains. | Hold unknown, duplicate logical intent across USD venues. |

Independent JPY explicit ledger: initial100000 yen; one filled lot at 900 plus explicit generated fee10 yields current99090 yen and one A lot; pending buy2 and accepted buy residual2, accepted sell1. The USD synthetic venue ledgers are independent and never combined with JPY money. Test-only raised JPY cap to5000 at wire14 makes all declared local conditions true, producing manual exposure review eligibility only (authorization false). Future later mark modification leaves earlier two assessments exact.

## Verified evidence

- Read-only base 21840682b3a8049a47bb1d3db4d4f2d74c1d08a3 plus M1680 staged dependency; require M1680 module and fixture already integrated.
- M1680 source fixture file SHA-256 ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91
- M1680 rederived receipt body 0a80a9c41831e1fd7e474202a61e29b23c3d9182acab4331e347695a99047923
- Exposure plan file SHA-256 f65bce2c2971b4ce5fc9ae56ec19350a7d1a7d4013aa993f8344bab2ec8fde33
- Canonical exposure plan 08943e110350d42ac028bfe7c52f557869b9c754c2aa330886594fb0244e0170
- Two isolated CLI outputs byte-identical 17,424 bytes, file SHA-256 e51457d9bb7831176fc2d4a918e061d3566c7bc2d2f2468c8de024b83576490b
- Independently verified receipt body e0e4114a7896cd16510a67b27887cae30217eacbbeafe0aa6dcb536a196b014a
- 13 focused tests passed (0.81s), Ruff clean.

## Reproduce locally

```powershell
python -I -B scripts/audit_paper_cross_venue_exposure.py run `
  --plan scripts/fixtures/paper_cross_venue_exposure_plan.json `
  --expected-plan-sha256 f65bce2c2971b4ce5fc9ae56ec19350a7d1a7d4013aa993f8344bab2ec8fde33 `
  --fixture scripts/fixtures/paper_status_reconciliation.json `
  --expected-fixture-sha256 ccebd993a57efeb10abb858cc1d1b6962f3761c3726120269cf580e6b8d1fa91 `
  --expected-status-receipt-sha256 0a80a9c41831e1fd7e474202a61e29b23c3d9182acab4331e347695a99047923 `
  --out cross-venue-exposure-new.json
```

Verify same pins, replace run by verify and output with --receipt cross-venue-exposure-new.json --expected-receipt-sha256 e51457d9bb7831176fc2d4a918e061d3566c7bc2d2f2468c8de024b83576490b. No existing output overwritten or actual financial action.
