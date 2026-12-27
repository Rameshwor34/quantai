# Signed financial factor stress, reverse stress and dated liquidity horizon

A private additive research lane advancing Q206, Q209–Q211 and Q218, with
signed exposure and dated concentration context for Q193/Q194. It does not
alter the existing exact fixed-basket currency/instrument overlay model
or benchmark-relative target optimizer. This is an **illustrative linear
marked-position scenario**, not held-account authentication, actual
liquidation, nonlinear derivative valuation or investment advice.

```powershell
python scripts/audit_financial_factor_stress.py --input scripts/fixtures/financial_factor_stress_synthetic.json
```

## Explicit private input semantics

The exact `financial-factor-stress-input-v1` JSON fixture demonstrates
the supported schema and all units. The caller supplies the base currency,
valuation cutoff (offset-aware), bounded mark age, signed marked base
value for each security, separate fixed base cash, issuer/sector/currency
classifications with effective and available timestamps, mark and
availability timestamps, and stipulated linear base-return-per-shock-unit
factor responses. All required marks must be complete, known by the
cutoff and fresh within the declared age; otherwise the entire stress
report is withheld. Classification correctness, fair value, FX marking,
eligibility, completeness, data rights and disclosures remain external
evidence requirements. Cash is a marked base amount, not automatically
spendable or available buying power. Negative marked values are short
exposures or liabilities for this valuation abstraction, not borrowed
positions authenticated or financed by QuantAI.

Factors have explicitly named units, finite lower/upper bounds containing
zero and positive scales for reverse-stress severity. Optional jointly
declared linear inequalities restrict plausible **combinations**, without
probability, empirical correlation or a regulatory scenario assertion.
Instrument linear return must not go below -100% within the admitted
scenario. The model is for a bounded *local linear approximation* and
does not value options, futures margin, FX nonlinearities or contracts.
If FX is included it belongs once in the stipulated base-currency factor
response. Currency attribution buckets partition marked position P&L,
not a second FX shock. No unlisted exposures or missing factor inputs
are silently imputed.

## Economic identities

For base-currency marked security value (v_i), (possibly signed),
fixed base cash (c), supplied linear response (b_{ij}) and shock
(x_j), NAV (N=c+\sum_i v_i>0); position stress P&L
(p_i=v_i b_i^T x); factor contribution
(p_j=\sum_i v_i b_{ij}x_j); aggregate P&L is the same sum through
both axes. Sector, issuer and denomination classifications each
partition position P&L separately; they are not additive across axes.
Cash remains fixed in the base currency. Report signed long, short,
net and gross marked exposure, all coherent scenario components and
signed loss divided by opening NAV. Leverage or portfolio borrowing
feasibility is not modeled.

Within the caller-declared box and joint linear inequalities, solve a
linear program for the maximum **modeled** loss (minimum factor P&L).
For reverse stress, explicitly declared loss limit (L>0) in opening-NAV
fractions, and positive scales (s_j), find a candidate minimizing
(\sum_j t_j/s_j) subject to (t_j\ge|x_j|) and stress loss
(-\sum_j E_j x_j/N\ge L), using the same joint polytope as named scenarios.
All solution bounds, coupling constraints, asset-return domain and
P&L reconciliation are checked independently with numerical tolerance.
Report infeasible breach only when the solved maximum is below limit;
report successful solver candidate, not an exact optimization certificate
or guarantee beyond the assumed linear domain. Scale choice defines
severity distance; it is not a shock probability, capital estimate or
recommended action. No calibration from prices is inferred.

The separate liquidity review uses the same signed opening marks, dated
daily dollar-ADV proxies expressed in base currency, stipulated
participation fraction (p>0), and explicit ADV observation/
availability time. Indicative per-position horizon is
(|v_i|/(p\times ADV_i)) in ADV volume-days, with a ceiling for
whole volume-days. Unknown, stale, future or zero ADV withholds that
active item's liquidity horizon. The overall parallel-completion proxy
is the maximum of per-position ceilings only when every active item is
supported; otherwise it is withheld and the unsupported marked notional
is visible. This deliberately does not model shared capacity, stressed
volume, restrictions, executable quotes, halts, borrow availability,
settlement, counterparty, inventory or order flow. An ADV day is not
necessarily an available trading or calendar day.

## Independent generated economics witness

Fixture: base cash 1,000; signed security values 6,000, 3,000 and -1,000;
marked opening NAV 9,000; gross securities 10,000 and net 8,000.
Aggregate signed dollar exposures per unit are 6,500 to market and
1,500 to rate proxy. At hypothetical market -0.10 and rate proxy +0.02,
factor P&L -650 +30 = -620; instrument P&L -540, -180, +100;
issuer A (two distinct securities, long/short) -440; issuer B -180.
No position or price is real. The factor bounds are market +/-0.30,
rate proxy +/-0.10 with -market-rate <= 0.35. Because market loss
coefficient exceeds the rate coefficient, worst conditional corner is
market -0.30 and rate -0.05, P&L -2,025 (not -2,100 if the coupling
were omitted). The 10% NAV loss threshold is -900. Normalized severity
scales market 0.10 and rate 0.05 imply market 650 loss per scale unit
vs rate 75, so the least-L1 threshold shock is market -900/6500
and zero rate, severity 1.3846153846. A 30% loss limit instead is not
attainable within the declared polytope.

At 10% of daily ADV, 6,000/1,000=6 volume-days and
3,000/400=7.5 (ceiling 8). The short 1,000 has unknown ADV, so its
days and the all-position parallel horizon are withheld (not 8).
One not-yet-known mark was denied. Actual staged CLI execution and
independent hand arithmetic matched these values; scoped Ruff passed.
No project-wide test batch, market data download or actual account work.

## Audit status proposal

- Q206 partial evidence gate: conservative indicative dated liquidity
  horizon with explicit missing exposure; executable/stressed capacity
  and shared constraints still absent.
- Q209/Q210 partial evidence gate: signed classification/factor/cash
  P&L and coherent named scenarios are available for a stipulated
  linear snapshot. Actual verified holdings, stress calibration,
  historical scenario mapping and nonlinear revaluation remain open.
- Q211 partial evidence gate: bounded LP for conditional minimum-severity
  reverse stress, not a calibrated systemic limit.
- Q218 partial evidence gate: explicitly coupled factor shocks, not an
  empirically estimated joint distribution or correlation structure.
- Q193/Q194 may already be implemented in the concurrent benchmark
  mandate lane; this gives a separate **valuation-only** signed exposure
  context, no portfolio construction, financing or current policy claim.
  Do not overwrite prior milestone status solely for this addition.

Actual user-owned or authorized data, independent domain review,
rights, scenario-scale justification, governance, execution and operational
readiness remain separate. No paid resources, live orders or deployment.
