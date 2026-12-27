# Financial audit Q272–Q280 — hypothetical lifecycle project economics

Independent local research-only lane supplementing the existing
mine/economic.py daily aging and upfront capex ledger,
economic_risk.py synthetic reward scenarios and liquidity_runway.py
pathwise reserve accounting. Those prior lanes explicitly exclude
financing, replacement/resale, cash settlement delay or actual
market behavior; this lane connects those omitted economics
under *supplied fictional assumptions*. The registered H4 real
difficulty signal remains unsupported. No price/difficulty model
was fitted, no real observations acquired, no operational mining,
exchange/pool/account, purchase, trade, investment/funding advice,
cryptocurrency ownership or deployment.

    python scripts/audit_mine_lifecycle_economics.py --input scripts/fixtures/mine_lifecycle_scenario.json

The fixture uses anonymous fictional equipment capacities, abstract
reward units, invented block ranges, rates, dates and cash. It does not
represent actual Bitcoin subsidy/block-height rules, hardware, prices,
difficulty, profitability or legally permitted activity.

## Variable reward scenarios, block timing and payout receipts

Two supplied, matched-calendar price/difficulty paths include a
discontinuous price change and different difficulty multipliers,
separate fee amounts per block and differing hypothetical subsidy
change dates. They are named stress scenarios with **no probability
weights**: no lognormal process assumed, no distribution fit,
no predictive use, no decision-time availability claim. Each
stipulated integer block interval is contiguous. Calculate count
at each supplied effective-height subsidy boundary and count-weighted
average subsidy for that day's range. This illustrates a height-based
change without assigning a fixed real calendar halving date or
manufacturing exact time-weighted rewards from block counts.

The stipulated expected abstract reward blocks equal active modeled
capacity-days times the caller-provided generic productivity
parameter divided by the supplied difficulty multiplier. This is
not an operational hash calculation or calibrated mining reward
forecast. Separate subsidy and transaction-fee earned units,
pool-style stipulated fraction, and payout-variance multiplier.
The latter may be zero or differ from one, is not a probability
and is not fitted. Each modeled accrual has explicit days-to-payout,
not same-day cash by assumption. At supplied settlement date,
conditional USD cash scenario = settled units x that day's
stipulated unit price x (1 - declared conversion haircut).
No actual fiat/crypto transaction or custodial payment. Pending
units remain unpaid beyond horizon, no cash credit, no complete
liquidation NPV. Reconcile all accrued, settled, and pending
reward units independently.

## Facility and capital cash economics

Each declared modeled day provides availability, curtailment fraction
of available hours, active cooling/auxiliary multiplier, power tariff,
stipulated billing peak, fixed and maintenance expenses, other cash
costs and an explicitly stipulated curtailment credit. Active time =
24 * availability * (1 - curtailment). Idle time = 24 - active.
Active facility kWh = rated active kW * active hours, cooling
kWh = active kWh * cooling fraction, idle kWh =
standby kW * idle hours. A credit is not inferred from kWh reductions
or market eligibility; only declared cash is included and requires
some available-but-curtailed time. No energy dispatch optimization.

Demand-charge billing uses independently stipulated daily facility
peak. Validate peak at least modeled mean daily kW; daily means
do not identify actual metered demand. Complete supplied billing
windows partition the entire horizon; charge explicit rate times
maximum declared peak plus fixed billing charge at cycle close.
No tariff, metering interval, tax or site contract inference.

Dated replacement retires an old fictional equipment asset at
expressly stipulated proceeds and buys a new fictional asset at
stipulated capex; never assume resale equals book value. Straight-
line noncash depreciation on cost minus residual over explicit
useful-life days, capped at residual. Depreciation accrues each
calendar service day including idle day, is not cash or tax.
Retired sale minus disposed book and terminal sale minus disposed
book shown separately; no inferred depreciation market value,
tax shield or purchase recommendation.

## Debt, NPV, cash runway, and financing boundaries

Opening equity cash is only reserve. Initial loan draw is a
financing inflow, never project revenue. Operating payments/capex
and expressly supplied retired-sale proceeds occur at each day
open. Reward payments, curtailment credit, bill and terminal sale
occur at close. Loan interest = opening outstanding principal x
stipulated annual simple APR /365 and principal repayment separately
at each close. Expose outstanding debt and each billing window's
conditional cash operations before debt / debt service ratio;
no loan covenant, debt approval or accounting guarantee.
Discount open project cash at i/365 and close project cash at
(i+1)/365 using explicit effective annual discount. Project
settled NPV excludes financing; financed cash-flow NPV adds
initial loan draw and subtracts separately discounted debt
service. Opening reserve never counted as project income.
Complete project liquidation NPV withheld when pending payouts
or unsold equipment remain; complete financed version also
requires zero debt. Cash-flow-to-date is distinguishable from
full project economics.

Expose first negative cash stage/day, minimum open/close cash and
additional reserve that would avoid this **given entire supplied
path**. This is a retrospective arithmetic sensitivity, not a
forward-known reserve recommendation or evidence of actually
continuing after insolvency. The modeled ledger continues after
a shortfall to demonstrate consequences. Two paths have no
probability or financial-significance estimate. This module stays
isolated from investor/portfolio products; no market relevance,
user demand, actual mining or funding readiness is inferred.

## Actual CLI and independent arithmetic

Two actual local CLI runs returned byte-identical 33,069 bytes,
SHA-256 cf2269603f787d3612b0acb8d5a857d416732ea3177699f9a4f1e0fbf568513b
on the local runtime. Independent closed-form/path arithmetic:

- Fictional six-day activity [24,9,24,6,24,18] hours and total
  facility energy [52.8,25.5,52.8,12.6,39.6,30.3] kWh. Complete
  peak billing charges 9 and 8 model USD, from observed-in-fixture
  peak 4 and 3.5 kW x2 +1. Incomplete billing coverage,
  impossible peak below mean and noncontiguous block ranges reject.
- Reference subsidy range straddles the invented height 25 on day 3:
  5 blocks on either side yield average 6 reward units/block.
  Stress path straddles it on day 5: 5 blocks at 8 and 3 at 4
  yield 6.5. No actual date/height prediction.
- Accruals day 1 1.62 and day 2 0.81 units settle day 2 in the
  reference, total 2.43, then cash 2.43*20*0.98 = 47.628.
  Day 3 accrued units settle day 5; stress has 0.99 units
  pending beyond horizon. No same-day revenue assumption.
- Equipment 100 cost, 10 residual, four-day life: daily
  depreciation 22.5 for three days, disposal book 32.5 versus
  stipulated proceeds 40 (gain 7.5). Replacement 80 cost,
  10 residual, five-day life, three days x14 depreciation:
  terminal book 38 versus stipulated sale 30 (loss 8). No
  cash depreciation credit.
- Reference project open cash flows [-106.28,-6.55,-12.56,
  -44.26,-6.94,-5.545]; close [0,49.628,-9,5.7628,12.348,
  66.9236]. Stipulated 10% discount gives settled/complete
  project NPV -56.5609548183 model USD. Financed NPV
  -56.7824223421 with initial loan 60, interest [0.06,0.06,
  0.06,0.04,0.04,0.04], principal repay 20 and 40.
  Closing cash 23.2274 model USD, debt zero, but first open
  liquidity shortfall day 4 and minimum -10.4192, so final
  cash alone hides a path liquidity breach.
- Stress settled project NPV -132.7242869196, ending cash
  -53.0314225, 0.99 units still pending; complete NPV withheld.
  Reference/stress cash difference is conditional, no forecast.
  Raising opening reserve by 70 shifted minimum cash by 70
  without changing project NPV; removing debt left project
  NPV invariant and financed NPV equaled project NPV. Cash,
  book and reward-unit reconciliation residuals under 1e-10.
- Ruff passed on two new Python files, independent arithmetic
  only; no test suite addition/rerun. No actual data acquired.

## Register boundary

Q272: preserve unsupported real H4; no new registered evaluation.
Q273/Q274: partial conditional alternative jump/difficulty paths
without fit or probability (actual authorized re-fit/new holdout
still needed). Q275/Q276: separate variable fee/reward and explicit
height-straddling subsidy scenario logic; observed fee distributions,
Bitcoin height/timing rules and source clocks unverified. Q277:
scoped facility-cost, variable-uptime, curtailment and demand
scenario; actual metering/tariff contracts absent. Q278: scoped
lifecycle replacement, disposal, depreciation, residual, discounted
project/financing/cash runway scenario; actual capex, resale,
funding, taxes and contract evidence absent. Q279: scoped explicit
payout multiplier, settlement delay and conversion cash vs
receivables; no pool method/data, realized crypto or probabilities.
Q280: isolated finance research path, not a market-demand or
competitive advantage claim; defer actual commercialization absent
independent customer evidence.
