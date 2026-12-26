# M2577–2584: generated futures variation settlement review

The existing long-only paper engine and independent borrowed-position, collateral, valuation and settlement audits do not evaluate a fixed signed futures position across a declared series of independently observed settlement marks. This narrowly scoped generated evidence module computes exact variation cash claims under a provided fictional cash-per-tick multiplier; it does not create positions, route orders, transfer cash, calculate maintenance/initial margin, recommend trading, claim actual clearing conventions or connect to an actual account.

- M2577: declared fixed signed contracts, explicit cash minor units (USD/EUR 2, JPY 0), bounded positive minor per price tick per contract, signed integer tick marks. Contract IDs generated; no real instruments or actual venue.
- M2578: explicit strictly increasing mark boundaries and independently declared cash due timestamps. No inferred holidays, expiry, settlement calendar or default schedule.
- M2579: distinct generated mark and cash claims with source/observation chronology, bounded explicit time, contiguous observation ordinals, exact source clock matching scheduled mark, cash evidence strictly after mark and in the declared currency. Whole observed prefix at each review.
- M2580: exact signed minor-unit variation per period = signed contracts × (current settlement price ticks − previous settlement price ticks) × minor units per tick per contract. Negative futures price ticks are allowed because no positive-price assumption is imposed. This arithmetic is conditional on a fixed fictional position and explicit cash-per-tick factor, not a derivative pricing/margin model.
- M2581: only adjacent independently observed marks can establish period amount; missing or contradictory marks and partial scope are unknown. Delayed mark evidence may reconcile a later review but cannot rewrite the prior prefix; observed cash never implies a missing mark.
- M2582: explicit signed cash claims matched to expected period amount including explicit zero. Nonmatching/conflicting amounts withheld, pending or due-unobserved does not create cash, late source clock disclosed, duplicate redeliveries idempotent.
- M2583: exact per-contract expected = matched + pending signed cash bridge only when all elapsed mark periods are supported without discrepancy, with separate gross pending payable and receivable; no cross-contract or cross-currency netting. No bank/collateral/buying-power balance extrapolation.
- M2584: independent canonical fixture pin, deterministic prefix SHA, fresh local output and exact recomputation, hostile source-manifest/clock/currency/identity and oracle tests.

## Independent generated witness

Fictional USD long +2, 125 cents/tick/contract, marks 100→104→102→102: expected period changes +1000, −500, 0 cents. First explicit credit +1000 matched. Second amount due but not observed: exact expected net +500 = matched +1000 plus pending −500 (gross payable 500, receivable 0). Explicit later debit −500 is matched and duplicate ignored; final explicit zero matches. Final exact generated expectation and matched net +500 cents.

Independent fictional JPY short −3, 10 yen/tick/contract, signed price ticks −5→−9→−7→−8: changes +120, −60, +30 yen. Early independent cash claim +120 is recorded but not reconciled while mark absent. Delayed independent mark later establishes and matches +120. Next −60 match. Final reported +31 differs from expected +30, so only first two matched +60, expected net +90, cash bridge withheld; not a ledger balance or inferred actual transfer. Partial window withholds expected amounts in both contracts despite recorded observations. No sums across USD and JPY.

Coverage is a supplied fictional assertion; cannot prove missing trailing events or actual clearing completeness. Conflicting identity or multiple distinct claims for one period withheld; only a single explicit full claim per period supported. This does not model intraperiod position changes, contract expiration, settlement corrections, interest, margin, liquidation, financing, commissions, FX or actual clearing.

Local CLI: python scripts/audit_paper_futures_variation.py run --fixture scripts/fixtures/paper_futures_variation.json --expected-fixture-sha256 6b9a7d0562a0cd3af885c2ce4defba4006c21f314bc3a5d5e998f9aab699ab2b --out new_local_receipt.json

12 focused tests passed. Independent two fresh replays exact 12,071 bytes SHA256 250017d77eebe78eefb288f70a87e6ff53c05cb8eb5f2a3c96036f3e9f996364, body SHA256 e9394cdceabf5507926feed9b30be8e2e63615c551f7082bf5942806286aa94c. Exact verify and overwrite refusal tested.
