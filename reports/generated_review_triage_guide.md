# Generated review engineering triage and reproducible recovery runbook

This is a local developer-to-reviewer issue-routing workflow, not a new customer-support
system or generic release checklist. It takes the exact previously verified reviewer
handoff record (blank or generated assigned example) plus the existing generated failure
lab report. Those two inputs independently replay the same original generated trial and
support baseline. No actual human/user support request is collected. No PII, account,
customer source, financial result, free text, timing or external service is required.

A declared **no** with unexpected outcome or could-not-reproduce is prioritized as a
*blocking unresolved declaration*, not a confirmed software defect. No/scope-question is
an advisory clarification. Unobserved is advisory missing evidence, not a failed or
successful test. Yes declarations are omitted from the issue list, not treated as
verified human performance. No actual customer signal is claimed.

Run the plan from the exact original locally recorded evidence, using the existing
trusted archive/completion/support pins, blank/review template and copied record pins,
reviewer handoff receipt proof and generated lab summary pin:

```bash
python scripts/triage_generated_review.py plan \
  --repo . --revision EXACT_ARCHIVE_COMMIT \
  --archive artifacts/current-return-trial.zip --archive-sha256 ARCHIVE_PIN \
  --extraction artifacts/current-return-extraction --completion-sha256 TRIAL_PIN \
  --support-dir artifacts/current-return-support --support-sha256 SUPPORT_PIN \
  --template-dir artifacts/reviewer-template --template-proof-sha256 TEMPLATE_PROOF_PIN \
  --record-file COPIED_RECORD.json --record-sha256 COPIED_RECORD_PIN \
  --handoff-dir artifacts/reviewer-followup --handoff-proof-sha256 HANDOFF_PROOF_PIN \
  --lab-dir artifacts/generated-validation-lab --lab-sha256 LAB_PIN \
  --plan-dir artifacts/review-triage
```

The local plan lists only unresolved criteria in blocker-first order, a precise
reproduction lane, corresponding actual generated mutation and observed expected
refusal, exact relative reviewed function reference, and a concrete recovery gate.
Keep the separately output plan proof pin. To independently replay the chosen
criterion, repeat the same original evidence flags and plan directory with operation
`replay`, add the exact `--plan-proof-sha256 PLAN_PROOF_PIN`, `--issue CRITERION_ID`,
and `--output-dir FRESH_REPRO_DIR`. Use a criterion actually listed in the plan, not a
yes, invented ID or arbitrary file. Example criterion: ledger_mismatch.

This command deliberately performs the **complete** trusted baseline and generated
six-control lab replay, then extracts the selected issue's observed generated lane.
It does not run arbitrary customer data, invent a new defect, or claim a single
function was isolated. An independently reproduced expected generated refusal leaves
the reviewer declaration unresolved until separate actual authorized review. The
result includes a local recovery action and private proof, not customer ticket status.

Verify the plan with operation `verify-plan` and its independent plan proof pin. Verify
the generated reproduction with operation `verify-replay`, the same original
arguments and selected issue and destination, plus
`--verify-reproduction-sha256 REPRODUCTION_PROOF_PIN`. Changed source state, modified
plan, unknown/yes criterion, wrong pin, changed output or existing destination refuses
rather than closing an issue. The summary/runbook contains no raw data or source
commitment pins; the private binding is kept separately and never cleared for sharing.

No actual customer issue, resolution, performance, adoption, rights, commercial
release, production approval, external communication, live order, deployment or
spending is established.
