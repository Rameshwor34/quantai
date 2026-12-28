# Financial validity audit — Phase A, milestone A3

This milestone connects the [strict financial replay](financial_validity_milestone_a1.md) and [risk definitions](financial_validity_milestone_a2.md) to the existing pinned commercial-source policy, rather than replacing the source register or manufacturing data. It addresses the input-contract portion of Q101–Q103 and helps enforce Q006/Q041/Q081/Q304 boundaries. **No real source, rights, market validity, or launch gate has been cleared.**

> **Forward compatibility (B87):** v1 `none_declared` remains unchanged, but a declaration-only known-error quarantine now fails closed. Use the [v2 explicit exclusion contract](financial_source_quarantine_contract_v2.md) for current builds. The historical A3 receipt below remains unchanged.

## Why this matters

A valid file hash alone cannot establish that a market observation was available to a historical investor, or that its provider permits derived commercial products. The local finance entry point must not simply accept a `locally_authorized_research` label and compute headline results from unsupported sources. It now fails before replay if that scope lacks a complete source contract. Existing synthetic examples are unaffected, and the output explicitly distinguishes them from caller-declared source evidence.

The tool uses the existing policy in `reports/commercial_source_policy.json` at its pinned SHA-256. Each input operand has a declared source-lineage graph. Unknown or access-blocked sources cannot pass; synthetic fixtures cannot be mixed with real-source inputs. Registered research-only, unverified or customer-data classes still require declarations for acquisition and local research, distinct from derived output and redistribution. The rights receipt commitment records the existence of a caller-supplied review reference, not a legal determination.

## Contract v1 (the narrow, single-session pilot)

The A1 local JSON fields remain, with a `source_contract` object required for `locally_authorized_research`, optional for synthetic demonstrations. In this mode, all `dates` and `initial_valuation_time` are complete `YYYY-MM-DDTHH:MM:SSZ` or explicit `+00:00` UTC timestamps. The period end is the shared, declared event time for the total-return operands, not a multi-market trading-calendar inference. The contract has exactly:

- `schema`: `quantai-finance-source-contract-v1`.
- `evaluation_at`: the UTC cutoff for the entire evaluation; on or after the last period end.
- `roles`: one object each for `weights`, `returns`, `benchmark_returns`, `benchmark_coverage`, `risk_free_returns`; include `sigma` and `adv` when their arrays are supplied. Each role has `lineage` (`nodes`: map of node ID to list of parent IDs; `target`: `role-` plus the role name with underscores replaced by hyphens); `methodology_reference`; `comparison_status` (`not_reviewed` or `declared_review`); `comparison_receipt_sha256` (`null` for not reviewed, otherwise a digest); `known_error_status` (`none_declared` or `quarantined_declared`, never unresolved); and `records` (one receipt in each explicit evaluation-row order).
- `rights`: one object per registered graph leaf identified by the pinned policy. Required fields: `acquisition`, `local_analysis` (both `declared_authorized` for admission), `derived_output` (`private_only`, `unreviewed` or `declared_authorized`), `redistribution` (`not_authorized`, `unreviewed` or `declared_authorized`), and `review_receipt_sha256`. Affirmative declarations remain unverified by this program.

Each record contains `event_at`, `provider_published_at`, `ingested_at`, `revision_at`, `row_sha256` and `source_receipt_sha256`. Unknown publication and revision instants are explicitly `null`, never guessed from date labels. When a revision exists it must be at or after a known original publication and at or before local ingestion. All data must be ingested by the declared evaluation cutoff; decision-weight receipts must be available by their respective decision time, and volatility/ADV must be available by the **preceding** decision cutoff (initial valuation time for the first period). Realized returns and their comparison references may arrive after the period end, because they are outcomes, not inputs to that decision.

The exact row commitment, using `quantai.backtest.source_admission.content_sha256`, is canonical JSON (UTF-8, keys sorted, compact separators, no NaN):

```python
row_sha256 = content_sha256({
    "role": role,
    "date": payload["dates"][i],
    "assets": payload["assets"] if role in {"weights", "returns", "sigma", "adv"} else None,
    "value": payload[role][i],
})
```

The source receipt digest references a separate locally retained evidence object; the program does not open that object or verify its provider accuracy. The row hash binds values, role, date and asset ordering, not the correctness of the unknown raw data. An independent-source comparison is required to establish vendor agreement; a reviewer-declared digest alone does not prove that comparison. Known errors are kept outside the replay or must be quarantined upstream; the contract does not certify that a quarantine was appropriate.

For a complete **synthetic** contract generator, see `synthetic_payload` in `tests/test_financial_audit_source_admission.py`. Do not use its invented receipt hashes or its synthetic `customer-authorized-data` gate exercise as real provenance. The CLI report adds a canonical input commitment, pinned policy digest, role-specific count of unknown publication timestamps and declared revisions, review status and source classes. It always withholds rights, source correctness, verified lineage and commercial clearance. Outputs omit raw records and source-receipt contents. Keep inputs and reports local rather than committing client material.

## Verification and remaining work

14 targeted tests passed across the finance arithmetic and source-admission path, including exact formula reuse, changed-value and swapped-role rejection, missing contracts, cross-scope source mixing, absent declared rights, date-only publication rejection, post-cutoff revisions, and cost inputs arriving after the decision. The public repository and local source policy are sufficient for these synthetic control checks, not for a real-market validation. Existing compact source captures are on the desktop/local research workspace, not admitted in this public checkout. Do not duplicate mass downloads or bypass previous SEC access denial. Next: inspect those captures and rights records, use a truly authorized narrow cohort, then reconcile economics and benchmark/chronology against independent source evidence before registering an unexamined study. Q001–Q006 remain blocked on the underlying corporate-action, price and membership evidence; Q141/Q142 and Q281 remain open. No commercial, customer, live execution or publication claims follow from these controls.
