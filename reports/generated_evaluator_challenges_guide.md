# Run a generated QuantAI evaluator acceptance exercise yourself

This is a private practical acceptance runner, not the older scorecard for observer-declared
tasks and timing. It automatically exercises native positive and adversarial controls on the
already verified generated return journey and product overview, and refuses unexpected
success or the wrong failure reason. No actual user/customer data or buyer observations
are accepted. No time savings, approval, security, rights, production, investment or
valuation claim is made.

First reproduce the existing generated demonstration and overview in fresh directories:

```bash
python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey
python scripts/present_generated_product_overview.py --journey-dir artifacts/generated-return-journey --journey-sha256 JOURNEY_PIN --output artifacts/generated-overview.html
```

Keep each printed SHA-256 independently. Run the technical acceptance challenge:

```bash
python scripts/run_generated_evaluator_challenges.py --journey-dir artifacts/generated-return-journey --journey-sha256 JOURNEY_PIN --overview artifacts/generated-overview.html --overview-sha256 OVERVIEW_PIN --output-dir artifacts/generated-evaluator
```

The runner executes eight objective gates, not a survey:

1. Fresh exact original generated journey replay.
2. Separate exact presentation replay and pin check.
3. Independent compounded-return fraction oracle, drawdown and paired coverage.
4. Wrong source pin rejected for a pin mismatch.
5. Repinned expected-date mutation rejected for mismatched support, before scoring.
6. Changed status rejected with stale contract and also with fully re-pinned contradictory contract.
7. Repinned damaged archive rejected for noncanonical container; clean archive independently
   restored and exact native job replay from original generated inputs.
8. Repinned altered presentation rejected for mismatch with recomposition.

The disposable negative controls are constructed in local temporary scratch; the original
journey and report are checked unchanged again. Any unexpected acceptance, unrelated error,
wrong failure reason or tamper blocks the result rather than counting it as successful.
No failed suite is written as a passing result. A partial write without the result JSON is
not evidence of completion; do not overwrite it, use another directory.

The two-file default contains categorical technical outcomes only, no original input pins,
raw numbers, date labels or paths. If an owner wants an additional *private* record of
which two generated artifacts were used, opt in with `--private-proof`. Do not upload or
share either mode: redaction is not permission. Keep the printed result pin separately.
For a full independent rerun, use the same arguments and append:

```text
--verify-result-sha256 RESULT_PIN
```

Include `--private-proof` again when verifying a private-proof output directory.

This is the free local standard-library generated exercise, not clearance of the current
optional full stack. Before a genuine external pilot, resolve root licensing and
third-party/data rights, review exact current dependencies/environment, obtain evaluator
consent and authorization, and define one real customer-local task. Measure actual
outcomes only then, rather than equating machine tests with customer success.
No external communications, deployment, spending or live orders are involved.
