# Financial audit B11 — classified corporate cash distributions and stated cost basis

Q013: price return, total return, cash payment and cost basis are
distinct. This extends the existing generated
[dividend distribution and deduction review](paper_dividend_distribution_guide.md)
with opt-in fixture/receipt v2; the legacy v1 remains byte-for-byte
reproducible. No actual tax law, basis adjustment, investor eligibility,
market data, portfolio return reconstruction or real cash transfer.

The new fictional action records a separately supplied ex-date,
record date and scheduled payable date. The ex-date is not assumed
to precede record/pay in all markets or special distributions.
Eligibility still comes only from the supplied record-unit claim.
An independently observed classification claim explicitly names
regular cash income, special cash income, return of capital, or
unclassified, in entitlement currency. Missing, partial or conflicting
classification stays unknown; the payment amount does not establish
its classification.

A separately observed stated basis record carries before, reduction,
after amounts in the entitlement currency. Only after a matched
distribution and known declared classification, with a basis source
clock strictly after the payment and no earlier than classification,
can the report reconcile the arithmetic. Before minus reduction must
equal after; reduction may not exceed supplied gross entitlement, and
an income-only classification may not be used to reduce basis within
this narrow generated profile. No automatic inference from gross
dividend, price adjustment, withholding or FX. A return of capital
greater than the stated reduction leaves an unallocated stated
capital-distribution amount, never a calculated tax liability or
taxable gain. No cross-action basis pooling or actual lot ledger.

Generated witness: the USD gross 1,000 minor units, net 840, has
separately declared return-of-capital classification, 600 stated
basis before, 600 stated reduction, zero after, 400 unallocated.
Before the explicit basis statement, basis is withheld. The EUR
distribution with JPY payout has separately supplied special-income
classification and 5,000 unchanged source-currency basis; explicitly
supplied ex-date after scheduled pay has no inferred trading or
eligibility significance. Both original payout outcomes remain
reconciled independently from basis; refund claims stay separate.

Run the existing generated local CLI:

    python scripts/audit_paper_dividend_distribution.py run --fixture scripts/fixtures/paper_distribution_classification.json --expected-fixture-sha256 d170f6d607fef722be4be173b8c921a5219d8c5fc6bfe950c67623cbdedf8c6d --out NEW_PRIVATE_RECEIPT.json

Two fresh exact receipts, 25,778 bytes, SHA-256
560561493862673d9a4eb9d920ec40dea39b24ef625d93a2738e09a266b5038c.
Original v1 reproduced the existing exact SHA-256
b00a5f48a28e92c2d2c0de8ee368694c716acd7b0a4fb5c7e019afa23e0d6e7e.
Seventeen focused tests passed, including classification clock/scope,
unknown basis, amount mismatch, unchanged earlier observed prefix and
legacy gross/net/refund evidence.

This is a tested generated classification and statement reconciliation
lane; actual special distributions, return-of-capital source terms,
issuer/security identity, legal/tax/basis treatment, precise market
ex-dates and true total-return adjustment provenance are outstanding.
No raw records, actual holdings or restricted historical outcomes
have been added. No legal or investment advice.
