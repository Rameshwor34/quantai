# Financial audit B31 — isolated counterparty loss and recovery timing

Q215 asks for scenario analysis of isolated venue loss/recovery timing.
The previous generated custody/transfer liquidity and financing lanes
do not combine a legally scoped closeout set, liability settlement and
delayed insolvency recoveries. This **fictional** fixed opening book
adds that conditional accounting distinction, plus Q214 cash timing
traceability. No actual venue, real entity linkage, legal opinion,
insolvency forecast, collateral posting, account action, trades, or
settlement. No calibrated default probability or recovery rate.

## Explicit legal-entity isolation and separate netting pools

Use one common declared currency and exact rational minor-unit amounts.
Strictly prior published/observed opening claim must declare complete
scope. Opening nominal equity = unrestricted local cash + every pool's
custody claim + positive derivative receivable - derivative payable.
Every pool has a distinct symbolic ID and declares one venue and legal
entity; a venue may not be silently mapped to inconsistent entities.
The fictional isolated default affects **all** pools whose explicit
legal entity matches, even at multiple venues. Other entities' gross
claims remain unchanged and are **not** assumed immediately accessible
cash. No assumed contagion of independent entities or cross-pool cash
fungibility. Within the defaulted entity compare a fixed gross separate
closeout and a stipulated eligible within-pool derivative netting mode.

For each affected pool, gross positive closeout claim = receivable,
gross full liability = payable. In the alternative, if the separate
fictional netting claim was known strictly before opening and says
netting allowed, positive closeout = max(receivable - payable, 0),
full liability due = max(payable - receivable, 0). If an explicit prior
claim states no netting, keep gross. Netting is never presumed across
different pools, legal entities, venue custody or collateral claims.
Check signed closeout identity independently. Unknown or late
netting support withholds the affected alternate mode rather than
assuming enforceability or replacing with the gross result. The gross
counterfactual remains independent of netting eligibility but is not
a claim of actual enforceability either.

## Conditional nominal recovery vs time-limited liquidity

All affected pools must supply separate fictional recovery fractions
in [0,1] and settlement times or explicit nulls for uncertainty.
Custody claim and positive closeout recovery are independent:
`conditional nominal pool value = custody * recovery_c +
positive_closeout * recovery_r - full_negative_closeout_liability`.
Liability is **not** reduced by recovery rates. The full negative
closeout has separately stipulated due time at or after default.
These times are scenario assumptions, not observed actual cash
or due-date guarantees. Nominal eventual equity is not fair value
and excludes discounting, costs, FX, legal costs, margin mechanics,
guarantee funds and outcome distributions. Incomplete recovery
fractions withhold full nominal equity/loss but, if netting supported,
provide exact algebraic min/max loss bounds for unknown fractions
between 0 and 1. No probability or point estimate is assigned.
Unknown netting means neither full result nor complete bounds.

For each checkpoint, compute cumulative hypothetical cash capacity
as opening free cash plus modeled recovery receipts by that instant
minus all due full closeout liabilities and independently stipulated
cash demands. Cash demands are a **separate timing stress**, not
a second deduction in the opening/terminal economic equity
calculation. Require checkpoints at default and every declared
cash event inside the fixed horizon, including liability due dates
and recovery dates; no skipped event can hide a cash shortage.
Test a conservative due-outflows-before-same-clock-receipts order,
report pre-receipt funding gap and post-receipt gap separately.
A booked/nominal recovery with an unknown settlement date is never
counted as available cash. Unknown amount or applicable unknown
date withholds full conditional cash balance; the known net cash
lower bound uses supported scheduled receipts only, and provides a
conservative upper bound on the funding gap if all liabilities are
known. Recoveries themselves are nonnegative; zero lower contribution
is **not** an asserted zero nominal recovery. If a later receipt
reduces the modeled cumulative gap, the earlier breach remains
visible; the diagnostic never invents an intervening loan, sale,
liquidation, transfer or payment. The earliest actual conditional
gap and earliest conservative upper-bound gap are retained separately.

## Exact generated hand witness

Opening free local cash 300. Pool A1: custody 1000, derivative
receivable 300/payable 200, prior fictional within-pool netting
allowed. A2 at a different venue but **same** legal entity:
custody 500, receivable 50/payable 70, no netting. B1 at an
independent entity: custody 900, receivable 100/payable 20;
no default in isolated A. Opening nominal equity 2860.

Isolated A: custody recoveries A1 40% on Jan 4, A2 60% on Jan 9;
positive closeout claims 50% on Jan 7. All hypothetical full
negative closeout liabilities due Jan 2 (default). Independent cash
demands 100 on Jan 3 and 250 on Jan 5. Gross mode A1 terminal
pool value 400+150-200=350, net alternative 400+50=450.
A2 stays 300+25-70=255 and B1 remains 980 in both. Nominal
terminal equity 1885 vs 1985, economic loss 975 vs 875. The latter
100 difference is strictly the effect of stipulated within-pool
derivative netting, not evidence of real legal rights. A2's
derivatives never net against A1, and B1's claims remain unusable
for immediate funding.

| Fictional checkpoint | Gross post-receipt net cash | Eligible netting post-receipt net cash |
|---|---:|---:|
| Jan 2 default | 30 | 230 |
| Jan 3 separate due demand | -70 | 130 |
| Jan 4 A1 custody recovery | 330 | 530 |
| Jan 5 separate due demand | 80 | 280 |
| Jan 7 closeout recovery | 255 | 355 |
| Jan 9 A2 custody recovery | 555 | 655 |

Gross first conditional cash shortfall 70 on Jan 3 even though
later nominal recoveries suffice; the event is not erased. No
gap under this eligible-netting assumption. An independent same-clock
test moves recovery and demand to default: post-receipt cash 330
but the pre-receipt gap is still 70.

Unresolved A: A1 custody amount/date unknown and A2 positive
closeout recovery has known 25 nominal amount but unknown date.
Full nominal loss/equity and cash path withheld. Gross conditional
nominal loss range 375–1375, eligible mode range 275–1275
(non-probabilistic bounds given only unknown fraction in [0,1]).
Gross conservative gap upper bound reaches 320 at Jan 5;
this is not an asserted funding deficit. Isolated B rather than
A affects only B1 and yields nominal loss 255 gross/240 eligible;
both modes show a Jan 5 gap despite later scheduled recoveries.
All outcomes remain in the report.

## Reproduction and residual gates

```sh
PYTHONPATH=src python scripts/audit_counterparty_recovery_review.py --input scripts/fixtures/financial_counterparty_recovery_generated.json
```

Input SHA-256 `6a1d9c6d54ef414d7307d730f02274723ee595237765da6bf3825ec1319907ce`;
canonical exact receipt `6ad84202ad7ac3f956903602750a3f46fc13520a384a20531d8db2e8d4f54b95`;
two byte-identical JSON outputs SHA-256
`61947f3c558f67a25317382a367ad1e9e45f78b08433c56956c5e0a8928421bc`.

191 distinct local focused and regression checks passed: 29 new
exact counterparty tests plus existing financing, generated lending,
collateral haircut, cross-venue, incident recovery, signed target and
cost/one-bar-delay tests. Scoped Ruff passed. Full remote CI requires
an open pull request; the preceding main/PR CI was green.

Q215 remains **partial evidence gate**. Actual legal entity/contract
netting and segregation, collateral location, independent account
records, real default events and claim priority, independently
observed recovery amounts/timing, wrong-way and correlated default
risk, actual free cash, legally enforceable obligations and liquidity
support remain external. This is not regulatory credit risk or
counterparty capital, no actual netting opinion, and no report of real
recoveries. The earlier venue/liquidity, derivative and funding lanes
and historical research remain unchanged.
