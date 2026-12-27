# Financial audit B26 — separately governed fictional signed target grid

Q182 asks to preserve the long-only causal allocator and introduce
separately governed hypothetical exposure bounds if justified. The
B16 risk-budget lane uses long-only capital weights and signed
variance contributions; B21 values a fixed stipulated signed
opening book but does not construct a target. This new small exact
grid is a separate **fictional normalized-equity target** lane.
It supports a declared net-short, market-neutral or positive net
range and capped gross exposure, explicit hypothetical borrow/debt
eligibility and collateral/funding. It does not modify the existing
long-only allocator, execute a trade, infer actual borrow/cash
availability, recommend exposure or establish investment performance.

## Causal inputs and finite search envelope

The exact input is a generated, same USD-reference basis, normalized
positive opening equity of 10,000 abstract units (basis points,
not an actual account or recommended capital size), with distinct
fictional symbols, complete expected regular prior return periods
and exact integer simple total-return bps. Each prior row has
explicit start, end, strictly prior observed clock and declared
source receipt. Reject calendar gaps, missing names, non-numeric
or nonpositive wealth inputs, future/same-decision observations
and last-label staleness. No real market source or actual source
clock is implied.

A separate dated mandate is effective by, and observed strictly
before, the decision, with exact signed weight-grid step, gross
floor/cap, net range, per-name long/short caps, debt cap and an
explicit finite list of debt choices beginning at zero, free-cash
floor, and collateral eligibility/required ratio. A short's
admitted model ceiling is the smaller of the declared name
short cap and its explicitly available hypothetical borrowing
cap. Missing/unknown/unavailable, stale or not-strictly-prior
claims disable that short in the search; they do not assert zero
real stock-loan supply. Prior-admitted claims are retained with
source and observation clocks and separate receipt, not verified
broker terms. No borrow availability is silently defaulted.

Enumerate every weight vector on the declared signed grid and
every declared hypothetical debt choice, with a pre-counted upper
limit of 50,000 combinations. If the complete grid exceeds the
declared bound, report its count and withhold an optimized target
rather than sampling a prefix. If no feasible candidate remains,
report no feasible target without relaxing limits. Compare a
separate explicit reference and all-cash zero-debt comparator
under the same constraints; neither is a feasible comparator
merely because it has a risk number. Also report the long-only
subset of the **same** fictional mandate, which may be empty.
This is not the existing long-only optimizer's own separate
mandate and not a global continuous or scalable market solver.

## Funding and exact risk identities

For a signed risky bps vector (w), let (L=\sum_i\max(w_i,0)),
(S=\sum_i\max(-w_i,0)), and stipulated debt principal (D\).
Gross risk is (L+S), net (L-S); both normalized by positive
equity 10,000. All short proceeds (S) are a separate restricted
owned cash asset, never available for purchases or free liquidity.
Let (e) and (h) be the stipulated eligibility fractions of
restricted proceeds and posted cash, (m) the required collateral
ratio. Compute the least nonnegative integer normalized posted
cash (C) satisfying (eS+hC\ge mS), rounding upward when
needed, or withhold if positive gap and zero posted eligibility.
Free cash (F=10000+D-L-C) must meet its own floor; debt principal
is a separate liability, not risky net or portfolio return.
Reconcile (L+F+S+C-S-D=10000) exactly. No real financing,
transfers or buying power are inferred.

Compute sample covariance of the exact prior simple returns as a
rational Gram matrix. Integer-score enumeration uses this common
covariance, independently checked against the existing exact
discrete-frontier covariance helper; independently recompute
selected variance with its direct rational quadratic form.
The objective is **minimum prior sample-period variance** within
the full admitted grid. Equal-variance tie break is less debt,
then smaller gross, then canonical signed vector, not a carry
or return ranking. Report feasible count and variance range,
including which debt choices have feasible candidates. Check
signed component variance (w_i(Cw)_i) sums exactly to total;
relative shares may be negative or exceed one and are undefined
at zero variance. No clipping or fake protection at null risk.

Separately disclose the observed prior sample mean of the risky
vector and explicit model per-period deposit/restricted/collateral
rates versus debt/short-borrow expense. This is a stipulated
one-period carry sensitivity, not part of variance selection,
actual account rates, expected profit or guaranteed return.

## Independent base and post-selection stress

Construct a purely generated equivalent normalized opening book
with one abstract minor unit per signed weight-bp and hypothetical
clock/loan values, and call the existing B21 financing audit for
an independent base exposure, cash, collateral and ratio witness.
The model reference basis is not an actual security price or
capital level. No actual position, borrow, loan or transfer is
created. For each separately strictly prior-declared instantaneous
mark/haircut stress, call the same B21 book without altering
target quantities, without refitting or reoptimizing, with no
elapsed cash accrual. Independently verify equity equals opening
equity plus signed mark change. Report post-stress gross/net/debt,
positive equity, collateral gap and conditional cash-only
requirement against fixed opening-normalized free-cash floor,
not a broker call or an instruction to move money. The stress
diagnostic does not certify all future name, liquidity or mandate
constraints. Nonpositive shocked equity withholds ratios.

## Independent fictional witness

```sh
PYTHONPATH=src python scripts/audit_signed_target_grid.py --input scripts/fixtures/financial_signed_target_grid_synthetic.json --format markdown
```

Six dated generated daily return rows; three fictional names; step
2,500 bp; gross fixed 15,000 bp, net zero; no short support for
FICT_C. The complete 294 combinations have 8 feasible, four
each for normalized debt choices 2,500 and 5,000; zero feasible
with no debt, and zero long-only candidates under this exact
market-neutral gross mandate. No relaxed grid or short support.

The minimum-variance witness fixes FICT_A −7,500 and FICT_B
+7,500 bp. Both orientations have equal risk; the deterministic
tie chooses the former at less debt 2,500. Posted cash 3,750,
restricted proceeds 7,500, free cash 1,250. Required and eligible
collateral equal 11,250 under the fictional 150% requirement
and 100% eligibility fractions. Signed variance = 33.75 bp²,
rational `27/80000000` in return-fraction-squared units; signed
components +427.5 bp² and −393.75 bp², shares +38/3 and −35/3
summing to one. The maximum feasible sample variance is 5,165
bp². The chosen point's stipulated net carry is −3.75 bp per
period, compared with −2.25 bp for the reverse equal-risk
reference. This is deliberately not a model of maximum expected
net utility: the risk objective and deterministic tie are frozen.

The separate adverse instantaneous mark scenario shocks the short
+30%, long −20%: equity 6,250, gross 15,750, net −3,750 and
gross/equity 2.52, net/equity −0.60. Haircuts reduce eligible
collateral to 8,812.5 against required 14,625: gap 5,812.5,
model cash-only requirement 7,750 at stipulated eligibility 75%,
gap relative to 1,250 free cash 6,500 (7,500 preserving fixed
free floor). This explicitly **fails** the fictional gross, net
and collateral limits despite its base feasibility. Nothing is
automatically traded or posted. A more severe positive short
shock and negative long shock in an adverse test produces
negative equity and undefined risk/debt ratios.

Exact generated output repeated bytes:
- canonical receipt `55917cfe066933cd5b7ac18f32760b6beeb1c6ae984d9a15b7abdf82d256854e`
- JSON byte SHA-256 `f54b697d33ca9dd29b015c2404356d864c6be4e31ec1411e2920df6d6a37bdef`.

217 distinct checks passed (210 combined regressions across the new signed
grid, B21 financing, B16 risk budget, B19 lot and B14 benchmark mandate and
all six leakage files, plus seven independent additional fixed-grid checks).
All 43 final focused tests repeated, covering independent exhaustive exact
weighted-return enumeration on five generated books, borrow timing and
zero-haircut cases, no reuse of restricted funds, exact rounding, tie-break,
net-short and long-only subset, no-risk undefined shares, infeasible and
above-bound grids, exposure and carry identity, post-selection insolvency
and collateral stress, hostile clock/schema/support mutations and both
local CLI formats. Ruff passed. No existing long-only allocator changed.

Q182 remains partial: actual positions, authorized borrow/supply
and repricing, broker agreements/legal eligibility, executable
quotes, capital flows, realistic costs and settlement, dynamic
portfolio execution and independent prospective economic
validation remain unsupported. Q193 and Q214 gain complementary
target-to-valuation model checks, not real funding/margin evidence.
No actual money, assets, trades, accounts, returns, custody
or regulated action.
