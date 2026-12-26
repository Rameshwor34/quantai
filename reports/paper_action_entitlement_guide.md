# Generated post-trade corporate-action entitlement audit (M2113–2120)

Existing data corporate-action audits compare provider price adjustments, not account entitlements; native paper/fee trace and executed-fill intake do not model corporate-action settlement, and multicurrency snapshot bridge excludes inferred actions. This separate generated review uses the M2080 independently rederived fixed-fill fee witness and an explicit assumed opening whole-unit/cash snapshot, then reviews separately observed action notices and explicit payment records. It is not actual equity ownership, settlement, corporate-action feed, real price history, cash-in-lieu market rate, or operational accounting.

| Milestone | Acceptance / value |
|---|---|
| M2113 | Strict bounded generated notice, payment and review schema with separately pinned opening fee source and expected receipt; opening assumptions must match earlier M2080 fixed-fill cash and unit holdings, explicitly not actual settlement. |
| M2114 | Exact independent observation, announcement, effective/record, scheduled-payment and paid clocks; only observations received by each review available, no future action applied. Late coverage remains explicitly partial. |
| M2115 | Exact rational split/reverse-split whole units and fractional entitlement conservation. No fractional rounding into cash or automatic inferred positions. Competing unresolved-fraction operations withheld. |
| M2116 | Explicit cash-in-lieu source event only after known split, exact fraction linkage and paid clock; amount supplied, never derive liquidation price. Missing or mismatched fractional settlement blocks the conditional ledger. |
| M2117 | Dividend entitlement from contemporaneous generated whole-unit record balance, not adjusted return. Separate pending/due state and explicitly received payment check; no automatic cash on scheduled date. |
| M2118 | Exact duplicate idempotence, conflicting identity quarantine, unsupported action, scope/payment mismatch, repeated payment and ambiguous same-time handling; conditional ledger withheld under incomplete action/payment coverage, unresolved fraction or due unpaid dividend. |
| M2119 | Exact explicit cash-credit conservation, immutable per-review prefix commitments, no post-action NAV/price inferred, redacted aggregate-only bounded receipt and exclusive deterministic output. |
| M2120 | Twelve targeted hand/adversarial tests for chronology, opening source mismatch, duplicate/conflict, missing/wrong fractional cash, unsupported/late actions, due unpaid and receipt tamper; identical repeated local witness. |

Generated example: opening cash 49,031¢, ALPHA 5, BETA 10 (explicit assumed opening, not actual settled trade). ALPHA 2:1 split yields 10; BETA 1:3 reverse split yields 3 whole plus exact 1/3 fractional right. First post-effective but pre-observation review withholds because notice coverage is partial; subsequent right unresolved, so no whole-unit/cash ledger. ALPHA dividend 3¢ × 10 record units = 30¢ receivable, not immediate cash. Supplied separate BETA 17¢ cash-in-lieu clears only exact 1/3 right; conditional cash becomes 49,048¢ and still excludes dividend. At scheduled dividend time before observation, due/pending retained, no payment inferred. Later explicit 30¢ payment arrives, exact duplicate not double-counted; final conditional generated cash 49,078¢, ALPHA 10/BETA 3. No adjusted prices or stale-mark NAV inferred; all review NAV null. No accounts, credentials, real orders, live execution, network or paid data.

Run:

    python -I -B scripts/audit_paper_action_entitlement.py run --fixture scripts/fixtures/paper_action_entitlement.json --expected-fixture-sha256 ab1e8aca6158b6483c018e6a16aab3c768246680f194f9605cc3d1a5d1933bf3 --fee-source scripts/fixtures/paper_tiered_fee_parity.json --expected-fee-source-sha256 54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51 --out action.entitlement.receipt.json

Use verify with the same pinned source inputs and --receipt/--expected-receipt-sha256 in place of --out. All event records and action terms are fictional local fixtures.
