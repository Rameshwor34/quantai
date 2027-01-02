# Q136 — prior-only interpretation of the actual frozen reference models

Q136 asks for local/global sensitivity with uncertainty and an economic hypothesis rather than unstable, causal-sounding post-hoc attribution. This additive interpretation deliberately examines the **already reviewed, largely negative** [B39 prior-only ridge models](financial_reference_era_stability_review.md) on the exact same pinned private Treasury/H.10 reference histories. It does not train a new predictive candidate, choose a favorable era or feature, alter the original B39 result, revisit the project's older holdout or claim market performance, causal effects, trading utility, or genuine issue-time feature availability. Original B39 receipt must reproduce exactly before any interpretation. No source or full private model output has been published.

Design commitment `90c4b3e058da1e210437e7c139252a0d33f76b8c98ceb6ab0c69587f134d9805` computed before first actual B40 evaluation. This design is retrospective on already examined data, not historical preregistration.

## Local prediction accounting

For the B39 fixed scale (10bp 2Y and 10Y nominal yield movement; 100bp H.10 index change), freeze the exact prior-only fitted intercept/center and coefficient vector for each held era and both existing arms (expanding prior; immediately previous era only). For scaled feature x, prior center c, prior response mean m and fitted coefficient b, the exact reference-index change prediction is

```text
f(x) = m + sum_j b_j (x_j-c_j)
group_rate_contribution = b_2y (x_2y-c_2y) + b_10y (x_10y-c_10y)
group_dollar_contribution = b_dollar (x_dollar-c_dollar)
```

The feature-only explanation requires the held label strictly after all fitted target labels. Fraction arithmetic verifies both per-feature and grouped reconstruction against B39 prediction for every row; it can explain the algebra even outside empirical support, which is not grounds to trust an extrapolation. Grouped contribution is an additive model-dependent decomposition relative to its fitted prior center, not SHAP, causal effect, unique economic attribution or portfolio impact. The private report includes per-era slopes, all-held mean absolute grouped contribution and the first chronologically common-supported example (no cherry-pick). It does not output individual predictions by default.

Economic hypothesis only: different maturities' nominal yields may jointly reflect changing policy/rate and risk expectations, and prior broad-dollar movements may carry momentum/reversal or common macro effects. The two rate features are linked rather than assumed independent. There are no foreign short rate spreads, carry costs, actual state variables, verified synchronized release clocks or a causal identification design. Magnitude/sign and regime instability in a largely negative forecast do not establish an economic mechanism or actionable signal.

## Prior-only empirical conditional analogues and extrapolation gate

Use fixed feature coordinates and exact integer squared distances (equivalent to B39's scaled-unit space). Two prespecified blocks:

- replace the two rate changes **together** from a single earlier date, leaving current dollar feature unchanged;
- replace dollar change, conditioning on the pair of rate changes together.

For any held query, require its original coordinates all inside prior coordinate ranges, and at least one full-vector prior point within radius 0.5 fixed scaled units (squared distance ≤ 0.25). Outside-range and within-box-but-no-nearby-vector are distinct refusals. For each group, match prior rows on the **complement** coordinates only: up to 16 nearest prior distinct issue dates within that same radius, earliest date breaks exact distance ties, at least eight required. Retain equal weighting and all qualifying selected donors, never pick an outcome, prediction or favorable score. A replacement keeps the complement fixed and substitutes the whole group from one actual donor; its distance to that donor is the complement distance and is checked exactly. This prevents arbitrary independent rate combinations but is not proof of a true data manifold, conditional distribution or future plausibility. Even a nearby donor may be structurally inappropriate.

All selection and local prediction calculation use feature-only inputs, independent of held target labels. The outcome is used **after** common support is selected for descriptive paired loss change only. For each held era calculate every arm/group support and refusal count. For comparison require the intersection of support across **both arms and both groups**; report conditional global summaries only with at least 30 common observations, and do not use support-restricted performance to overwrite the full B39 study. Global summaries are mean signed and mean absolute donor prediction changes, mean within-issue donor prediction-range width, original mean squared error on that same support, and mean paired MSE change under replacement. Positive paired MSE change means worse squared prediction error on that conditional cohort, not guaranteed economic value. All summaries keep denominator and label support.

Uncertainty: within-issue donor min/max prediction range and average range width describe the fixed local analogue set. Deterministic **leave-one-calendar-quarter-out** min/max sensitivity of average signed prediction change and paired MSE change requires at least four represented quarters. These are pointwise sensitivity ranges with named support, not confidence intervals, sampling probabilities, structural uncertainty or coverage guarantees. Correlated dates, repeated donors, overlapping economic exposures and retrospective selection remain material. No refitting, target-informed support, significance or causal claim.

## Actual private evaluation and independently reproduced support

The previously pinned B39 body `1c5e905274ff68bc8fd1bc57bac8349740eb7d49e7826dd6a7af4eac25d8c269` was rederived exactly. Two read-only in-memory evaluations of B40 on the same source captures in the owner's Windows project produced exact private body commitment `b551d9e4694c7b45f928457eb230e33a00c908d064fd9d9e24efe87747feee82`. Used reviewed native loader function definitions and the same B39 source pins, no laptop writes, dependency installation, account access or raw data transfer. Independent centered NumPy fit/coordinate distance, exact integer support decisions and float donor scores reconciled **4,976 support decisions, 256 numeric summary checks and eight first-local examples** (abs tol 1e-8, rel tol 1e-9); no source-derived coefficient, score, contribution, donor value or prediction disclosed publicly.

The first 450 complete B39 issues were fit only, not evaluated as held observations. Aggregate support (no private values):

| Held era | Held issues | Common supported | Common withheld |
|---|---:|---:|---:|
| 2011–2015 | 440 | 437 | 3 |
| 2016–2019 | 352 | 347 | 5 |
| 2020–2021 | 181 | 173 | 8 |
| 2022–2024 | 271 | 179 | 92 |
| Total | 1244 | 1136 | 108 |

The common intersection is substantially thinner in the last era; 92 of its 271 held issues were withheld rather than explaining all queries with prior support that does not exist. This is an observed support limitation, not evidence of a finance regime classifier. All actual source-derived numeric outcomes, unfavorable results, model decomposition and conditional scenarios remain in the full private receipt. No public raw data, private metric values or individual observations were transferred; public source-rights/actual-use boundaries remain.

## Local replay

```text
python -I -B scripts/audit_reference_model_interpretation.py --source-dir <existing-pinned-local-source-directory>
```

Default stdout contains only support counts/design/receipt commitments. Opt-in `--write-private-receipt` creates a new local file for actual coefficients, sensitivity values and the reproducible first-local explanation; the writer refuses overwrite. `--verify-private-receipt` with separate `--expected-receipt-sha256` compares exact bytes on compatible runtime. Do not publish the private result or use it as personalized financial advice.

Q136 remains **partial**: now exact local and grouped conditional global explanation on an actual prior-only frozen model with off-manifold/support and scenario uncertainty gates, independent arithmetic and negative context. Actual as-issued feature store and model provenance for production use, conditional distribution/calibrated uncertainty, economic interpretation under independent finance review, genuine prospective observations and data rights remain external.

Verification at B39 review base `daee359756a4fd5915de42325d1ef86c207710a9`: seven generated focused controls (exact identity, group replacement, date and off-manifold refusal, donor minimum, held outcome mutation, quarter support, redaction), 58 total passing tests including existing B39/B32/B33/H.10 controls; Ruff clean. One existing AnyIO pytest deprecation warning. Actual source support/score checks ran independently as described; no full hosted CI triggered for the review push.
