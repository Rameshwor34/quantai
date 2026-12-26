# Generated supplied short/borrow evidence review (M2193–2200)

Native paper engine is deliberately long-only and existing multicurrency valuation explicitly excludes borrowing/shorts. This distinct generated supplied-claim review does not add short matching, an order engine, real stock lending, broker margin, trade recommendation or actual funding. All short/cover/locate/return records are fictional independent claims in a pinned fixture, never emitted by the module.

| Milestone | Acceptance / relevance |
|---|---|
| M2193 | Strict bounded generated source fixture with explicit distinct claim identities, source and observation clocks, coverage, arbitrary fictional posted collateral threshold. No unsupported fields or real accounts. |
| M2194 | Separate locate issuance, unconsumed expiry and explicit borrowed units. Borrow requires prior observed unexpired locate and exact available quantity; locate is never itself borrowing or short position. |
| M2195 | Supplied short/cover/return claims require strictly prior observed loan and exact loan capacity; independently conserve borrowed − returned = short outstanding + unused borrowed and short supplied − cover supplied = short outstanding. |
| M2196 | Explicit delayed recall affects only current as-of review, no inferred buy-in, repayment or retroactive change; recall quantities denote the fixture's outstanding requested return, reduced only by explicit return. Further supplied shorts on recalled loan withheld. |
| M2197 | Separate free cash, fixed posted collateral and restricted gross short proceeds; covers/fees use declared free cash, no assumed collateral netting or short proceeds release, explicit borrow fee only. Exact cash conservation, no borrow-rate estimation or automatic accrual. |
| M2198 | Prior-only fresh ask mark yields exact fictional short liability proxy and ceil arbitrary posted collateral threshold; stale/unsupported/partial scope withhold, adverse mark or recall blocks review even when other conditions pass. No actual margin or available cash formula. |
| M2199 | Redacted bounded deterministic local receipt, independent file pin and exact verification; conditional cash ledger withheld for ambiguous/incomplete claim/fee evidence, no equity/NAV claim. |
| M2200 | Twelve targeted hand/adversarial tests: expired locate, overborrow/short, overreturn, delayed recall, wrong/future source, partial fee, conflicting redelivery, stale/high mark, receipt tamper; two exact independent receipts. |

Generated witness: 6 located units, 4 explicitly borrowed, 3 supplied outstanding short units, 1 unused. Fictional posted collateral 500¢, ask liability 300¢, threshold 450¢ initially; adverse ask 200¢ yields 600¢ liability and 900¢ threshold, withholds. Delayed recall 4 appears only at observed review; stale quote yields null liability, no automatic cover/return. Explicit cover2 and return3 leave borrowed1, short1, recall1; fresh liability120¢ and threshold180¢ do not clear recall. Final explicit cover1 and return1 leave loan/short/recall zero; 2 unconsumed locate units expired, not borrowed. A late explicit 7¢ borrow-fee debit is counted once, and partial expected fee scope previously withheld conditional cash. Fictional final free 9,148¢, posted500¢, restricted300¢ = 9,948¢ total cash, not equity/NAV or buying power. Restricted proceeds not released even after return because no release policy is supported. Opening total cash 10,000 + short gross300 − cover gross340 − supplied claim fees5 − explicit borrow fee7 = 9,948¢. All generated only and not supported by actual native matching engine.

Run:

    python -I -B scripts/audit_paper_borrow_evidence.py run --fixture scripts/fixtures/paper_borrow_evidence.json --expected-fixture-sha256 44e2d42e5b9bb9de09ad408d10d30658a960351b72191661af94cfd44357385d --out borrow.evidence.receipt.json

Verify same independently pinned source with verify and --receipt/--expected-receipt-sha256. No real venue, credentials, orders, actual money, lending or external network.
