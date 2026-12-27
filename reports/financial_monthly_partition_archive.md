# Q039/Q116/Q120 — bounded incremental monthly Parquet history and offline restore (B52)

The user's audit (Q039, p. 11; Q116 and Q120, p. 19) calls for a one-region monthly partition start with streaming scans, content-addressed incremental Parquet to bound revision disk cost, and durable exportable client-owned input contracts. This is a **local research-only storage and query lane**, not a full global tick store, authenticated market history, data license, installed service, or laptop performance result. The existing [manifest admission](../src/quantai/data/manifest.py) and [attested equity panel](../src/quantai/data/attested_equity_panel.py) are untouched; this is a separate explicit native input schema.

## Input contract and immutability

A single source, region, currency and semantic version per history. Exact Arrow schema with non-null `date: date32`, `instrument_id: string`, `price_ticks: int64`, `share_volume: int64`. Positive raw daily equity close ticks at 10,000 ticks per currency unit; compatible native share volume >=0. Bounded integer domain, identifier length/syntax, date labels inside one declared month, weekday labels (not proven exchange sessions), ordered unique date/identity pairs; invalid, missing, duplicate, out-of-order, future-label, incompatible basis and unexpected schema/metadata rejected. Inputs are independently pinned bounded local Parquet files. No acquisition or reconstruction of missing rows. Each file is decoded **one bounded month at a time** for validation; the original bytes are kept unchanged as the content-addressed object, so input SHA-256 equals object SHA-256. Identical byte versions deduplicate; logically identical re-encoded bytes are separate revisions, not silently normalized.

Exact source-contract fields bind source ID, region, currency, schema and semantic version, native units, explicit generated-only or caller-declared client-owned local-use scope, opaque local rights reference, export-permitted boolean and a declared local-use expiry for actual private-input mode. Generated mode cannot impersonate private intake. No claim that a declaration is legal permission; an expired private contract refuses operations, never deletes bytes. Changing source, region, units, version or other contract fields requires a separate explicitly reviewed history, not silent substitution. Capture UTC is a caller-declared seconds clock, required to be nonfuture, after/equal the native observation date and strictly later than its parent capture; not proof of historical exchange publication or receipt.

Each immutable snapshot manifest references its parent digest and a complete sorted set of month objects, rows, dates, original input digest and capture clock, with an exact changed-month list. Unchanged months carry forward their earlier receipts. A repeated explicitly captured month can point to the same object but retain its new capture declaration; a corrected month points to different bytes. No dropping months, silent revision, mutable HEAD, or rewriting earlier manifests. Content objects and snapshot manifests use safe paths and the existing atomic no-replace local publication helper. Single-writer operation only; no concurrent writer, hostile Parquet sandbox or production security assurance. Bounds: 36 months per snapshot, 24 physical snapshot manifests, 160 physical objects, 256 MiB aggregate object bytes, 8 MiB per object and 32 MiB declared expanded month size, 200,000 rows/month, 64 KiB manifest and 4,096-row scan batch. Physical inventory caps include unreferenced objects and manifests, so interrupted creates cannot silently consume unlimited disk. A failed create may leave a newly written unreferenced immutable object, but cannot establish a successfully verified snapshot. An explicit inspector exposes unreferenced counts; no automatic garbage collection or deletion. Oversized or unsupported sources are withheld rather than silently truncated.

## Streaming and offline recovery

The scanner selects only month objects intersecting the declared date interval, uses PyArrow dataset predicates on native dates/optional bounded instrument IDs and explicit column projection, no thread parallelism or unbounded readahead, and consumes bounded record batches. It reports missing requested months, actual selected/unselected object counts, returned rows and a deterministic logical projection digest; neither a complete trading calendar nor coverage of missing expected instruments is inferred. It hashes touched objects with bounded streaming before and after scan, so selected-object byte size is *not* measured I/O traffic. Unselected historical object bytes are explicitly **not** verified by a targeted scan. A full history inspection checks all reachable original object bytes, declared row counts and immutable parent relationships.

With explicit local export permission, copy all and only objects/manifests reachable from an independently supplied snapshot pin to a **new** local directory and verify the full destination history. No external transmission or remote export. Exact original input bytes and earlier versions remain intact; a restore remains usable without the old input path, with the same contract and independently trusted snapshot pin. Wrong hash, missing/tampered object, missing ancestor, unsafe path or conflicting source contract blocks verification. Do not substitute unrelated official references (for example [existing Treasury](treasury_macro_pilot.md) or [BLS archive](financial_bls_2025_release_gap_surprise.md) sources) for equity prices. Those are separately admitted official alternatives with different semantics; a real client export/fallback agreement and lawful compatible source have not been obtained.

## Measured generated benchmark: two independent runs

2,000 fictional instruments across 12 monthly files (weekday daily labels, 524,000 rows), followed by a repeated identical January object, one precisely changed June price and one appended January 2025 month (13 current months, 570,000 rows). Both runs independently generated the input files, applied the two plans, rebuilt the history in another directory, renamed their own generated input folders to simulate loss of the original paths (no source deletion), exported the history to a new directory and compared old/new/restored query results to a separate formula-based row oracle. No private market data or raw generated files committed.

| Measured inventory | Both runs |
|---|---:|
| First version / retained objects | 12 / 12 |
| Second version current / retained unique objects | 13 / 14 |
| Exact repeated object / new objects in second capture | 1 / 2 |
| Full independent recaptures comparator (object bytes) | 6,273,479 |
| Content-addressed retained original object bytes | 3,498,232 |
| Object-byte savings against comparator | 44.24% |
| Both manifests | 9,130 bytes |
| Total apparent archive file bytes | 3,507,362 |
| Allocated file bytes (excluding directories) | 3,551,232 |
| Unreferenced object or manifest files | 0 |

The scoped comparator is the sum of original encoded Parquet bytes if each full captured version independently duplicated every month, not a vendor pricing or production filesystem guarantee. The generated inputs are intentionally regular and compressible; these byte counts are not representative of real global tick feeds.

Filtered June–August query for ten instruments returned exactly 650 rows from three month objects; current snapshot has ten other untouched month objects. Both old and revised versions supported the same rows with distinct digests; the single corrected row is retained separately rather than overwritten. Restoration with a different batch size gives the exact current digest. A full two-column restored scan returned 570,000 rows across 147 nonempty batches, maximum 4,096 rows; no global full-table load. Output hashes independently rederived from the deterministic input formula, not merely compared between the same parser.

Fresh Linux worker measurements include interpreter/library startup, hashing, verification, scan decoding, Python logical digest computation and CLI report output. Max process peak RSS is 115,196 KiB (112.5 MiB) across both runs, not aggregate machine memory, concurrent users or the user's Windows laptop.

| Operation | Run 1 wall s / peak KiB | Run 2 wall s / peak KiB |
|---|---:|---:|
| First create | 6.20 / 111,064 | 5.56 / 110,608 |
| Incremental create | 3.17 / 115,184 | 1.87 / 115,196 |
| Complete history inspection | 2.45 / 108,216 | 1.30 / 108,624 |
| Offline export | 1.57 / 108,216 | 1.40 / 108,624 |
| New filtered scan | 1.49 / 108,216 | 1.24 / 108,624 |
| Restored filtered scan | 2.13 / 108,216 | 1.21 / 110,884 |
| Full restored projection | 14.79 / 108,216 | 7.21 / 108,624 |

Different cloud scheduling/caching makes these durations illustrative, not an SLA. Linux Python 3.12.16 and PyArrow 25.0.1. Exact same-runtime independent regeneration and rebuild matched both source plan SHA-256s, immutable snapshot identities, logical projection digests and apparent/allocated bytes. Timing/body-digest differences are expected. Two unmodified generated result summaries: [run 1](financial_monthly_partition_benchmark_run1.generated.json), [run 2](financial_monthly_partition_benchmark_run2.generated.json).

- Old snapshot `09deebaa7f64641dfc0d30a2d8a661b1c53cfc8eabbb6422b0fdea3a10ec6f7c`; revised `46305eac37661040d063e775eb7338347fd42763c77ece63fdeb757673cee724`.
- Old filtered digest `a100a035b921a4c55f5cad95c047d7a6c85aa3a93fccb366522aa9e335e64f40`; revised/restored `2a0ca50f67a8d02463b023ae06d017e4d2fababc8732178f6b792cbf71d4238c`; full restored two-column digest `9e20653d03717e58b539304019f8dd5f80a1e7264687ebe48f1581f9ea3f90a3`.
- Run 1 stdout SHA-256 `81fae1e9484657ee6835d64949d7557d08ac080189de1d2391e85f4fea090771`; Run 2 `cfe016f26b12698bf3740fd56956c129aa51da7e8d4e9ddfd35db8456a2c3e6b`.

## Reproduce, operate, and known boundaries

```bash
python -I -B scripts/benchmark_monthly_partition_archive.py --new-work-dir <new-local-path> --instruments 2000
```

Linux-only benchmark records fresh-worker RSS and wall time and intentionally retains only its generated outputs in the caller's new work directory. It does not run on or simulate the user's 16 GB laptop. A tiny separate optimized-mode (Python `-O -I -B`) run at 10 instruments verifies the benchmark oracle checks remain active without Python assertions, 2,850 current generated rows; output digest `ea52fbd9a9b664a9702cc498d1795007b19b6ba4317484fa74e823cb2f119f72`.

Local operator no acquisition:

```text
python -I -B scripts/monthly_partition_archive.py --archive-dir <local-archive> --generated-test-only create --plan <explicit-json-plan> --plan-sha256 <trusted-pin> --input-dir <local-month-files>
python -I -B scripts/monthly_partition_archive.py --archive-dir <local-archive> --generated-test-only inspect --snapshot-sha256 <trusted-snapshot-pin>
python -I -B scripts/monthly_partition_archive.py --archive-dir <local-archive> --generated-test-only scan --snapshot-sha256 <trusted-snapshot-pin> --start 2024-06-01 --end 2024-08-31 --columns date price_ticks --instrument FIX0000
python -I -B scripts/monthly_partition_archive.py --archive-dir <local-archive> --generated-test-only export-history --snapshot-sha256 <trusted-snapshot-pin> --new-local-directory <new-local-path>
```

Plan schema `quantai-monthly-partition-plan-v1`: contract, capture UTC, optional parent SHA-256, updates array with ISO month, same `YYYY-MM.parquet` local basename, exact file pin. For actual private client-owned input, use the mutually exclusive `--local-client-owned-rights-declared` only with reviewed permissions, matching schema, explicit expiry, source and rights reference; defaults do not admit real material. The API is a scoped local proof, not a source right, ingestion SLA or automatic sync.

Q039 remains partial: the one-region month partition and bounded streaming implementation has been measured on a generated cloud sample, not actual global tick data or the 16 GB laptop. Q116 remains partial: exact original bytes, incremental deduplication, immutable parent chain, physical caps, tamper checks and deterministic restore verified; actual user data growth and operational policy still need evidence. Q120 remains partial: local export contract and no-network restore work on generated data, but genuine approved client-owned inputs, compatible fallback source permissions and operational continuity are not proven.

Verification at B51 base `c4332c41206fbcd444703add4daf985a19832a33`: 21 new partition/archive cases pass, including exact original-byte restore, parent failure, tamper and symlink rejection, explicit export refusal, physical orphan cap, independently calculated query digest and isolated CLI roundtrips. 20 existing isolated review CLI checks also passed in the earlier combined run. A broader 10-module data/attestation/manifest/private-input/source-portability suite initially recorded 128/129 passes; the legacy synthetic-generator test failed only on missing NetworkX. The explicit scoped repeat passed 128/128 with that one case deselected. Installed **exact existing locked `networkx==3.7`** in the isolated cloud verification venv from the public PyPI wheel (no lock/source/test changes); the full original test selection then passed 129/129, zero fails/errors/skips. Initial/scoped/final JUnit digest commitments: `ade875b2b097d039b9f3143e9309b578b20534e4768009cfec52ca87709fce3b`, `9f0ce0c62ed1bc275e50dd3f89cc376323250fc9028061cad7246ce9dcd60a7c`, `76f3d1beb58feb9599ca8b1f0cac4d65ae2e1338c9e2c72f1d1b4e9b3fc573c2`. Full-repository Ruff clean; one pre-existing AnyIO deprecation warning. No full hosted CI, actual laptop or market-data benchmark.
