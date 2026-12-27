# Financial audit B22 — configurable fictional stated-basis tax-lot scenarios

Q199 asks for optional configurable tax-lot scenarios because realized
gains and differing tax treatments can change a rebalance. This
model-only lane is a separate, explicit overlay on B19's exact
integer-lot and cash reconstruction. It uses no actual jurisdiction,
statute, personal tax advice, tax certification, or tax filing. The
prior generated stock-lot reconciliation and B11 declared adjusted
basis arithmetic are distinct evidence lanes: they deliberately do
not infer tax treatment. No historical result or actual trading is
modified by this overlay.

## Paired input and evidence contract

The caller supplies the exact B19 frozen fictional case bytes and a
separate tax scenario document pinning their SHA-256, the identical
opening-state receipt, decision instant and base currency. Require
complete explicitly fictional stated-adjusted-basis inventory.
Each distinct lot includes instrument, whole units, caller-stated
nonnegative adjusted total basis in minor units, prior acquisition
time, the observation time of the basis claim and a separate receipt
identifier. Acquisition strictly precedes decision; basis observation
must follow or equal acquisition and be available by decision.
Every instrument's lot units sum exactly to the native B19 opening
positions, including odd units. Without complete matching declared
inventory or the source byte pin, the input is rejected rather than
inventing basis or an assumed taxable gain. A receipt does not
authenticate the truth of the stated basis; corporate-action and
actual account evidence remain external.

The candidate set starts with an explicit HOLD vector. Additional
candidate buy/sell lot counts are stipulated in the same opening
case, not actual recommended fills. Reuse B19's admission rules and
independent integer ledger, including directions, minimum trade sizes,
caps, turnover, free-cash floors, non-reusable unsettlement and
post-cost NAV. Candidates outside the admitted lot envelope are
rejected; pre-tax cash or mandate infeasible candidates are disclosed
with their native violations, but do not enter the tax overlay.
In particular, this does not search a larger universe of trades
that might become feasible only after a hypothetical tax change.

## Fixed sale quantity, exact stated basis and tax assumptions

Compare oldest acquisition first (tie by stable lot ID), highest
stated per-unit basis first (tie by stable ID), and a complete
integer allocation search where the finite combination count fits
the explicit bound of up to 2,048 allocations. For each instrument,
enumerate only quantities summing to the native candidate's exact
sale units, preserving odd units and not overselling a lot; take
the bounded Cartesian product across instruments because separate
holding-bucket gains/losses can depend on choices in several
instruments. Bound the search without enumerating an unbounded prefix.
If the complete product is above the caller's bound, withhold
allocation count, minimum tax and exhaustive witness; the two
separately named heuristics remain. Otherwise evaluate every
allocation; minimize exact unrounded nonnegative model tax, using
stable lot-ID-order quantity tie-break only on exact equality.
Also expose the minimum-tax allocation among post-tax feasible
allocations when one exists. No assumption that either heuristic
is always optimal or that lowest tax is the ideal portfolio policy.

For a lot with U units and total stated adjusted basis B, consume
B × disposed units / U, retaining B minus consumed amount exactly.
Allocate the B19 sale principal less its sale fee/spread pro rata
across the selected lot units; realized model gain is this net
proceeds minus consumed basis. Check sum of disposed and remaining
basis equals original stated basis, net proceeds match the native
sale ledger, gain equals net proceeds minus disposed basis, and
remaining units plus modeled new buys equal native closing units.
New hypothetical buy basis is marked principal plus separately
modeled buy fee/spread under this declared convention, not
certified actual adjusted basis. Transaction costs reduce B19 NAV
once; their net-proceeds role here determines the model tax base,
not a second cost debit.

Each rate profile is explicitly observed before decision, with an
invented holding-days threshold and two nonnegative gain rates up to
100%, stated in annual-law-free basis points of gain (not annual
interest rates). Compute whole UTC calendar-date difference, not
a legal holding-period definition; exactly at the supplied threshold
is the stipulated long bucket. Either do not net losses, or net
positive gains and losses solely within each same holding bucket,
floored at zero. No cross-bucket netting, refund, carryforward,
wash-sale rule, tax lot election, special asset treatment, or
jurisdiction is inferred. Sum exact tax over the two buckets and
round the total nonnegative amount upward once to whole minor units;
do not round every disposed lot or rate term separately.

## Cash, target and economic comparison

Stipulate an immediate model debit from B19 post-cost free cash
only. No real tax payment or actual tax due date is inferred.
Post-tax NAV = B19 post-cost NAV − stipulated rounded debit.
Pending receivables remain pending; no sale cash reuse beyond the
B19 explicit choice. Recompute free-cash floor and asset cap/floor
against the resulting NAV, withhold modeled terminal projection
when a post-tax constraint is breached, and disclose conditional
cash deficit rather than inventing financing. Recompute relative
weights and exact half-L1 target distance. The optional B19
dollar-deviation tracking penalty applies to modeled transaction
cost plus the model tax debit in this separate comparison, not a
new optimization. Recompute each subsequent return scenario from
the same fixed closing units and smaller free cash, proving the
difference from the native pre-tax scenario is the debit times
the same free-cash gross-return factor. These terminal figures
reflect only the current fictional disposal debit, not future
taxes on hypothetical returns or liquidation.

For each profile, compare only reported feasible fixed candidate
and lot alternatives by lower modeled tax, larger worst stipulated
terminal NAV, and lower target half-L1 where a target exists.
Report nondominance in this finite observed set with ties; neither
a global tax-aware efficient frontier nor a universal best
portfolio or actual trade recommendation. An exhaustive minimum
tax witness is only for the fixed candidate quantities.

## Reproducible fictional witness

```sh
PYTHONPATH=src python scripts/audit_tax_lot_scenarios.py --rebalance-case scripts/fixtures/lot_rebalance_synthetic.json --tax-scenarios scripts/fixtures/financial_tax_lot_synthetic.json --format markdown
```

The pinned B19 case has starting equity 1,900 minor units,
seven units of FICT_A, price 100, three units per trade lot, free
cash 1,000 and pending receivable 200, and does not reuse sales.
The overlay declares four old units with total adjusted basis 40
and three newer units with total adjusted basis 330. For the
same sell-three/buy-two vector: 300 gross proceeds less 2 sale
cost = 298; buy cost including fees/spread is 505. Pre-tax NAV
1,893 and free cash 493, pending 500.

Under the expressly invented 10% and 30% gain-rate scenario,
oldest-first consumes basis 30, realizing modeled gain 268;
rounded model tax 27, post-tax NAV 1,866, free cash 466.
Highest-stated-basis-first consumes basis 330, modeled loss 32,
no refund and zero model tax; post-tax NAV 1,893, free cash 493.
There are exactly four feasible whole-unit lot allocations for
the sale; exhaustive minimum modeled tax is zero. Sell-six
retains one opening unit, has two feasible lot allocations;
oldest-first tax 36 versus highest-basis-first 27. Under the
separate invented same-bucket 20% rate case, selecting three of
each class for sell-six gives model gain 236 and rounded tax 48
when losses offset within that bucket, versus 54 without offset.
No claim that any of these rates or offsets apply anywhere.

Independent hostile/sensitivity witnesses include unequal rate
ordering where neither greedy heuristic gives minimum fictional
tax (three choices with taxes 9, 18 and exact minimum 3), two
instruments whose complete product contains 12 allocations
(withhold with bound 11), exact fractional stated basis
allocation, non-reusable unsettled funds, modeled cash deficit
and after-tax weight cap/target checks. A separate same-opening
synthetic comparison shows a one-minor pre-tax advantage against
HOLD becoming a 26-minor disadvantage under one invented tax
choice; the other lot selection preserves the one-minor
advantage. This is an arithmetic illustration, not a strategy
result.

Final generated local output reproduced identical bytes:
- canonical receipt `bb7fe19e104b6c0bcc0082e78a8ba57067468b729271feaad01c512b6a3f9c26`
- JSON bytes SHA-256 `54d9faa26f1fb90cf45dfb9127e08d5ba07a171bc7a65a8feead2cba702f47f8`

191 distinct focused checks passed: 189 combined tests across the new tax lane, native B19 lot rebalance, B21 financing, B20 issuer concentration, generated stock-lot and lot-ledger bridge, distribution/basis evidence and all six leakage files, plus two new exact target/zero-basis checks. All 41 final focused tests reran successfully, including both local CLI output formats and byte-repeat receipt. Scoped Ruff passed.

Q199 scoped implementation verified for a fictional, one-decision
same-currency fixed-candidate and bounded whole-unit lot search.
Actual jurisdiction, rates, tax source records, required investor
classification, holding periods, adjusted basis and corporate
actions, settlement, lawful elections and real after-tax account
validation remain entirely external. No raw or actual account
data is added; only the generated overlay and implementation are
published. LF checkout policy binds its exact existing B19 case
without changing those fixture bytes.
