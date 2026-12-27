# Financial audit B16-Dot — fictional linear perpetual economics

Audit Q087, Q090–Q092, Q095. This is a separate **generated research-only**
fixed-position model, not an execution engine, an actual venue's margin
calculation, legal eligibility, observed account statement or investment advice.
No new market data, external account, trade, fees or funds were used.

## Financial model

The contract has signed integral units N, base units per contract q,
entry mark P0 and current mark P, all in explicitly declared quote-token
units. Signed base exposure H=Nq. The model separates mark, index and last;
it does not infer a trade price or derive funding from price premium.
For each declared discrete funding interval i, supplied reference mark Mi
and interval rate fi give fictional cash flow -H Mi fi. Positive funding
debits a long and credits a short. Reconcile that value with a separately
supplied settlement cash claim; no credit before the observed settlement.
The caller-declared complete schedule is not independently proved.

Quote cash C = opening cash + reconciled funding; unrealized quote P&L
H(P-P0). Translate each at the explicitly supplied contemporaneous USD-per-
quote snapshot X. Unlike a fixed $1 peg, X can vary. Extra collateral has
separately declared units, USD marks, and haircuts; quote cash cannot also
be included as extra collateral. Fair equity is C X + H(P-P0) X + sum A_j.
Positive cash and additional asset values receive their respective stipulated
haircuts for eligible equity, without shrinking liabilities or negative P&L.
Stipulated maintenance = abs(H) P X * m. Report the eligible-equity surplus
or shortfall; never derive a venue liquidation price or submit an order.

Future arrivals, duplicated or undeclared funding events, invalid units and
syntax are rejected. Missing/incomplete funding, unreconciled cash or stale
marks withhold the complete economic result. Each scenario shocks the
conditional mark, USD-per-quote value and extra collateral values separately;
there are no forecasted funding cashflows or inferred trades. This is a static
snapshot stress, not an intervening margin-path/forced-liquidation simulation.

Real-world conventions vary; see the official documentation for the
[funding-rate sign](https://help.coinbase.com/en/international-exchange/funding/what-is-the-funding-rate),
[explicit linear position formula](https://help.coinbase.com/en/derivatives/us-perpetual-futures-overview),
and [difference between accrual and cash settlement](https://help.coinbase.com/en/coinbase/derivatives/global-derivatives-funding).
The fictional discrete-settlement profile does not reproduce those products or
their current margin arrangements.

## Local example (no market access)

From the repository root:

    python scripts/audit_crypto_perpetual_economics.py --input scripts/fixtures/crypto_perpetual_economics.synthetic.json

The fixture represents two fictional contracts with half a base unit each,
entry 1,000 quote units, current mark 950, index 960, last 945, USD conversion
0.98, opening quote cash 200, and separate collateral USD 100 with 25% haircut.
Funding claims -1 and +1.9 quote units reconcile: net +0.9. Current cash USD
196.882, P&L USD -49, fair equity USD 247.882, eligible equity USD 213.0379,
stipulated margin USD 93.10, surplus USD 119.9379.

Under an explicitly hypothetical joint 20% mark fall, 10% additional quote
depeg and 50% collateral price fall, eligible equity USD -5.84589 and modeled
requirement USD 67.032 yield a conditional shortfall USD 72.87789. This is
neither an actual account loss nor an executable or calibrated liquidation
prediction. A depeg-only scenario and mark-up scenario are separate.

Two actual CLI outputs matched 6,462 bytes (including final LF),
SHA-256 `96bd9638f60b887c2cb00843580373cef577f04ece1e0a3e3d628c28b9ffead5`.
Independent exact fractional calculations reconciled current equity and
the joint shortfall; a reversed short fixture reversed funding/P&L signs;
missing schedule, stale quote-denomination mark and discrepant settlement
withheld current and scenario results; a future observation was rejected.
Ruff passed. No new test files or full test batch were added.

## Remaining boundaries

Q090 and Q091 have scoped implementation in a fictional linear model;
actual exchange-specific convention, time-varying quantity and fees remain.
Q087, Q092, Q095 remain partial: no real stablecoin identity, historical
depeg observations, venue margin tiers, collateral rules, order/fill data,
market calibration or legal/rights clearance. No inverse/quanto contracts,
cross-margin, bankruptcy, venue solvency or actual portfolio authority.
