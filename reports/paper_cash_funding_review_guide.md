# Generated independent cash-outflow commitment review (M2273–2280)

The M2160 settlement boundary distinguishes settled cash and pending gross trade obligations but intentionally does not infer available cash or buying power. The M2240 collateral review concerns isolated pools and cannot be used as withdrawal cash. This separate generated supplied-claim audit models independent cash requests and explicit hold/release/reject/debit claims against exact M2160 as-of windows. It does not create any outflow, execute any transfer, approve a withdrawal, access an account or advise on actual financial actions.

| Milestone | Acceptance / value |
|---|---|
| M2273 | Strict canonical bounded generated outflow event tape, independently pinned M2160 settlement and predecessor source files/receipt, explicit source and observed clocks. |
| M2274 | Recompute M2160 from pinned fee/action/settlement source inputs; require exact same review identity/time. No stale reused cash snapshot. |
| M2275 | Track independent supplied request identities, exact amount-matched hold/release/reject/debit transitions and explicit strictly prior observation. No auto hold or transfer; invalid transitions quarantine. |
| M2276 | Duplicate exact claims idempotent, conflicting status or identity unknown; retain last known commitment instead of releasing or double-booking. Explicit cash debit only after previously observed exact hold. |
| M2277 | Exact request amount partition and cash conservation: source settled cash − observed generated debits − gross trade payables − active holds − fictional buffer. Pending receivables, incompatible action cash, collateral and FX not credited. |
| M2278 | Separate mechanical diagnostic from conditional generated residual; incomplete settlement or outflow scope and ambiguous claims withhold, holds persist. Distinguish arithmetic constraint status from pending failed/overdue settlement operational block. |
| M2279 | Aggregate-only bounded receipt, no raw request IDs, exclusive no-overwrite output and independent exact source recomputation; no actual available cash, buying power, payment or withdrawal authorization. |
| M2280 | Twelve targeted hand/adversarial tests: gross vs net, failed, partial scope, overheld, unknown, incorrect/duplicate debit, invalid transition, future clocks, source pin and receipt tampering. |

Generated witness: 50,000¢ source settled cash at trade close less pending gross payable2,518¢, explicit held commitment46,000¢ and arbitrary buffer1,000¢ =482¢ conditional arithmetic residual. The 600¢ unheld request exceeds by118¢; 1,549¢ receivable is never credited. After explicitly received BETA sale cash, 999¢ residual vs a separate unheld1,000¢ request (1¢ excess). Later supplied holds total47,000¢ with residual1,031¢ but failed/overdue settlement still blocks operational review. The delayed settlement observation gap yields null conditional residual with holds retained. Exact later explicit generated debit46,000¢ is counted once and reduces matching hold by same amount, preserving residual1,031¢. Final explicit release of remaining1,000¢ hold yields2,031¢ arithmetic residual, not an account balance or withdrawal authorization. No cash flow occurs just because a new request fits. No automatic conversion, funding, collateral offset, buying power, account or real money.

Run:

    python -I -B scripts/audit_paper_cash_funding_review.py run --fixture scripts/fixtures/paper_cash_funding_review.json --expected-fixture-sha256 a08d05cfb7d94455d988c6b7c482285c355d35ae6ebf10d4dad8f3a05d3f6cf7 --settlement-source scripts/fixtures/paper_settlement_boundary.json --expected-settlement-source-sha256 359703e06a0c432cdc479a0a5d523ffe10d6fdf7a809a9a5049d5b4ba9e1d8f6 --fee-source scripts/fixtures/paper_tiered_fee_parity.json --expected-fee-source-sha256 54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51 --action-source scripts/fixtures/paper_action_entitlement.json --expected-action-source-sha256 ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3 --out cash.funding.receipt.json

Verify using same pinned inputs and verify instead of run, --receipt and --expected-receipt-sha256 instead of --out. All claims and buffer fictional; source constraints are local review assumptions, not actual financial advice.
