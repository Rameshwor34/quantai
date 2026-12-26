# Local SDK resource admission (M2305–2312)

This workflow helps a small team on constrained local hardware refuse a resource-heavy batch before running validation. It is separate from the existing SDK execution and measured performance benchmarking. It cannot guarantee future resource usage, reserve disk space, launch validation, or measure RAM/time.

## Eight acceptance gates

| Milestone | Value |
|---|---|
| M2305 | Exact bounded resource policy with separate SHA-256 and bound job manifest; prevents a silent budget change. |
| M2306 | Safe regular, non-reparse local path and exact per-reference size inventory; refuse partial or oversized inputs, count repeated scheduled references rather than assume deduplication. |
| M2307 | Explicit job count, per-job and total referenced payload-byte ceilings; static failures withhold payload reads for the whole batch. |
| M2308 | Worst-case logical output reservation by declared output mode and the existing SDK per-artifact cap, including completion marker; no guessed actual disk allocation. |
| M2309 | Sequential exact source/metadata size and digest verification, native shape/parser-only diagnostics, and ordinary local file identity/change checks. |
| M2310 | Per-job and total primary-record admission limits, explicit unknown count if malformed/wrong-family/rights-unknown/pin-failed, independent row support and no automatic native dispatch. |
| M2311 | Deterministic redacted ordinal-level admission receipt, independent input and policy commitments, local no-overwrite publication and exact pinned replay. |
| M2312 | Two independently generated mixed-family seven-job witnesses with exact parity plus hostile controls proving no scoring/dispatch attempted. |

## Policy

Provide exact existing SDK job manifest plus a separate JSON policy with `schema` "quantai-sdk-local-resource-budget-v1", `manifest_sha256` (same independently supplied manifest pin), and these positive integer ceilings:

- max_jobs
- max_job_input_bytes
- max_total_referenced_input_bytes
- max_primary_records_per_job
- max_total_primary_records
- max_output_artifact_slots
- max_output_reservation_bytes

Each is also capped by static policy bounds. The byte plan charges the exact source and metadata size at every scheduled use, even when identical files are used again. Manifest and policy are separately bounded (32 KiB and 4 KiB) and excluded from payload totals. The scanner first inventories each safe local input, and does not read source or metadata payloads if any static inventory or budget fails. It then verifies source and metadata SHA and invokes existing cross-family preflight for parser-only admission. The reader bounds each payload by its previous size and verifies identity/mtime/size before and after reading. It checks for ordinary subsequent changes and rereads the manifest, but does not guarantee safety against hostile filesystems or concurrent writers, and is not a lock.

A primary record is one native CSV return row, one native forecast row, a portfolio position, or a fill. Different family counts do not imply equivalent RAM/workload. Portfolio cash/currency/FX and fill instrument/inventory auxiliary structures are not included in these counts; independent input bytes and native shape limits still constrain them. The primary record limits are admission checks **after** bounded parser-only preflight, not an allocation or parser-memory guarantee. No primary count is accepted for blocked/rights-review-required jobs and the complete aggregate becomes null if any count is unavailable.

The planned upper bound for successful SDK output is 262,144 bytes per possible file: each scheduled job reserves one preflight file, an additional summary for native mode and an additional private native receipt only if explicitly requested, plus one shared completion file. The reservation is logical capacity planning, not a measured output, physical bytes, actual file allocation or free-space check; failed jobs may output fewer files. The budget review itself is separately bounded to 32 KiB. Any later native execution remains separate and may still fail; input integrity and budgets must be reviewed again if files change.

A successful receipt status ("budget_and_preflight_admitted_review_required") means known declared budget dimensions and preflight only. Neither it nor a withheld receipt authorizes execution, confirms data ownership/rights, certifies valuation, measures memory/runtime or demonstrates actual reserve-space availability. A successful CLI exit means a review was generated, not that admission passed.

## CLI

```powershell
python scripts/review_sdk_resource_budget.py --manifest <manifest.json> --manifest-sha256 <independent-pin> --budget <budget.json> --budget-sha256 <independent-pin> --write-review <new-review.json>
```

Use --verify-review and --review-sha256 instead of --write-review for exact replay; no overwrite. Receipts retain independent manifest/policy pins and counts, per-job ordinals/family/mode, categorical status and bounds, never paths, source names, financial values or raw input hashes. Sharing digests and counts can still identify a private job collection.

## Actual generated evidence

Two independently created seven-job selections spanning all four families gave identical manifest pin 5d3619bfd9dc93e360466afc5bafa79ee482e76caa51e5c419bec41deaa1f3e8. Each had 12,047 referenced input bytes, 15 maximum planned files, 3,932,160 maximum reserved logical bytes; full parser-only preflight yielded 81 primary observations on available synthetic rows. No native scores, valuation, fill-replay or device configuration changes.

| Budget case | Policy pin | Review pin | Review bytes |
|---|---|---|---:|
| Admitted under ceilings | aec8825e61fb78b904e4d3ae5ac60bc7bfc26fb80c3d3bc9c4b0b6fe557c3add | b48a2054ebcd9c590b60581ffd369b649a5767041f2a7f30415eead293b13090 | 3952 |
| Total input cap 1 byte, no payload reads or row counts | da17d5b4f59fa420147f7e274173f8cfe032a36b38f81c21adf7aeb206640352 | 16f4d2dc52596050ae261917f836de6a67d3ab5ca2f8f00649c1366c600daf15 | 3771 |
| Total primary cap 1, withheld after bounded preflight | a36d1a96a3a946a9a91472485d494ce58eeef2c55b326c82ad1fabaa52973738 | 5d252222f76e97ae4b5206686faf340996a03b747f9a6aa329482cbf32a96b13 | 3970 |

The independently pinned admitted review replay matched byte-for-byte. Focused tests include all static budgets, exact limit boundaries, row limits, malformed/missing/wrong-family/pin and rights failures, changed source after inventory, private-redaction/no-overwrite, invalid policy and native scoring tripwire. These generated inputs were not customer data and no costs, external network, deployment or trades were incurred.
