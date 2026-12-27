# Financial validity audit — Phase A, milestone A2

This is a continuation of [A1](financial_validity_milestone_a1.md). Scope: historical arithmetic and local research only. No new datasets, real profitability, calibration, customer, deployment, or trading claim.

## Risk and reward conventions (Q166, Q168–Q170, Q175)

The strict financial replay now reports the signed inverse-ECDF historical loss quantile and fractional-mass expected shortfall using the same estimator already used by the portfolio forecast lane (the unchanged kernel is now shared). Legacy headline VaR/CVaR and old artifacts retain their old values. `tail_alpha` explicitly selects confidence (default .95). Loss magnitude is separately clamped at zero for displays that need nonnegative risk; the signed values remain available. The finite tail mass `(1-alpha) * n` is shown. These are descriptive empirical estimates, not calibrated forecasts or worst-case bounds.

**Audit's hand-computed example:** ten returns, with losses of 10% and 4%, remaining returns zero or positive. At 85% confidence the worst tail contains 1.5 observations: `(0.10 + 0.5*0.04)/1.5 = 0.08`. Signed VaR is 4%, signed ES is 8%. An all-gain sample can have negative signed loss quantiles; only the separate magnitude is zero.

The target downside metric specifies `downside_target_return` (default zero simple period return). It reports the all-period root-mean-square of `min(r-target,0)`, the conditional RMS among below-target periods, below-target count, and a conventional annualized target Sortino with the all-period denominator. With `[-2%,1%,3%,2%]` at target zero, the all-period RMS is 1% while conditional RMS is 2%. A missing downside sample does not create an infinite ratio; return `null` for unsupported ratios. Positive, negative and flat period counts, positive fraction, mean period return and payoff ratio identify magnitude as well as frequency. These are **period** outcomes, not trade-level win rates. Payoff ratio is undefined without both gains and losses.

HAC metrics are optional: supply `regular_periods: true` and an explicit integer `hac_lag` in `1..n-2`. The declared equal-observation-interval assumption is not inferred from irregular timestamps. Newey-West long-run variance uses the repository's existing Bartlett kernel, with its numerical floor kept out of reported ratios. Conventional sample-volatility/Sharpe and HAC annual volatility/raw and excess Sharpe are labeled separately. For lag 1, independent calculation uses `gamma0 + gamma1` (two-sided weighted covariance with weight 1/2). This is diagnostic annualization, not a significance test or proof of stationarity. No HAC claim is made for the irregular A1 example by default.

The local CLI from A1 accepts these four optional fields. It validates strict JSON including duplicate field rejection; omitted data remain omitted, never imputed. For example add `"tail_alpha": 0.85, "downside_target_return": 0.0` to the existing synthetic input, or request HAC only for genuinely comparable sampling periods. The report contains aggregate definitions, support, and estimates, not raw data rows.

## Verification

Hand-derived fractional-tail, signed-gain, target-denominator, payoff and lag-one HAC checks were added to the strict path. The original portfolio forecast and conservative missing-tail/nested-tail estimators were regression tested after extracting the shared kernel. Focused finance/legacy/risk suite: **45 passed** on Linux CPU; a separate overlapping engine and ladder check: **36 passed**. These test counts are scoped algebraic and integration evidence only. No full real portfolio forecast, cross-market estimator comparison, buyer readiness or commercial clearance follows from them.

## Next gates

Q201–Q220 still require independent tail support, cluster/dependence and stress work. Actual benchmark rights, event and publication chronology, corporate actions, cash-flow accounting, dated financing and an untouched study are still open. Keep the existing historical findings distinct from this synthetic consistency work.
