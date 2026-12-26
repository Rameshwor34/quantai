# Bounded local SDK job specs (M1905–1912)

This local batch runner is designed for repeated independent jobs in a quant team's existing Python environment. It is distinct from the private validation project launcher: the launcher composes a single lineage-aware collection (one per supported kind), while this runner allows repeat jobs of the same family with distinct pinned declarations, preflight-only jobs, fill reconciliation, redacted-by-default outputs and deterministic per-job refusal without canceling other valid jobs. It never creates a pooled performance or project quality score. It calls the existing SDK and native engines instead of implementing financial calculations. No source guessing, server, upload, external service, trade or fee.

## Exact spec

One independently pinned local JSON manifest uses schema `quantai-sdk-local-job-spec-v1` and a list `jobs` of 1–12 explicit records. Example (replace each placeholder with independently recorded lowercase 64-character SHA-256):

```json
{
  "schema": "quantai-sdk-local-job-spec-v1",
  "jobs": [
    {
      "job_id": "local-strategy-net",
      "family": "strategy",
      "mode": "preflight_then_native",
      "output": "redacted_only",
      "source": {"file": "paired-returns.txt", "sha256": "<source-pin>"},
      "metadata": {"file": "strategy-metadata.json", "sha256": "<metadata-pin>"}
    }
  ]
}
```

Each job ID is a unique bounded local label (case-insensitive); it is not exported in the completion receipt. Families: strategy, forecast, portfolio, fill. Source and metadata are explicit independently pinned sibling basenames; no nested paths, traversal, reserved device names, reparse or symbolic paths, manifest self-reference or duplicate source/metadata role within one job. The source must use the existing documented neutral family format. The metadata is the existing exact preflight metadata schema and carries the explicit family, source authorization declaration, and family-specific basis/clock/horizon/cutoff/scope. It must be pinned even when a job is preflight-only. No guessed values or automatic dispatch by input content.

Modes: `preflight_only` permits redacted_only, returns diagnostic receipt and never invokes native validation. `preflight_then_native` explicitly requests the specified family's native workflow only when the preflight and declared authorization state are ready. The preflight checks parser shape and metadata, not source ownership or actual independent validation. Unverified/unknown authorization is not accepted as permission to auto-run native calculations. The native public APIs are the same ones exposed by the local SDK.

Output: `redacted_only` retains the redacted preflight receipt, SDK redacted native summary if generated, and native receipt digest commitment, not native aggregate bytes. `private_native_and_redacted` explicitly opts in to retain private native aggregate bytes as well. Native aggregate values may reveal sensitive details: do not publish. The completion exports fixed ordinal artifact names and digest commitments, family/mode/status, categorical errors/remediation. It omits job IDs, original file paths, source and metadata hashes, private row identities, amounts and metrics. Even receipt commitments can identify a collection; share deliberately.

The same source can be referenced by multiple jobs with separately recorded metadata settings. Repeated identical inputs and declarations reproduce identical native receipts, not distinct performance evidence. A manifest structural error fails the entire manifest before any job runs. Once admitted, typed SDK failures (missing or changed source, wrong pin, invalid native input) are isolated to the selected job. Preflight-blocked and rights-review-required jobs keep their diagnostic receipt but do not invoke native validation. Native withheld support and ledger mismatch are explicitly labeled. Unexpected programming/runtime failures outside the expected SDK validation contract abort the run rather than falsely recording successful completion.

## Local execution and replay

```text
python scripts/run_sdk_local_jobs.py --manifest local-jobs/manifest.json --manifest-sha256 <separate-manifest-pin> --output-dir artifacts/private-job-run-one
```

The output directory must be new, in a local existing parent (under ignored artifacts if within checkout). All computed outputs are checked against size bounds and written to the new directory without overwrite. Exact readback and inventory check runs before writing the completion marker last. A partial write without job-run.json is not a completed run; preserve it and choose a fresh directory rather than replacing data. Directory content is checked, not automatically deleted or repaired.

```text
python scripts/run_sdk_local_jobs.py --manifest local-jobs/manifest.json --manifest-sha256 <separate-manifest-pin> --output-dir artifacts/private-job-run-one --verify-completion-sha256 <independently-recorded-completion-pin>
```

Verification reads the provided completion pin, recomputes every job with original pinned inputs, and requires exact inventory and artifact bytes. Redacted-only jobs recompute the original native result and compare its digest commitment; they do not recover previously unstored bytes from the digest. A changed file or environment, a missing/extra artifact or altered completion is a verification failure. This is reproducibility on a compatible native runtime, not an authenticated audit of actual market/model quality, rights, data authenticity, portfolio valuation, commercial readiness or trading authorization.

## Reproducible generated proof

Run `python -m pytest -q tests/test_sdk_local_jobs.py` (24 tests passed; Ruff clean). Existing generated neutral fixture sources are reused. A standalone synthetic spec can be created in a new directory:

```python
from pathlib import Path
import runpy
root = Path("sdk-job-demo")
root.mkdir()
manifest, pin = runpy.run_path("tests/test_sdk_local_jobs.py")["make_case"](root)
print(manifest, pin)
```

The 12 generated job spec exercised repeated net/gross strategy settings, four supported independent families, wrong family, pin mismatch, malformed input, preflight-only, unknown rights, missing file, and a final valid job that completed after all preceding refusals. Only portfolio explicitly opted in to retaining private native bytes. In addition to the generated mixed witness, focused tests check withheld portfolio result, no socket connection or address resolution, and a forced native refusal that does not suppress a later valid job.

Two CLI runs in separate fresh directories generated exactly the same 18 filenames and byte content, 29,458 total bytes. Manifest SHA-256:
`c5113fe141475bf397cb3e331d36b9af777fdd4fad4793d0903360e7b6204fa8`.
Completion 8435 bytes, SHA-256:
`9fc7688eaa41796ccc29c87c541ae93e53bfde2ad6339e2dae76a4ae19de865e`.
Independent verification succeeded on the second directory using the first completion pin. No real customer or market data.

## Eight acceptance milestones

1. Strict bounded job spec, immutable pin and unique local ID controls: reproducible scheduled job list.
2. Explicit family/mode and typed independent pins for source and metadata: avoids accidental source-family guessing.
3. Repeated same-family jobs with distinct declared settings, native SDK exact calls: useful parameterized local research without duplicate engine logic.
4. Parser/authorization gating and independent preflight-only mode: avoid scoring unsupported or unknown-rights inputs.
5. Job-local categorical failure isolation and explicit native withheld/mismatch status: later valid jobs survive earlier expected refusals.
6. Per-job redacted-by-default output and deliberate native receipt opt-in: private quant workflow with no pooled performance or approval inference.
7. Fresh immutable output directory, completion-last, exact independent replay and inventory controls: reviewable operational reproducibility.
8. 24 generated tests, loaded-fixture no-network control, two exact 18-file CLI witness directories and pinned verifier success: demonstrates actual local workflow behavior, not customer traction or returns.
