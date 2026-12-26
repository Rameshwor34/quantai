# Versioned local SDK job status exchange (M2105–2112)

This workflow exposes a versioned, machine-readable **declared local job status** contract for a team's internal CI, task tracking, BI or spreadsheet import. The existing SDK local jobs runner has nested completion JSON and independently verifiable native output files. Its archive restores exact completed directories; neither produces a bounded cross-run tabular compatibility contract for downstream applications. This exchange deliberately reads only explicitly selected completed job-run JSON files; it does not inspect original data input files, fetch native receipts, load private aggregate artifacts, rerun native calculations, archive output, or imply validation of actual model quality. It is not a pooled score, benchmark, investment recommendation or customer traction metric.

## Input and source boundary

Create an explicitly local source index JSON from one to eight independently pinned existing SDK v1 completion receipts. Use safe sibling filenames for the copied completion receipts; the tool cannot access nested paths, unsafe basenames, symbolic/reparse/UNC paths, raw input or native result filenames dynamically. Example:

```json
{
  "schema": "quantai-sdk-job-status-exchange-source-v1",
  "runs": [
    {"file": "run-one.json", "completion_sha256": "<independent-original-completion-pin>"},
    {"file": "run-two.json", "completion_sha256": "<independent-original-completion-pin>"}
  ]
}
```

The index itself also requires an independently recorded pin. No duplicate completion identity, filename or invalid completion envelope. Each source is the actual canonical original SDK job-run.json v1 copied without changing bytes. The existing archive completion-frame validation verifies declared artifact roles/status structure, not actual artifact files. This tool never reads those artifact bytes. Exact source recomposition establishes equality to the provided pinned completion statements, not actual job execution, source authenticity, receipt correctness, commercial rights or any approval.

## Exchange files and versioning

Export to a new local directory with exactly jobs-status.csv and exchange-contract.json; the contract is written last as the completion indicator. No overwrite. CSV is deterministic ASCII, LF, fixed unquoted values, header and exact row count. Maximum eight runs, 12 jobs per run, 96 rows; bounded byte sizes. Rows sorted by completion reference and ordinal. Every run's ordinal sequence is exactly 1..declared count; duplicates, missing rows, changed order or extra records fail closed.

The sidecar schema quantai-sdk-job-status-exchange-v1 explicitly defines version 1, CSV digest and byte count, source index commitment, every column's type/unit/meaning, ordered run references and job counts, exact fixed scope/limitation/false-claim assertions. Version 1 freezes its status/error/family/mode vocabulary; future SDK additions need an explicit compatibility review/version migration, not silently widened acceptance.

| Column | Type and semantics |
| --- | --- |
| run_ref | sha256:<lowercase-hex> completion identity commitment (format stays text). |
| ordinal | one-based job index, not time or score. |
| family | strategy, forecast, portfolio, fill. |
| mode | explicit preflight-only or preflight-then-native action. |
| output_retention | declared redacted-only or private-native-and-redacted policy. |
| status | declared local process state, not favorable quality or performance. |
| preflight_status | declared parser state or not_run. |
| native_status | declared family-specific descriptive support category or not_run. |
| native_dispatch_attempted | exact true/false; explicit attempt not actual approval. |
| failure_code | known categorical SDK error or none; no free-text/native exception. |
| artifact_count | integer number of declared output files (0–3), not verified actual files. |
| private_native_retained | exact true/false declared private-native presence, never actual file verification. |

No raw job labels, source paths/digests, native/preflight receipt digests, actual capture or execution timestamp, free-text exception or remediation, financial returns, cash, marks, metrics, probabilities, individual user identities or pooled performance score are exported. Fixed categorical values and prefixed digest references avoid formula-like input strings. For use in a spreadsheet, import the identifiers and enum columns as text and avoid subsequent re-save of the canonical source CSV if you want exact pin verification. Local process status and run commitments can still identify a collection; **not cleared for public sharing**. Do not treat this status-only exchange as a replacement for the original completion receipt or private native artifacts.

## Local commands

```text
python scripts/exchange_sdk_job_status.py export --index local-status/index.json --index-sha256 <independent-index-pin> --output-dir artifacts/private-status-exchange
python scripts/exchange_sdk_job_status.py import --csv artifacts/private-status-exchange/jobs-status.csv --csv-sha256 <independent-csv-pin> --contract artifacts/private-status-exchange/exchange-contract.json --contract-sha256 <independent-contract-pin>
```

Import validates both pins separately, exact canonical sidecar hash and bytes, version/column contract, all CSV field types, enum values, status/retention/artifact count consistency, row bounds and full duplicate-free sorted run ordinal inventory. The optional --include-rows returns the typed rows as JSON to local stdout (no external action). Programmatic import via quantai.sdk_status_exchange.inspect returns an immutable tuple of typed StatusRow objects; it does not execute any job or write files. If the original source index and completion statements are available, run:

```text
python scripts/exchange_sdk_job_status.py verify --index local-status/index.json --index-sha256 <independent-index-pin> --csv artifacts/private-status-exchange/jobs-status.csv --csv-sha256 <independent-csv-pin> --contract artifacts/private-status-exchange/exchange-contract.json --contract-sha256 <independent-contract-pin>
```

This compares exact recomposed exchange bytes to the independently pinned supplied CSV and contract. An exchange can structurally import without the original index; that is not proof of its claimed origin. The verify command requires exact original completion recomposition, still without underlying artifacts/native source replay. No network, broker, external database, payments, trade, automatic contact or publication.

## Actual generated evidence

32 focused tests passed and Ruff clean. The sample helper in tests/test_sdk_status_exchange.py executes two actual generated SDK local job runs (12 mixed-family jobs and 3 additional jobs including a withheld portfolio result), then copies only their exact completion receipts into a new local exchange source directory. No actual customer or market data. It exercises completed native, withheld native, preflight-blocked, rights-review-required, parser-only and refused states, including one explicitly private-native output declaration. The resulting 15 typed rows across two runs never include private native values.

Actual two independent CLI exports had exact identical outputs; pinned import succeeded and exact completion recomposition verification succeeded:
- Source index SHA-256 `50b6361d787b7cea43465cc3d9ae2f0be8e28775d714b920096bc05e6359a3c9`.
- CSV 3405 bytes `fb595e7a2eebc5d1d5ed9372edd92129827a4ba9875b74f25bb80fd1f53e0b6d`.
- Contract 2392 bytes `b636b2c5063f126e96651fb373d6927df48e8535f41d8ced60537fdd5b0ea281`.
- Completion references `9fc7688eaa41796ccc29c87c541ae93e53bfde2ad6339e2dae76a4ae19de865e` (12 jobs) and `9c54fbf7f783eef5fc49686a0b6c75d44d6da66078d35d995fc7fbbc38071dc1` (3 jobs).

Hostile controls include repinned duplicate/missing/swapped rows, arbitrary formula string or financial field, header/type/encoding changes, contradictory job state/failure and artifact retention, mismatched contract version/units/claims/run inventory, arbitrary limitations, wrong source/pair pins, traversal and duplicate source index, and a simulated future SDK enum extension rejected by frozen v1. Socket and source replay refusal controls verify completion-only export behavior. No claim of artifact verification because the exchange does not read it.

## Eight acceptance milestones

1. Independent bounded explicit source index and completed SDK v1 frame admission: traceable cross-run status source.
2. Canonical typed one-row-per-job fixed schema with explicit unit/meaning and frozen v1 compatibility vocabulary.
3. Exact contiguous run/job identity, order, duplicate and row-count validation: no silent missing status.
4. Interdependent family/action/state/failure/retention/artifact count invariants: no contradictory completion interpretation.
5. Private-field exclusion and fixed categorical CSV with no formula input, no financial values/score or inferred clock.
6. Pinned CSV and contract import into immutable programmatic typed rows, with optional local JSON stdout.
7. Fresh no-overwrite local export and independent exact original completion recomposition, explicitly distinguished from source/artifact replay.
8. Actual two generated runs, 15 status rows, repeated export/strict import/original completion verify plus 32 focused hostile and positive controls.
