# Paired forecast accuracy and economic value (C3)

Q125, Q127, Q129, Q130, Q132, Q134 and Q140 are distinct questions:
a high cross-sectional rank correlation does not establish an achievable
profit; exposure, decision support, abstentions, costs and risk matter.
This offline profile joins those concepts under one explicitly bounded
hypothetical policy. It does not supersede the existing
[synthetic rank reliability](../src/quantai/validate/rank_reliability.py),
[selective abstention](../src/quantai/validate/selective_abstention.py),
[conditional forecast ability](../src/quantai/validate/conditional_forecast_ability.py)
or the main portfolio/financial audit. No model trained; no real holdout
opened, market data downloaded or market forecast issued. No trade,
brokerage, customer, paid service or live deployment.

## CLI and exact data contract

    python -B scripts/evaluate_financial_forecast_economic.py --input scripts/fixtures/financial_forecast_economic_generated.json --input-sha256 b7d01450b670baa56c96398378252976e11796b7e3c2630ac8d259aefd87beff

The file is a five-session **fictional** scenario with four invented
securities, expressly not observed prices. It uses calendar labels that
are future relative to the implementation date, as generated clocks only.
Real local declared mode requires an independently retained exact input
pin together with declared source rights, outcome-access authorization,
frozen design and calendar pins. These are **declarations**, not authenticated
permission. Independently establish exact source terms, rights, as-known
data vintages, session calendar and genuine out-of-sample release before
using a local research input. A real-local review cutoff cannot be in
the future. No network or remote data paths. Keep output private and
separately review rights before any disclosure.

This profile requires one currency (USD), one session per decision window,
unique sequential declared session IDs and nonoverlapping entry/exit clocks.
Each session has an explicit decision, entry, exit and as-of outcome
cutoff support. Each asset row has unique local ID, issue-time eligibility,
information clock, factor loadings, ADV dollars, half spread and short
borrow rate in bp/session, paired model forecasts (expected next-session
total return in bp, confidence score in bp and issue timestamp), total
return, separate price return and label-availability clock. Forecasts and
liquidity/exposures must be known at decision. Outcomes and optional factor
returns can only be admitted after target exit and no later than the stated
review cutoff. Missing labels withhold both total return and exit mark.
The declared complete universe and session indices are **not audited market
membership or an authentic exchange calendar**. Long or overlapping
holding horizons, multicurrency cash ledgers and corporate-action timing
require a different profile.

## Three separated forecast estimands

* On exact common eligible issued/observed rows, compute same-date
  Spearman rank IC (average ties; constant ranks undefined), MAE in bp and
  sign agreement including exact-zero signs. Report mean over defined dates,
  paired candidate-minus-baseline differences only where both date metrics
  exist and separate support counts. Do not pool asset rows as independent
  dates. Lower MAE is better; positive rank/sign differences favor the
  candidate descriptively.
* Repeat conditioned on both forecasts crossing the frozen confidence
  threshold. Confidence is a generic supplied score, not necessarily a
  calibrated probability. Do not infer calibration or unconditional
  quality from this intersection. Show per-arm accepted and issued counts,
  missing labels, all eligible denominator and coverage.
* On each arm's issue-time eligible scored and factor-supported cross
  section, project scores onto an intercept plus declared factor loading
  columns. The residual is issue-time only; its rank diagnostic uses
  common observed rows and actual realized returns less the declared
  loadings times later-known realized factor returns. Quantize diagnostic
  residual ranks to 10 decimal bp places to avoid meaningless floating
  ties; constant/undefined ranks remain null, not zero. No outcome enters
  score projection. No factor residual MAE/sign is interpreted as a
  forecast magnitude or probability. Missing/rank-deficient exposures or
  factor outcomes withhold this diagnostic. It is descriptive incremental
  factor-conditioned ranking, not econometric alpha, causal attribution
  or an estimated factor risk premium.

## Locked hypothetical economic comparison

For each date and arm separately, accept only forecasts with issue-time
eligible status and frozen confidence threshold. For the dollar-neutral
policy demean the accepted scores. For the factor-neutral alternative
compute the least-squares score residual against intercept and exposure
matrix. Require identifiable full column rank and at least one residual
degree of freedom; ill-conditioning above 10^8 withholds. No realized
outcome affects score, entry weights or confidence. Normalize residual by
its L1 magnitude to the declared gross cap (at most 100% of fixed reference
capital). A single global shrink factor enforces each position cap and
predecision estimated ADV participation cap, preserving neutrality;
unidentified projection or missing economics on accepted rows withhold
rather than silently reweight. An all-abstain/no-differentiated-signal
portfolio has zero incremental exposure and payoff, not an unobserved
loss or a cash-funding guarantee. Long/short economic scenarios are not
real orders or authorization for shorting, borrowing or investing.

Each date is a **separate fixed reference capital round trip**, no compounding,
no carried positions or rebalancing across dates. For initial signed
notional weights w_i, gross payoff in bp = sum w_i × total_return_bp_i.
Use separate price-return marks to estimate closing absolute notional
weight as |w_i|(1 + price_return_bp_i/10000). The modeled fee and half-spread
cost apply to both the initial and closing absolute notionals. The modeled
impact proxy for each leg is stipulated coefficient (bp) times its absolute
reference notional weight times sqrt(leg_dollars/issue_ADV_dollars). Add
stipulated one-session short borrow on initial short notional. Actual
quotes, market impact, executions, exit liquidity, funds sourcing, taxes,
margin, liquidity of short borrow and trading legality are not inferred.
Gross total return includes the caller's declared distribution basis; this
is not a brokerage cash ledger. No cash funding return included. All
economics use the same fixed USD risk-budget denominator, not an account NAV
return or a realized account balance. Report gross/net modeled payoff,
net USD, fees, spread, impact, borrow, factor exposure, modeled factor
component and residual separately.

A held missing return or unknown price mark withholds the entire sleeve
payoff; the exit notional beyond stipulated issue ADV participation proxy
also withholds rather than assuming exit capacity. Such withholding may
depend on realized price/support and induce sample selection; output
`complete_cohort_net_gap_mean_bp` is null whenever a paired period is
withheld. For a narrower descriptive matched pair, retain the same dates
for both arm payoffs and explicitly show the withheld count. Do not silently
use available periods as the full cohort, and do not substitute best/worst
payoffs without externally justified bounds. A withholding event is an
evidence finding, not order cancellation or trade outcome.

Economic diagnostics over paired valid dates: mean net bp, sample
volatility (undefined if fewer than two dates), RMS negative part and
utility u(x) = x - lambda min(x,0)^2, where lambda is a fixed stipulated
penalty in inverse bp and x is net bp. This is one downside-sensitive
illustrative comparison, not a welfare estimate or objective optimized
on holdout. Report mean paired gap for net payoff and utility; all-abstain
valid dates contribute zero, not dropped. No annualization, Sharpe
performance, DSR/SPA, significance, confidence interval, actual investable
result or capacity assurance from this pilot. A frozen prospective program
with separate precision/dependence analysis and external rights/reviewer
gates is still needed.

## Generated witness, deliberately not evidence of real advantage

Session 0: score vectors [10,0,20,10] and [0,10,10,20]; one factor loading
[-1,-1,+1,+1]. Residuals [5,-5,5,-5] and [-5,5,-5,5] give weights
[+0.25,-0.25,+0.25,-0.25] and the opposite. Factor exposure zero up to
floating tolerance. Returns and marks [100,0,100,0] bp. Independent hand
arithmetic: model gross +50 bp, baseline -50 bp, two-sided fee 2.005 bp
and spread 4.010 bp, borrow 1 bp, stipulated impact zero. Net model
+42.985 bp ($429.85 on hypothetical $100,000 reference), baseline
-57.015 bp; gap 100 bp. These numbers are deliberately generated, not
market claims.

The actual CLI also evaluates:

- Session 1: candidate all-abstains and remains a zero-exposure valid
  payoff, baseline +42.985 bp; the abstain day is not deleted from
  economics.
- Session 2: missing held outcome withholds both factor-neutral payoffs.
- Session 3: singular exposure projection withholds both factor-neutral
  policies, while dollar-neutral can still be modeled.
- Session 4: missing issue ADV for an accepted candidate asset withholds
  the candidate instead of quietly changing exposures.
- Overall forecast accepted coverage candidate 16/20 (80%) vs baseline
  19/20 (95%); mean same-observed-support rank IC +0.4560 vs -0.3828 over
  five defined paired dates, raw MAE 44 vs 50 bp. Both-accepted rank
  gap +1.3901 on only four dates. Factor-residual rank gap +0.8802 over
  four defined paired dates; not compared as a return forecast.
- Factor-neutral paired economic support 2 of 5 dates; mean net gap
  +28.5075 bp and downside-utility gap +44.7611 bp on those **two**
  generated dates only. Full-cohort economic gap withheld. Dollar-neutral
  support 3 of 5, also full-cohort gap withheld.

Narrow independent arithmetic checked the first date, a hypothetical
nonzero impact coefficient (each entry/exit term separately recomputed),
exit-capacity proxy withholding after marking, and rejection of a forecast
issued after decision. No project-wide test run or large experiment.
Ruff passed in the isolated staging environment.

## Research and industry follow-through

Use one rights-cleared fixed cohort, frozen economic assumptions, baseline
and model forecasts produced genuinely before outcomes, objective(s)
specified before opening test labels, and independent outcome custody as
in C2. For candidate feature sets price-only vs price+fundamentals+macro,
supply decision-time matched forecast outputs without changing the
registered comparison family after seeing results. Only actual data
release/provenance can resolve Q121/Q123/Q126. Risk calibration,
probabilistic uncertainty/interval forecasts, regime generalization,
feature drift and external attribution remain separate research needs
(Q128/Q130/Q131/Q135-Q139). Scale/cap assumptions require actual
prospective liquidity evidence and finance review; do not market the
fixture or the conditional selected-date gap as economic benefit.
