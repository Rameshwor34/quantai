# Generated-only resource-guarded local SDK execution (M2345–2352)

The resource planner (M2305–2312) grants no execution permission. This separate offline entrypoint requires an independently pinned job manifest, resource budget, and exact admitted review, then explicitly requested execution with a fresh local output directory. It admits **only four exact previously reviewed synthetic source/metadata pairs**, by family and fixed SHA-256, using the same inputs as the generated-only API. It is not a general customer-data guarded runner. The existing ordinary SDK job interface and output inventory remain compatible.

## Eight acceptance gates

| Milestone | Operational value |
|---|---|
| M2345 | Recheck exact independently pinned manifest, policy, and prior admission receipt against a fresh parser-only review. A resealed edited receipt cannot authorize execution. |
| M2346 | Fixed reviewed synthetic source/metadata pair allowlist; refuse other caller-supplied hashes before resource payload review. |
| M2347 | Default dry review, explicit local generated execution flag and fresh safe output requirement; no scoring after a withheld or unknown admission. |
| M2348 | Re-inventory and capture all admitted source/metadata bytes under exact per-job and aggregate logical payload caps; check independent pins, file identity/size, and manifest again before native dispatch. |
| M2349 | Reuse existing native SDK composition using immutable captured inputs rather than rereading potentially changed original paths during dispatch; standard job receipt exact parity. |
| M2350 | Validate actual logical artifact count, bytes and individual caps against conservative reservation before fresh completion-last native publication. |
| M2351 | Deterministic redacted separate guard summary to stdout, with ordinary native job directory independently verifiable by existing SDK tooling, and no-overwrite semantics. |
| M2352 | Two independent local synthetic executions, generated negative controls and genuine CLI dry/execute repeat; no public service, actual customer input, trade, or resource-performance guarantee. |

## Usage and limitations

First produce an admitted resource review with scripts/review_sdk_resource_budget.py for the fixed generated fixtures. Obtain independent exact pins for manifest, budget and admission. Review the guard without executing:

```powershell
python scripts/run_sdk_guarded_generated.py --manifest <manifest.json> --manifest-sha256 <manifest-pin> --budget <budget.json> --budget-sha256 <budget-pin> --admission <review.json> --admission-sha256 <independent-review-pin>
```

Only when the local user chooses to run this generated batch, add --execute-generated-fixtures --output <fresh-safe-native-output-dir>. There is no network access, external account or public deployment. Output directory is the standard existing native job artifact format: there is no extra guard file in it, so the ordinary SDK verifier can replay exact contents using the original manifest and native completion pin.

The resource receipt is re-computed before any native validation. Inputs are captured into an immutable, bounded in-memory tuple and individually rechecked against the fixed reviewed source and metadata hashes and previously admitted byte counts. Ordinary source/manifest changes detected before capture or in capture block dispatch. If original paths change after final capture/recheck, execution uses the immutable earlier approved bytes, never rereads changed source contents; this is not a filesystem lock, source authenticity or hostile concurrent-writer guarantee, and later ordinary verification against changed paths can fail. This guard does not reserve actual disk space or guarantee memory/runtime; input logical bytes are only the captured source+metadata payload, not total resident process RAM. Actual output size is checked before writing but not a bound on transient RAM or physical disk usage. The unchanged native SDK still determines per-job statuses; aggregate completion does not establish actual model skill or a customer result. Failed native computation does not imply that no work was attempted; a fresh output is published only after the logical budget checks.

The shared private native composition helper uses a supplied pinned byte tuple only for this guarded route; ordinary run/verify API signatures and native completion schema are unchanged. The guarded run summary is an additional local categorical receipt emitted separately, not a replacement for native artifact commitments. It may contain a digest commitment and counts that can identify a generated or private collection. The guard does not accept arbitrary source hashes and is not a security sandbox.

## Actual independent generated evidence

Two independently constructed six-job selections used all four exact generated families, a repeated strategy job, one forecast-only preflight, and one explicitly opted-in private synthetic native portfolio receipt. A fresh third actual CLI invocation reproduced both receipt bytes. Original local SDK verification recomputed every native artifact exactly.

| Evidence | SHA-256 | Bytes/context |
|---|---|---|
| Manifest | afbb24f02efedb36201370469f395f96cdc0acacbfa294744925ce37a22f6dcf | 6 generated jobs |
| Resource policy | 81993f9e88773e4eaa45e07364f1fd911093e08c3147857b7a386198fef1661a | independent budget |
| Prior resource admission | 2a349281d7b93dcb0455ce5639ac76b663d44ce2a1aa96054cca1ef3edcf3c46 | exact current review |
| Guard dry review | ff286a39d26392a94039acb32f97680b12fa3aea45515f1437274a277d8e7639 | 994 bytes |
| Guard explicit generated execution | e9e51a77c352bf93182c6e7232fa7af208358259001a82a02241c271b11e037b | 1223 bytes |
| Standard native completion | 935b9621955c423285658b4365c904ed7cffd7c23295ec040167aa3b0ed02a73 | native exact verifier succeeded |

Admitted 11,725 referenced bytes and 78 primary records; 13 planned files, logical reserve 3,407,872 bytes. Actual retained 13 files, 20,405 logical bytes, five native dispatch attempts. These are generated process/byte counts, not a runtime or RAM benchmark.

Negative budgets were independently produced twice: one-byte admission 2006fdf575f1f6c937fd4f54395d9aa77ebc11817b6effb07df5736a070c3b54, one-primary-record admission 9922d9a3a4e70f8c0bb43484ea7fbfd06c9aa77dcfbc0b7756718e585066146d, both withheld and fresh output absent. Focused hostile tests tripwire native dispatch for denied budget/pin/changed manifest/same-size changed source/changed-through-capture/no-execute/no-overwrite controls. They also prove exact immutable-capture behavior after original-file mutation, and refuse oversized synthetic output before publication. The full existing local SDK and resource-admission focused suites pass alongside these tests. No actual private input or financial execution, no cost or external service.
