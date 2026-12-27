# Financial validity audit B8 — value-weighted missing-held-outcome bounds

Q001 (missing members) and Q004 (excluded-name sensitivity). Q002
delisting exits and Q003 action reconstruction still require actual
issuer/action/settlement evidence. This complements the pre-existing
equal-count cohort bounds; it does **not** relax the strict backtest's
missing-held-return rejection or rerun history.

For a single period use explicit unlevered long-equity opening NAV
weights, not target weights, end-period weights or weights recomputed
from surviving prices. Include opening free cash and require the
same-currency observed/stipulated cash return for positive cash.
All nonnegative opening weights must sum exactly to one. In setup
where equity limited-liability total returns are bounded below by
-100%, let K be the sum of known weight × return contributions
(including cash) and M be the total **opening NAV weight** of
unpriced held equity outcomes. Then the gross return lies at least
K - M, and has no finite unconditional upper bound for M>0.
With a separately stipulated finite upper cap c for every missing
outcome, the conditional upper sensitivity is K + Mc. If M=0,
the outcome is the identified K. This is a value-weighted, full
denominator diagnostic rather than a renormalized surviving subset.

Illustrative opening allocation: 40% holding earns +5%, 50% missing
held outcome, 10% cash earns +0.1%. The known contribution is 2.01%
of the full opening NAV; lower bound -47.99%. No finite upper bound;
if the explicitly stipulated cap for the missing holding is +20%,
the corresponding conditional upper is +12.01%. A zero-weight missing
asset contributes no uncertainty. These figures are fictional.
They are **not** delisting recoveries, a proposed trading allocation,
or historical factor/strategy performance.

The explicit local diagnostic entry point is:

    python scripts/bound_missing_held_equity.py --input PRIVATE_INPUT.json

Exact schema: financial-missing-held-v1, data_scope synthetic or
locally_authorized_research, period_start and period_end explicit UTC
instants, currency, weight_basis opening_nav_held_weights,
position_weights and observed_returns (same explicit order; null
return means unknown), cash_weight and cash_return, missing_upper_caps,
opening_weights_receipt_sha256, returns_receipt_sha256,
rights_receipt_sha256. Source commitments may be null for synthetic
fixtures only. Fraction strings or numbers, bounded to at most 18 decimal
places, are admitted and accumulated with high-precision Decimal.
The tool refuses negative weights, mass mismatch, below-minus-one
equity return, an implicit positive-cash return, and target-weight
basis. Declared source commitments do not independently certify
rights, opening holdings, clock or source correctness.

Sixteen focused tests passed, including prior equal-count and
cohort transition checks, hand-oracle weighted bounds, full and
missing support, cash, rejection and local CLI. No raw real security
prices or positions were admitted or exported. No actual opening
position ledger or rights-cleared recovery data was present in the
inspected laptop evidence; we do not substitute historical strategy
target weights or annual SPY filenames. Q001 and Q004 actual
exposures/issuer recovery are still unknown. These are independent
single-period gross bounds, not after-cost performance; do not
compound them across endogenous rebalance paths.
