# Financial audit B27 — temporary concession and persistent-response sensitivity

Q228 asks to distinguish temporary execution price concession from
persistent price response and compare impact forms rather than
using one universal coefficient. The existing aggregate
`CostModel` square-root participation cost and the conditional
displayed-depth audit are unchanged. This new generated-only
channel study conditionally fits separate coefficients on
explicit **fictional isolated response observations**, compares
both forms without selection on later outcomes, and separately
reconciles an identical stipulated whole-unit long-only path
under each model. No actual price response, quote, trade, order,
execution, market manipulation or investment recommendation.

## Conditional synthetic identification and clocks

Every source observation, including the exact no-action post-mid
counterfactual, is a deliberately generated value. In real data
that no-action mid is not directly observed and must not be
invented. Persistent response here is merely the modeled response
at one fixed finite observation horizon, not causally identified
permanent market impact. The fictional reference scale in minor
units and native ADV are fixed, separately declared, strictly
prior-observed with a receipt and bounded participation. No
future realized volume, inferred liquidity or universal
coefficient is inserted. The fixed scale and ADV prevent
time-varying slope artifacts from being confused with the
persistent state in the replay.

Each event is uniquely identified with source receipt, signed
whole quantity (q\), prior-known pre-mid (m\), observed
fictional execution (p\), explicit nonnegative half spread (s\),
declared no-action midpoint (m_0^{post}\), and observed fictional
post-response midpoint (m^{post}\). Require strictly prior
pre-mid observation, ordered nonoverlapping event/response
windows, the same fixed response horizon, and label observation
no earlier than response. For fit rows response observations must
be strictly before the fit freeze. Evaluation issues must begin at
or after the freeze with complete labels before report cutoff.
The exact ordered fit and evaluation ID rosters are separately
prespecified; do not silently drop unfavorable rows. These
stipulations create conditional arithmetic, not actual as-issued
or independent causality.

Define persistent signed shift (P=m^{post}-m_0^{post}\).
Assume half the isolated linear response enters the execution
price during the fictional fill. The temporary signed concession
after explicitly subtracting half spread is
`sign(q)*(p-m-P/2)-s`. Scale each by 10,000 divided by fixed
reference price to express bps. Signed participation is (q/ADV\).
No realized label is used in a later-date fit. Negative observed
channel residuals are retained; a coefficient may be zero at the
nonnegative fitting boundary rather than manually deleting
negative evidence.

Persistent candidate: signed linear through-origin fit of
normalized persistent shift to signed participation.
Temporary candidates: nonnegative through-origin fits of the
normalized concession to absolute participation and its square
root. Square root is rounded half-up to the nearest millionth
using deterministic rational arithmetic. Compute exact
nonnegative least squares slope
`max(0,sum(x*y)/sum(x*x))` with independently checked
normal-equation boundary equality/inequality. No intercept,
actual response identification, coefficient tuning or selection
on the later matched generated cohort. Report fit/later squared
loss, absolute loss, signed bias, zero comparators and every
fictional observation's response and fixed score residual.
These masks, assumptions and exact fitted coefficients do not
establish any real market's impact law.

## Exact fixed-path economic separation

The independent fixed model path uses explicit regular time
steps and ordered IDs, strictly prior observed stipulated external
reference mids, signed supplied quantities, spread and fee.
Opening fictional cash and nonnegative whole-unit inventory are
fixed. Same input quantities and fees are used under all seven
stated model profiles; no routing, order choice, optimization or
actual execution. Full-path comparison is withheld on infeasible
models; only identical completed prefixes are compared.

Let (M_t^0\) be the stipulated external mid and (I_{t-1}\)
the previous response state. Before an event, retain
(I^-_t=\rho I_{t-1}\). The signed incremental persistent
response (Delta I_t\) is the frozen nonnegative linear
coefficient times signed participation on the fixed reference
scale; the nonnegative temporary per-unit concession uses the
frozen chosen form. Pre-mid (M^-=M_t^0+I^-\), model fill
(p=M^-+\Delta I/2+\operatorname{sign}(q)(s+T)\),
post-mid (M^+=M^-+\Delta I\). Cash changes by (-qp-fee\),
inventory by (q\). Stop before applying a step with nonpositive
reference/impacted/execution price, negative cash or inventory,
or amounts beyond declared model scope. Do not create partial
fills or new quantities. A no-action step has no fee.

Reconcile signed shortfall relative to external mid:
`q * prior_state + q * own_persistent_response/2 +
abs(q) * temp + abs(q) * half_spread + fee`.
The prior response term can have either sign, while the
self-persistent concession and temporary/spread are nonnegative
under these stipulated forms. Separately mark remaining inventory:
prior NAV plus old-unit external reference movement and
decay/carryover movement equals pre-action NAV. After action,
the mark-bridge change is
`(prior_units + q/2) * incremental_response -
abs(q)*(temporary + half_spread) - fee`.
Impact-marked NAV and same cash at external reference mid differ
by ending units times ending response state. Exact rational
cash, quantities and every bridge are checked independently.
Fractional minor amounts are abstract modeled money, not actual
tick-constrained settlement. Keep the zero-impact comparator's
spread/fee identical, not a free-trade baseline.

Profiles: no impact; linear-temporary only; root-temporary only;
linear-persistent only; joint-linear; joint-root; joint-root with
one-half retained prior state per equal-duration step. Full
retention is a stipulated linear persistent model; half-carryover
is a separate sensitivity, **not fitted actual decay**. The
form distinction does not establish actual optimal execution or
price causation.

## Fixed generated witness

```sh
PYTHONPATH=src python scripts/audit_impact_channel_sensitivity.py --input scripts/fixtures/financial_impact_channel_synthetic.json --format markdown
```

Six explicit training events and four later events, fixed response
horizon one hour, synthetic reference scale 10,000 minor/major
unit and ADV 10,000 units; maximum admitted participating amount
25%. The fictional generator's persistent observations recover
slope 200 bp per unit signed participation. Temporary root
coefficient is 150 bp; alternative linear coefficient is exactly
27,000/49 bp. All are fitted on the same six prior generated
events only. Later persistent response squared loss is 2 bp²,
zero comparator 1,062 bp²; root temporary 3/4 bp² versus
linear 11,714,013/9,604 bp² and zero 12,213/4 bp². The
synthetic construction favors its own root form; do not infer a
real calibrated coefficient, preference or financial edge.

Fixed hypothetical quantities +100, 0, −100, +400, −400;
flat ending inventory. Each nonzero step has supplied spread and
fee, external marks move on the stipulated path. Zero-impact
same-friction ending NAV is 9,993,980 minor. Linear persistent
only has exactly the same terminal model cash: the fixed linear
permanent response cancels on a closed round trip, while
intermediate execution and mark NAV differ. Temporary root cost
adds 27,000 minor against zero impact, linear temporary
918,000/49 minor. Joint root same terminal difference −27,000;
half-carryover sensitivity −28,600. These exact cash differences
are conditional model arithmetic, not actual market costs.

Exact repeated generated output: canonical receipt
`ccf77d3ebcaacfb0a9156c02c4118e1889adccd0ee79320197b379b2350eb0d7`,
JSON byte SHA-256 `9d0e8c7ef3afe18383d4ed8a48654b956e15500065f66ea912f22f99a6c142b8`.
Prior fit response commitment
`05590fc271a5513cdda67e32fb954baf972bb6a26484aa102046949bae381b7c`.

112 distinct checks passed: 109 combined tests covering the new
channel study, B19 integer-lot ledger, financial execution audit,
existing cost metrics, execution study and multibar execution, and
all six leakage files; three additional exact flat-round-trip,
negative-concession and incomplete-prefix checks. All 32 focused
final tests passed including independent coefficient and residual
math, fixed path cash/mark conservation, held-label perturbation,
exact root rounding, nonpositive-price/cash/inventory withholding,
hostile clocks/rosters, exact receipt repetition and JSON/Markdown
CLI. Scoped Ruff passed.

Q228 remains partial: actual timestamped market and fill evidence,
valid independent/no-action or identified causal counterfactual,
rights, actual venue timing, liquidity/price response, decay
calibration and prospective out-of-sample economic validation
remain unestablished. Existing historical cost runs and the
production long-only cost model are unchanged. Only fictional
observations, code, tests and model aggregates are published.
