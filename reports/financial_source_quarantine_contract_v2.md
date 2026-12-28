# B87 — Block known-bad input receipts at the finance replay boundary (Q101, Q102)

## Verified defect and scope

The actual Board correction documented in [B86](financial_g5_december_2026_correction_review.md) demonstrates
why a source's declared correction status cannot be treated as proof that erroneous rows are missing.
In the existing `quantai-finance-source-contract-v1` admission, an operand with
`known_error_status="quarantined_declared"` was accepted even when the complete admitted source-receipt
list remained unchanged and no excluded row or source receipt was identified. This was verified directly
by executing the exact preceding committed source admission on the generated fixture, changing only the
role-level declaration. The earlier version accepted it; the revised version fails closed.
This is a real validation weakness, not a claim that the original frozen backtest actually contained
the Board correction or any other identified bad input.

## Narrow v2 migration

The existing `financial-audit-input-v1` envelope remains unchanged. An ordinary v1 source contract with
`none_declared` is still accepted under the original rules; it does not assert that no errors exist.
A v1 contract claiming quarantine without an explicit exclusion ledger is now rejected with a clear message.
Use `quantai-finance-source-contract-v2` for a caller-declared quarantine, with an extra
`quarantine` field in each role. For `none_declared` the value must be null. For
`quarantined_declared`, it has three exact fields:

```json
{
  "excluded_source_receipt_sha256": ["<known excluded source receipt hash>"],
  "excluded_input_row_sha256": [],
  "review_receipt_sha256": "<quarantine-review receipt hash>"
}
```

This is a schematic example, not an executable data contract or invented proof. Lists are bounded,
unique, exact lowercase SHA-256 commitments, and at least one exclusion is required.
A source-level exclusion applies across **all admitted operands**, even if a second role incorrectly says
`none_declared`. Row-level exclusion applies to the already axis-, date-, and role-bound input row digest.
If either an admitted source receipt or row digest matches any excluded digest, the entire replay is
withheld before metrics. No zero-filling, dropping rows, automatically correcting numbers, rewriting labels,
or replacing a bad source with an unverified fallback takes place. A declared updated receipt and genuinely
changed row can pass the consistency check if it no longer matches the declared exclusion. If a row value is
identical and the old receipt alone is known bad, use a source-receipt exclusion rather than falsely declaring
the numeric row digest ineligible across all legitimate sources.

A required review receipt identifies the caller's declaration, not independent verification that all errors
have been identified, the bytes are authentic or the new source is correct. The v2 output explicitly
sets these guarantees false and preserves the earlier rights/lineage/clock limitations. No legal clearance,
market truth, investment result, as-known timestamp, or deployment is asserted. The B86 original
wrong DDP file hashes are unavailable; do not fabricate them to fill this interface. That channel remains
unverified until appropriate actual source receipts are supplied.

## Verification

`src/quantai/backtest/source_admission.py` retains the pinned commercial source policy, date verification,
receipt binding, rights checks and data-scope rules. The v1 no-error generated receipt is byte-equivalent
at canonical object serialization to the previous committed implementation, SHA-256
`47568ecdb6712d861432943d56f4b9e808018ae7c61b890c5a1941f967072e87`.
No source policy pin, historical frozen results, campaign, data artifact or deployment is changed.

15 new dedicated cases plus the prior source-admission and backtest tests are included in **29 passing
actual cases**, no failures/errors/skips, JUnit
`a6a72f2bf4be57b0e6e00d4262cf361e1fa1384518a6fcf2a7b924cc5c7fe31b`. Covers the formerly accepted
quarantine-only v1 declaration, cross-role source receipt leakage, individual bad input-row reuse
despite a new receipt, legal-shape replacement with a new digest (still not verified financially),
missing/duplicate/overbroad malformed lists, contradictory declarations, unknown schema and deduplication
of shared exclusions. Full Ruff clean. B84 integrated 1,216 test receipt remains historical;
this is a targeted core regression, not a replacement full run.

Q101 and Q102 remain partial: actual known-bad receipt identification, source-authorized corrected
bytes, independent source truth, source rights and complete evidence are not established. This removes a
verified declaration-only hole in the replay admission, without claiming financial audit completion.
