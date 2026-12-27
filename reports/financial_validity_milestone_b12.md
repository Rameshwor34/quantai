# Financial audit B12 — generated subscription rights and warrant outcomes

Q012: rights dilution and expiry cash flows cannot be represented by
closing prices alone. Extends the existing fictional local
[action-entitlement ledger](paper_action_entitlement_guide.md) with
opt-in fixture/receipt v3. Versions v1 (split/dividend) and v2
(mixed reorganization and unknown exit) retain exact historical
receipt semantics. No actual exercise, sale, warrant position,
account, order, wallet, credit or market connection is supported.

A generated right/warrant notice explicitly supplies record and
announcement/observation clocks, expiry, underlying security,
subscription security, exact rational rights per record unit,
whole shares per right and stipulated subscription cents per share.
The model calculates separate exact whole and fractional rights
positions from generated record holdings; it never allocates new
stock or spendable cash on the record date. Existing split fractions,
pending reorganizations and relevant untradeable unknown exits
withhold incompatible subsequent actions. Rights positions have
no inferred market price, NAV or contractual legal eligibility.

A distinct later observed resolution event supplies the exact
rights resolved, shares actually received in the fictional
claim, and explicit cash credit/debit. Bounded outcomes:

- exercise of whole rights before expiry: exact whole subscription
  shares and stipulated subscription debit must match, and existing
  generated cash must fund the entire debit; otherwise withhold.
  An observed settlement claim is not an exercise instruction.
- sale of whole rights before expiry: explicit received cash only,
  no stock allocation, cost or inferred executable quote.
- lapse at/after expiry: explicit whole and/or exact fractional
  disposition, zero credit, debit and shares. Merely passing expiry
  does not make an unobserved right worthless or resolved.
- fractional cash disposition: exact linked fraction and explicit
  supplied cash, never infer a price; no shares or debit.

Duplicate event redelivery is idempotent; conflicts, excessive
dispositions, invalid clocks/terms, overlapping ambiguous actions
and insufficient cash withhold the conditional full ledger. Rights
conservation reconciles opening entitlement, resolved amounts and
remaining rights. Cash credits and debits are separated and net cash
must exactly reconcile to the opening snapshot. No multiple currency
netting or actual market settlement model.

Generated hand oracle: five ALPHA units with a 1:2 record entitlement
produce 2 whole subscription rights plus 1/2 fractional right.
An observed exercise of one whole right receives one fictional
SUBSCRIPTION security for a 500-cent debit; a separate whole-right
sale claims 70 cents received. The fractional right remains unresolved
even at expiry until a separately observed lapse. Opening 49,031
cents, net -430 cents, final 48,601 cents, with ALPHA five, BETA ten,
SUBSCRIPTION one. No actual security ownership is proven. Alternate
fractional cash disposition and insufficient-cash warrant exercise
tested separately.

Run the unchanged local entitlement CLI using the new fictional fixture:

    python scripts/audit_paper_action_entitlement.py run --fixture scripts/fixtures/paper_subscription_rights.json --expected-fixture-sha256 18ceb440b407237921f0da856aad9de4bea22f74b20f537601d645168cfcad73 --fee-source scripts/fixtures/paper_tiered_fee_parity.json --expected-fee-source-sha256 54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51 --out NEW_PRIVATE_RECEIPT.json

Fresh exact v3 receipts: 9,656 bytes, SHA-256
2bcb28ddcb537d00ba123928e96ced275d1e1408533a1a490c21da028f832d17.
v1 exact receipt still
61645eff91a957dc63e7de7dc6d468d74443d6d9ea15175fe8a5d40da0f38323;
v2 exact receipt still
7b778114e2cf3e06d6095e2aecfceffb7e3537471ab895450f6b938b4779e2eb.
49 focused tests passed, including prior action, conversion,
settlement and downstream valuation.

This is an exact bounded generated entitlement/resolution profile.
Actual issuer rights/warrant terms, pay-in and distributions,
market prices, restrictions, expiration/adjustment terms,
independent security identity and tax/rights review remain
unverified. No real actions or historical evidence are changed.
