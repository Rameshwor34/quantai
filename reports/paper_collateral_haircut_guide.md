# Generated isolated collateral haircut review (M2233–2240)

M2200 provides a generated single-USD posted collateral/short-liability diagnostic; existing multicurrency valuation and stress do not model collateral eligibility or margin, and cross-venue exposure does not permit FX netting. This module separately reviews explicitly allocated fictional collateral assets in two isolated pools using local minor units, direct FX bid valuation and arbitrary declared haircuts. It does not transfer cash, execute FX, pool collateral, determine actual margin or advise on trading.

| Milestone | Acceptance / value |
|---|---|
| M2233 | Bounded canonical generated allocation/bid mark/direct-FX/pool schema, exact independent M2200 fixture and expected receipt pins. Separate declared local currency minor digits and explicitly unique allocation identities. |
| M2234 | Independently rederive M2200 and require exact matching as-of review identity/time; only its conditionally observed posted USD cash and fictional requirement may anchor the borrow pool. No use of free cash or restricted short proceeds. |
| M2235 | Explicit allocated EUR cash and JPY security units, bid mark and direct USD-major/local-major FX bid. Exact rational conversion to USD cents, no implicit inverse path, no currency transfer or settlement. |
| M2236 | Apply per-asset explicitly declared eligibility and haircut; round down each eligible credit exactly; ineligible asset known zero, unsupported/missing asset or mark unknown. Tests include fractional-cent credit. |
| M2237 | Independent source and observed clocks, separate mark/FX freshness windows; no future rows, conflicting/regressed rows quarantined, stale or missing price/FX never replaced by zero or a haircut. |
| M2238 | Separate pool requirements and shortfalls; known eligible-credit subset lower bound retained, total withheld with unknown asset or incomplete scope. No cross-pool surplus offset, no pooled score or actual buying power. |
| M2239 | Existing borrow recall/collateral review state stays separate even when this narrow hypothetical credit threshold meets; no overall clearance/execution authority. |
| M2240 | Bounded redacted aggregate receipt with no-overwrite local output and exact independent verification; twelve hand/adversarial tests on unit conversion, floor, missing/stale, conflict, duplicate allocation, source clock/pin and non-merging. |

Generated witness: pool-borrow uses 500¢ posted USD and 200 EUR cents at USD/EUR bid 1.10 with 20% haircut, yielding eligible credit 676¢. At adverse borrowed-liability requirement 900¢, isolated deficit224¢, even though independent pool-isolated has credit420¢ against 400¢. The latter is JPY 10×100 yen valued at USD/JPY bid 0.006, minus 30% haircut; explicitly ineligible USD cash contributes zero. Later missing/stale mark/FX and requirement make totals unknown, with known subset credit shown separately. With new EUR bid1 and JPY price80/bid0.005, pool-borrow credit660¢ meets its narrow 540¢ requirement but M2200 recall review remains withheld; isolated JPY pool credit280¢, own shortfall120¢, cannot be offset by pool-borrow surplus. At partial borrow fee coverage, posted USD claim and liability are unknown, even while EUR credit160¢ observed. Final isolated pool partial coverage withholds total despite known subset315¢. No actual asset, account, market, FX transaction, real margin, execution, credentials or paid dependency.

Run:

    python -I -B scripts/audit_paper_collateral_haircut.py run --fixture scripts/fixtures/paper_collateral_haircut.json --expected-fixture-sha256 83245a9dcd51d3cf3b7bed98529d6834dacc0e8b3a5af59cd0a0592f33bc3029 --borrow-source scripts/fixtures/paper_borrow_evidence.json --expected-borrow-source-sha256 44e2d42e5b9bb9de09ad408d10d30658a960351b72191661af94cfd44357385d --out collateral.haircut.receipt.json

Use verify with same source pins and --receipt/--expected-receipt-sha256. All allocation, marks, FX and haircuts fictional; declared asset uniqueness is a fixture assertion, not authenticated custody provenance.
