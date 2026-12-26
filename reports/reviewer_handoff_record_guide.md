# Private reviewer handoff record: one editable copy, one actionable follow-up

This complements the generated validation lab, onboarding dossier and older multi-family
UX timing scorecard. It is an **individual local developer handoff record** for the eight
already-verifiable generated return-trial controls: an editable blank template, strict
yes/no/unobserved responses, bounded issue categories and unresolved engineering follow-ups.
There are no participant identifiers, names, free-text notes, dates, elapsed times, PII,
financial results or customer source content. The tool does not gather any actual human
review now or infer a customer from a generated demonstration.

Prepare from the already completed and independently supported current generated trial:

```bash
python scripts/manage_reviewer_handoff_record.py prepare \
  --repo . --revision EXACT_ARCHIVE_COMMIT \
  --archive artifacts/current-return-trial.zip --archive-sha256 ARCHIVE_PIN \
  --extraction artifacts/current-return-extraction --completion-sha256 TRIAL_PIN \
  --support-dir artifacts/current-return-support --support-sha256 SUPPORT_PIN \
  --template-dir artifacts/reviewer-template
```

The preparer independently replays the retained current generated trial through the native
support verifier, checks the exact child challenge receipt and binds the original template
to those private commitments. All eight response fields start explicitly **unobserved**.
Keep the original template and its printed proof pin unchanged. Read REVIEW_INSTRUCTIONS.md,
copy REVIEW_RECORD_TEMPLATE.json to another local JSON file, and edit only the enumerated
fields in the copy. A blank response is not yes, no, buyer acceptance or actual observation.

Three modes have explicit declaration boundaries:

- blank_template / not_declared: all eight answers unobserved/not_attempted.
- generated_example / synthetic_no_human: assigned synthetic responses only; useful for
  rehearsing what follow-up would look like.
- authorized_local_review_declared / owner_authorization_and_voluntary_consent_declared_unverified:
  use only after separate owner authorization and voluntary reviewer consent; the form contains
  a declaration, without independently verified actual observation, consent or customer signal.
  The tool neither requests consent nor collects PII and does not create a customer record.

Use yes/check_as_expected, no/unexpected_outcome or could_not_reproduce or scope_question,
or unobserved/not_attempted or not_available or needs_clarification. No arbitrary notes,
new rows, unknown enums or personal fields are accepted. Compute and retain the edited
copy's SHA-256 independently. Then submit the copied record locally using the same baseline
arguments and the original template directory:

```text
python scripts/manage_reviewer_handoff_record.py record [same baseline arguments and --template-dir] --template-proof-sha256 TEMPLATE_PROOF_PIN --record-file LOCAL_COPIED_RECORD.json --record-sha256 COPIED_RECORD_PIN --output-dir artifacts/reviewer-followup
```

The three-file result has categorical counts, unresolved-only developer actions,
and a separate private exact input binding. It records declared yes/no/unobserved only;
even eight manual yes declarations cannot independently verify a human, customer,
authorization, rights or external handoff. No actual performance, valuation, timing,
buyer adoption, release, savings or trade claim is made.

Use `verify-template` and the original template-proof pin to reverify the blank template;
use `verify-record` and the same original arguments plus `--verify-record-sha256 RECORD_PROOF_PIN`
to independently reproduce the submitted record and follow-up. Changed baseline, wrong
pin, stale template, extra field, malformed result or existing destination fails closed.
Keep the original source, edited record and all derived artifacts private; no external
communications, publishing, deployment, installation or spending is performed.
