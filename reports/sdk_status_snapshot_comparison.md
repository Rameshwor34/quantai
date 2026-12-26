# Local SDK status snapshot comparison (M2145–2152)

This operational workflow compares **declared job-process status**, not return values, scores, native receipts or model performance. Existing validation change-control handles two per-family native evidence revisions; the typed status exchange flattens many independent jobs/runs. This tool compares two independently exported status snapshots using a caller's explicit logical job-slot correspondence. It is useful for internal CI/review queues and investigating changes in job availability, preflight readiness, withheld support or local refusals across repeated runs. It does not guess which jobs are the same, use private original names/paths, infer the native source input is the same, replay artifacts, or infer portfolio or model quality.

## Explicit mapping and identity

Inputs: independent pins for each left and right exchange CSV and contract, plus a separate pinned mapping JSON. Both snapshots must pass the existing frozen v1 exchange schema/enum/row/contract validation. Mapping schema quantai-sdk-status-snapshot-map-v1; it explicitly binds all four exact exchange pins, coverage policy and 1–192 bounded logical slots. Example:

```json
{
  "schema": "quantai-sdk-status-snapshot-map-v1",
  "left_csv_sha256": "<left CSV pin>",
  "left_contract_sha256": "<left contract pin>",
  "right_csv_sha256": "<right CSV pin>",
  "right_contract_sha256": "<right contract pin>",
  "coverage_policy": "all_observed_rows_explicitly_mapped",
  "slots": [
    {
      "slot_id": "internal-logical-case-one",
      "expected_scope": {
        "family": "portfolio",
        "mode": "preflight_then_native",
        "output_retention": "redacted_only"
      },
      "left": {"run_ref": "sha256:<left completion pin>", "ordinal": 1},
      "right": {"run_ref": "sha256:<right completion pin>", "ordinal": 3}
    }
  ]
}
```

Each side reference is exact completion reference + one-based job ordinal within its own validated snapshot; null explicitly declares no corresponding job on that side (e.g. added/removed logical case). Both sides cannot be null. Logical slot labels are bounded unique case-insensitive local labels and are never exported. No reference may be reused by another slot on the same side; duplicated/ambiguous IDs or references refuse the entire mapping. Do not rely on ordinal, family or run digest alone to infer correspondence. This mapping is the caller's declaration of expected identity, not independently proven semantic equivalence of two jobs. Left/right ordering is caller-selected; no execution time, earlier/later timestamp or causal effect is inferred.

All observed snapshot rows should be referenced exactly once. Unmapped rows yield an explicit review-required coverage state and per-side counts, never silently disappear. An expected reference absent in its supplied snapshot is expected_reference_missing; a declared null is declared_absent. These are separate from observed states. The mapping deliberately distinguishes a newly added job from a missing job expected to exist; it does not fabricate a corresponding row.

## Strict scope and categorical status

Expected scope consists of family, native action mode and output-retention class, each from the fixed supported exchange v1 vocabulary. Preflight-only can only be redacted-only. If any observed side fails this expected scope, comparison for that slot is not_comparable_incompatible_scope with fixed mismatch field names. No two-side state or metric comparison for incompatible scope. Missing/declared absent likewise yields not_comparable_missing_or_declared_absent. A compatible observed side can still expose its fixed status category as context; that does not constitute a matched comparison.

For compatible observed pairs the tool compares exact declared process fields: local status, preflight status, native support category, native dispatch-attempt flag, failure-code category, declared artifact count, declared private-native retention. Results are categorical_state_changed or categorical_state_unchanged, not success/failure scores. Fixed changed-field names and categorical transitions (withheld/mismatch appeared, reported support after withholding, native result newly/no longer reported, preflight block, rights review requirement, local refusal, native dispatch attempt, private retention) help triage. A previously missing or withheld native state is not replaced by a guessed financial metric. No apparent state improvement proves that a defect was fixed, a model is more accurate or an upstream source is equivalent.

Receipt preserves slot order as one-based ordinal, expected scope, side presence categories, scope mismatches, exact categorical states only for compatible pairs, and fixed transitions. It omits original slot IDs, original completion/run references, file paths, source pins, raw values, native metrics, time-of-day, or individual private data. It contains the comparison mapping and exchange digest commitments; those and job states can still identify a collection. No public sharing clearance, artifact verification, native-source replay, actual reviewer approval, economic outcome or trade authorization is claimed.

## Local CLI and exact review

```text
python scripts/compare_sdk_status_snapshots.py --left-csv <path> --left-csv-sha256 <pin> --left-contract <path> --left-contract-sha256 <pin> --right-csv <path> --right-csv-sha256 <pin> --right-contract <path> --right-contract-sha256 <pin> --mapping <mapping.json> --mapping-sha256 <pin> --write-review <new-local-review.json>
```

Use --verify-review <existing-review.json> --expected-review-sha256 <independently-recorded-review-pin> instead of --write-review for exact local comparison recomputation. Default only emits canonical receipt bytes to stdout; explicit write is no-overwrite. All files must be bounded local regular paths, no UNC, reparse/symbolic paths or traversal. No source/authenticity/approval checker, execution of a native job, network service, broker, payment or raw content upload. The receipt verifies equality of comparison statements from the two supplied snapshot bytes and mapping, not authenticity of the original job outputs.

## Actual generated end-to-end demonstration

Tests use existing generated neutral SDK job fixtures, not real user data. The helper in tests/test_sdk_status_snapshot_comparison.py independently runs a 12-job left snapshot and 7-job right snapshot, exporting them separately through the existing status exchange. Right-side ownership of logical slot correspondence is explicitly declared; its job labels are deliberately different and never used to infer identity. A 13-slot mapping includes:
- compatible portfolio support withheld and fill reconciliation mismatch newly reported;
- unchanged preflight-only forecast; local refusal no longer reported for one explicitly mapped job; rights review requirement newly reported;
- explicit new/removed logical cases; expected referenced right job absent; wrong-family mapped case rejected for comparison without state values.
All 12 and 7 observed rows explicitly referenced; no inferred correspondence. In hostile tests, reused reference/slot labels refuse the whole mapping, unmapped observed rows trigger review, incompatible mode/retention withheld, both expected refs missing distinguished from declared null, wrong pins refuse, and caller reversed direction reports reported support after withholding without a claim of improvement.

The two exact CLI comparison reviews were independently pinned and byte-identical 11242 bytes, SHA-256 `eeb56af1b8a46beb2cabbdebc483e35732d08a8815602343668e4e75385da61d`. Exact replay verifier succeeded. Input commitments:
- left CSV `a123679830c914d73f581cfe6a994bb2dcf725ce2b2c2006047799f2b7e0bff5`
- left contract `4257a8aff6b51d730e7e390b7b77222f3518e8a8b803eb10eaf839b213c6cdf0`
- right CSV `91cd8c973bf6d991c21b8c9cb4b30d993c44bc5209dbfd837fc285a774b9be70`
- right contract `9589dae35b195088b3c42868852a6768951927c4600eb92a9b8a17d7361f1d82`
- mapping `1e57dfe19a331a61e5da9195b8d2101d4df1335c8f93e41ebad10afcbf1d2116`.

20 focused tests passed, Ruff clean. Tests refuse network and SDK/native-source recomposition during the comparison itself.

## Eight acceptance milestones

1. Two independently pinned existing v1 exchange contracts and CSVs plus independently pinned mapping; binds exact inputs.
2. Explicit logical slots, unique bounded IDs and one-to-one run-ref/ordinal references; no automatic identity inference or private-label match.
3. Missing expected versus declared absence and unmapped observed-row coverage reporting; prevents silent omission.
4. Exact expected family/action/retention scope gate; incompatible pair has no status comparison.
5. Typed categorical state changes and operational transition categories for withheld/refused/rights/preflight support; no economic or quality comparison.
6. Privacy-minimized ordinal-only receipt, fixed state fields and false proof boundaries; no raw values/labels/source digest or inferred clock.
7. Bounded local no-overwrite exact comparison receipt and independently pinned byte-replay verifier.
8. Actual independent generated SDK run/export snapshots, 13 mapped slots, repeated exact CLI review, 20 hostile and positive tests including no network/source replay.
