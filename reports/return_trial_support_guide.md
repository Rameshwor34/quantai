# Current portable return trial: local support and recovery diagnostic

This is a practical first-run and retained-run support tool for the new narrow generated
return trial archive. It complements the older installation readiness check: it diagnoses
**what to do next** for a specific current archive and extraction rather than installing
packages, assuming a completed trial, collecting customer feedback, or retesting the
optional full stack.

Use the exact reviewed Git revision and independently recorded archive SHA-256 of the
current return trial, plus the local extraction path. The tool can report a missing
extraction, changed source, ready-but-not-started state, incomplete output, missing
completion pin, mismatch, replay unavailable, or independently reverified completion.
A separate isolated Python standard-library import probe is current-host information
only, not proof of historical execution or optional web/dependency compatibility.

```bash
python scripts/diagnose_return_trial_support.py --repo . --revision REVIEWED_COMMIT --archive artifacts/current-return-trial.zip --archive-sha256 ARCHIVE_PIN --extraction artifacts/current-return-extraction --output-dir artifacts/current-return-support
```

If the trial completed, add `--completion-sha256 SAVED_TRIAL_COMPLETION_PIN`. The tool
does not execute the retained source. It first verifies the exact archive against trusted
committed blobs, checks exact ordinary source trees, and only for a correctly pinned
completion runs the fixed generated trial in independently materialized trusted temporary
scratch with `python -I -S -B`, then verifies all retained bytes and inventory against
that fresh reference. It never launches a changed or partially admitted extraction.

| Diagnosis | Safe next action |
|---|---|
| Archive untrusted / source mismatch | Retain evidence; obtain a trusted pin and verified fresh extraction, do not execute changed source. |
| Not extracted / ready not run | Extract trusted archive freshly; run the exact launcher and retain its completion pin. |
| Runtime unavailable | Review compatible existing Python 3.12+; no installation or environment change is undertaken. |
| Partial / completion unpinned / wrong pin | Preserve outputs; use a fresh extraction or obtain separately recorded correct pin. Never overwrite or re-pin arbitrary output as trusted. |
| Replay unavailable / retained mismatch | Preserve both; investigate compatible runtime versus changed files. No passing verdict. |
| Completed reverified | Generated software exercise reproduced exactly on compatible runtime. Prepare an authorized actual evaluator task only after rights and consent review. |

Default two-file output contains categorical support state and minimum current Python
version/platform probe, not original paths, archive or completion pins, source rows,
raw files, native performance metrics, financial values, accounts or identities.
Optional `--private-proof` records the exact declared revision and two caller-supplied
pins separately; it is not source or commercial clearance. Neither mode is cleared for
external sharing. Keep the printed support SHA-256 separately.

To independently rerun the current diagnosis append
`--verify-support-sha256 SUPPORT_PIN` using the same original arguments and private
proof mode. If state or runtime changed, verification refuses the historical report:
create a fresh diagnostic with a new output directory instead. No real customer
support interaction, external contact, package installation, paid service, deployment,
industry SLA, actual buyer acceptance, valuation or order is established.
