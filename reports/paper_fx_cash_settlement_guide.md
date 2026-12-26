# Generated supplied FX cash two-leg settlement review (M2497–2504)

Existing multicurrency FX code selects rates for valuation only; isolated collateral review explicitly performs no FX conversion; M2160 trade settlement is USD only. This separate narrow review models fictional supplied oriented quote, explicit conversion obligation and independently observed source-debit/destination-credit cash claims. It never executes currency exchange, emits an order, accesses a real account, infers payment-versus-payment assurance, or calculates FX value/risk or buying power.

| Milestone | Acceptance / value |
|---|---|
| M2497 | Strict bounded canonical generated quote/obligation/leg schema with explicit USD/EUR minor digits2, JPY0, independently pinned source fixture and distinct observation/source clocks. |
| M2498 | Conversion obligation must reference exact oriented quote observed strictly before its source time and before explicit expiry. Wrong direction, missing/stale/conflicting quote unknown, no inverse path or latest-quote substitute. |
| M2499 | Exact rational source-major × destination-major/source-major × destination-minor scale; supplied destination principal must equal exact integer local minor units, fractional rounding forbidden. Separate explicit source fee, not inferred. |
| M2500 | Source debit and destination credit independently supplied, exact currency/sign/amount, source/observation after obligation; quoted or agreed obligation never changes cash. No automatic settlement, local negative-cash guard, no cross-currency funding. |
| M2501 | Explicit failed leg zero transfer; later exact supplied settlement recovers, one-sided cases tracked both directions with observed (not risk exposure) duration; no inferred timing or settlement guarantee. |
| M2502 | Exact per-currency opening + observed signed transfer = settled and settled − gross pending debit + gross pending credit = contractual, separate currencies, explicit source fees charged only on observed source leg; no cross-currency sum or netting. |
| M2503 | Duplicate idempotence, conflicting quote/claim quarantine, unsupported amount/currency/time and partial coverage withhold conditional cash ledger; only observed prefixes and no later evidence leakage. Aggregate bounded receipt with exclusive output and exact verification. |
| M2504 | Twelve hand/adversarial tests for exact USD/EUR/JPY conversion, quote expiry/orientation/fractional minor, both one-sided settlement directions, failed/late recovery, wrong currency/amount, insufficient source-local cash, conflict/future/tampering; exact repeated witness. |

Generated example opening balances USD20,000¢, EUR5,000¢, JPY1,000¥. Fictional observed USD100.00→JPY15,000 at explicit rate150 and quoted source-fee25¢; EUR25.00→USD27.50 at rate11/10 and source-fee5 EUR cents. Quote/obligation-only review leaves all cash unchanged, gross separate payables USD10,025¢ and EUR2,505¢ and receivables JPY15,000¥ and USD2,750¢. First USD debit observed reduces USD to9,975¢, JPY still1,000; then opposite-direction USD credit observed gives USD12,725¢ while EUR source debit pending. Failed EUR source leg zero transfer and delayed JPY credit outside a review gap keep incomplete scope null. Explicit later JPY receipt gives16,000¥, explicit EUR recovery gives2,495 cents; exact duplicate not double debited. Local final generated ledger USD12,725¢, EUR2,495¢, JPY16,000¥, no pending gross legs. Never add balances across currencies or infer actual funding, PvP, settlement timing or available cash.

Run:

    python -I -B scripts/audit_paper_fx_cash_settlement.py run --fixture scripts/fixtures/paper_fx_cash_settlement.json --expected-fixture-sha256 2a56fe4eb3470d9083392d7bd2598e15bae5db49294d02c09d10fcbf754585a2 --out fx.cash.settlement.receipt.json

Verify with same source pin using verify and --receipt/--expected-receipt-sha256 instead of --out. No actual FX, accounts, orders, credentials, money, network or paid services.
