# Financial horizon-risk audit: matched multi-period loss models

This offline financial research workflow advances Q201–Q205, Q212–Q213
and Q216. It reuses the existing historical loss-tail estimator,
zero-mean Gaussian EWMA model, coverage/identification diagnostics,
conditional FZ0 score and drawdown episode kernel. It does not change
the earlier one-period forecast, allocation or historical results.

## Local entry point

```powershell
python scripts/audit_financial_horizon.py --input scripts/fixtures/financial_horizon_risk_synthetic.json
```

Supply an exact `financial-horizon-risk-input-v1` object. The committed
example is **fictional**: dates are illustrative, returns stipulated, and
not exchange data. The caller must supply complete chronological
offset-aware observation labels, an exact preceding initial valuation
time and exact held-out start label, cash-flow-free net simple returns
in one declared base currency, unique horizon sizes with fixed preceding
train-block counts, and alpha/decay. There is no hidden data retrieval.
Missing/nonfinite returns, duplicates and nonpositive wealth paths are
rejected rather than zero-filled, dropped or silently annualized. The
caller is responsible for establishing source rights, correct NAV,
clock semantics, costs and calendar completeness. A "locally_authorized_research"
declaration is not rights or source certification. Report JSON can
contain sensitive financial results and the private source declaration;
do not externally share without review.

## Financial definitions and timing

- For h consecutive return observations, the realized loss is
  `1 - product(1+r_i)`. No square-root-of-time daily VaR extrapolation
  or assumption that calendar days equal observations.
- The primary schedule partitions evaluation into disjoint h-blocks
  beginning at the explicit evaluation-start observation. The trailing
  incomplete block is not fabricated. An overlapping sensitivity evaluates
  all possible start residues independently; each origin trains on the
  preceding fixed count of **non-overlapping** h-blocks, ending before the
  target's first return. Overlapping targets share realized returns; even
  the disjoint schedule can be serially dependent. Neither is proof of
  statistical independence, calibrated confidence or prospective skill.
- Each model uses identical ordered loss labels within each cohort.
  Report candidate, admitted and withheld training-window counts, actual
  open-to-close elapsed day range, signed VaR and fractional ES ranges,
  strict and weak hits/ties, expected exceedance count, transitions and
  longest strict run, pinball and ES identification residual. A warning
  is set if fewer than five nominal observations contribute to the
  historical tail or fewer than five evaluation hits are expected; this
  is a descriptive warning, not a sample-size adequacy proof.
- Historical and EWMA normal models are fixed, not selected on results.
  Report conditional joint FZ0 only when all ES values are strictly
  positive; otherwise withhold the cohort score without dropping rows.
  Compare same-support scores descriptively. Report prior block
  mean squared return vs exponentially weighted second-moment forecasts,
  and absolute/RMS errors against squared realized return, a noisy proxy
  rather than observed latent volatility. Neither model implies actual
  market profitability; Gaussian EWMA is a specified distributional
  approximation, not a guarantee of bounded support.
- Optional named hypothetical horizon-total returns are compared with
  the maximum signed loss of pre-evaluation disjoint blocks at the same
  anchor. These are user-stipulated stress values without probability,
  position attribution or a loss guarantee.
- Drawdown episodes use the full supplied validated positive
  cash-flow-free NAV path. Existing episode kernel is reused; elapsed
  peak-to-trough and trough-to-recovery/end dates and observations are
  reported explicitly. Unrecovered episodes are right-censored, never
  called recovered. This is separate from the forecast evaluation schedule.

## Independent fictional arithmetic witness

The 14-observation fixture reserves the first six as pre-evaluation.
Primary support h=1,2,3 is 8,4,2 complete forecast blocks; overlapping
support is 8,7,6 blocks respectively. For h=2, three preceding block
returns are -0.064, +0.029 and +0.0506. At alpha .75 the first
historical signed VaR and ES both equal .064 (worst 0.75 of one
observation); the first target loss is +.01 from (1-.10)(1+.10)=.99.
Largest primary h=2 realized loss is .0708. A fictional -25% two-period
shock exceeds all pre-evaluation h=2 historical block losses; no
likelihood is assigned. The fixture has two drawdown episodes: first
peak-to-trough six calendar days and peak-to-recovery eight; second
remains open at the final observation. All tail-support warnings remain
on; they are deliberately tiny illustrative samples.

The staged public CLI was run against the current main package imports
with the new module staged separately. Independent Decimal
compounding and inverse CDF/fractional mass calculations plus the
standard-library normal CDF calculation reconciled the first
historical/EWMA forecast for every h and both evaluation schedules.
Matched blocks, max/min loss, expected-hit support, censored episode
and scenario relationship were checked directly. One malformed missing
return was refused; an impossible 60-observation window withheld its
metrics. Scoped Ruff passed; no mass test campaign was started.

## Residual limits (do not mark external gates closed)

Q201 now has a transparent stress-only outside-sample-support comparison,
not a full tail model. Q202 support counts and warning exist, not a
dependence-calibrated interval. Q203 descriptive clustering and run
counts are integrated; no general forecast dependence test is claimed.
Q204 integrates FZ0 and ES identification on fixed same-support
walk-forward horizons, but real as-issued evaluation is absent.
Q205 compares historical and EWMA second moments, not GARCH or verified
conditional volatility. Q212 reports dated duration and censoring for
a supplied complete NAV path. Q213 implements compounded overlapping
and disjoint horizon loss cohorts; real clock/coverage and costs remain
caller-dependent. Q216 reports model disagreement and same-support
scores, but no model-ensemble risk guarantee. A separate authorized
real net-return stream, prespecified unseen evaluation, source rights,
independent investor mandate validation, market liquidity and model
governance remain open. No trading, credentials or deployment.
