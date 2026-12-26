# Deterministic local SDK job output archive and restore (M2025–2032)

Quant teams may need to move or back up an already completed local SDK job run without re-executing jobs, and later restore an identical job-output directory for the original SDK verifier. The existing job runner creates a fresh exact output directory and its completion marker; evidence dossiers and bundles describe evidence, but do not restore an existing SDK output inventory. This workflow fills that narrower operational gap. It archives only completed SDK jobs v1 output, not arbitrary workspaces, original source data, job manifests, credentials, project files or environment packages. Preserve original independently pinned source/metadata/manifest separately if exact native replay will later be required.

## Archive admission and privacy

Provide an independently recorded original job-run.json SHA-256. The exact canonical completion frame and internal digest, ordered bounded 1–12 jobs, per-family status/dispatch state, expected role-derived artifact names, receipt digests, and exact directory inventory are checked. A missing or extra artifact, renamed output, malformed status or changed digest fails closed. Source directory is local, non-reparse/non-symbolic, and only known SDK role files are read; no source/metadata inputs are opened.

The archived files are exact original completed output bytes, plus a separate strict archive-index.json with original completion pin, file count, per-member byte lengths and SHA-256, native-private presence and fixed timestamp semantics. The index is a commitment, not a new computation of the underlying native data. Existing preflight frames, fixed redacted diagnostic role/known fields, redacted native summary scope/status/receipt commitment, and, when opted in, selected native aggregate status checks are checked separately against completion metadata. No producer authenticity or native source replay is inferred.

**Archives are plaintext local files, not encryption or public-sharing clearance.** Even redacted output can contain identifying digest commitments and diagnostic support counts. Keep archives on controlled local storage. If any private-native aggregate file exists in the completed directory, pack, inspect and restore each require explicit separate `--allow-private-native` permission. The tool never silently drops the private file or calls an archive redacted merely because the index says so. For an output without private native values, generate a redacted_only SDK job run in the first place. An already-created private aggregate archive stays financially sensitive.

## Deterministic container and restore

The bounded ZIP uses only STORED (no compression), regular-file metadata, sorted ASCII role names, zero flags, no archive/member comments or extra fields, fixed 1980-01-01 00:00:00 timestamp. These fixed timestamps are a deterministic container convention, not evidence publication time, method clock or capture time. Existing receipt bytes and clocks remain unchanged. Limits: 37 original output files plus one archive index, at most 256 KiB per member, bounded aggregate length and archive size; no ZIP64, compression, directory/symlink entries, traversal, absolute/unknown names, duplicate entries, reserved output basename, unexpected metadata or appended/prefixed content. Rebuilding the canonical container must produce the exact original ZIP bytes. It does not extract arbitrary paths via ZIP APIs.

Restoring requires a separately recorded archive SHA-256, verifies all member identities/semantics and exact canonical container, and creates a fresh local directory only (within ignored artifacts if inside checkout). It writes exact known original artifacts, verifies readback and inventory, and writes the unchanged original job-run.json completion marker last, then verifies the whole inventory. No existing archive or restored directory is overwritten or silently removed. A partial restore without completion marker is not successful. The workflow does not rewrite claimed evidence times, infer financial values, or grant any kind of review, authenticity, commercial rights, investment or production approval.

## Local use

```text
python scripts/archive_sdk_job_run.py pack --source-dir artifacts/job-run-one --completion-sha256 <independent-completion-pin> --archive artifacts/job-backup.zip
python scripts/archive_sdk_job_run.py inspect --archive artifacts/job-backup.zip --archive-sha256 <independent-archive-pin>
python scripts/archive_sdk_job_run.py restore --archive artifacts/job-backup.zip --archive-sha256 <independent-archive-pin> --output-dir artifacts/job-run-restored
```

Add `--allow-private-native` separately to each command only if deliberately processing a job run containing private native aggregates. The CLI emits only fixed archive/completion commitments, original output file count, private-native presence, exact local archive/restored inventory status and explicit false source replay/sharing claims. The file count excludes the extra archive-index.json. Archive inspection is not the original job computation; if original pinned sources and manifest are still available, independently run the existing SDK verifier against the restored directory:

```text
python scripts/run_sdk_local_jobs.py --manifest <original-spec> --manifest-sha256 <original-pin> --output-dir artifacts/job-run-restored --verify-completion-sha256 <original-completion-pin>
```

## Actual generated end-to-end evidence

22 focused tests, Ruff clean. Test fixtures reuse M1905's generated 12-job mixed-family script. Two fresh exact CLI archives each, archive digest inspect and fresh restore, followed by original SDK exact replay on generated sources, all verified:

| Mode | Original job manifest pin | Original completion pin | Archive bytes / SHA-256 | Restored files |
| --- | --- | --- | --- | --- |
| redacted only | 82a5302eb146bf08cfc54c460bd20a2cc39e7b7ec231dab61ed302c20db59fff | b34306421df1f9723cdca0f35a7ff7d5b5b93ecbccd38961c66616b2db1df8be | 29904 / 6eb3598f1da4ccf31c5f710a22323ecb8dd5a38fba514a9fe871103ec2f4ceaa | 17 |
| explicit private native | c5113fe141475bf397cb3e331d36b9af777fdd4fad4793d0903360e7b6204fa8 | 9fc7688eaa41796ccc29c87c541ae93e53bfde2ad6339e2dae76a4ae19de865e | 34566 / f31c029a3810ccd64dd76483a3a955d810a4dd22960ba01784cd4683abc9ab63 | 18 |

The private fixture has one explicit portfolio private-native aggregate and no real customer data. Original/restored exact snapshots match; the original SDK verifier independently reports exact local recomputation on both restored directories. Archive itself uses no source recalculation; a test disables source composition and socket connections during pack/restore. Hostile tests re-pin fabricated archives with unsupported compression, changed time, symlink flags, traversal, extra/duplicate/mismatched members, noncanonical header/trailing bytes; all refused. Also refuse forged summary/diagnostic content, repinned unexpected roles, changed output inventory, missing completion and wrong independent pins.

## Eight acceptance milestones

1. Exact completed SDK job-run v1 manifest and ordered role-derived inventory validation: backup targets actual completed output only.
2. Independent per-member byte/digest/status reconciliation and fixed redacted role contract: prevents silent substitutions or mislabeled aggregate outputs.
3. Explicit separate private-native pack/inspect/restore opt-in; plaintext privacy boundary and no sharing claims.
4. Deterministic bounded stored ZIP with fixed synthetic time: portable exact snapshot without evidence clock alteration.
5. Strict archive path/header/count/size/duplicate/symlink/compression canonicalization controls: safe local container admission.
6. Independent archive pin and fresh restore, completion marker last/no overwrite/readback: reliable recovery without modifying existing output.
7. Original job verifier compatibility after restored directory and no automatic source replay: preserves independent audit workflow.
8. 22 synthetic cases and actual twice-produced archive pairs, fresh restores and pinned SDK native replay: verified local operational behavior without customer or performance claims.
