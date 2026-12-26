# Reviewed no-Git source archive generated CI (M2457–2464)

The existing source-package smoke checks dependency-free CLI help and exact public evidence bytes. The existing generated SDK acceptance CI checks a source checkout. This additional historical replay exercises the **actual released source package's own executable generated CI**, with a fixed reviewed revision and runtime metadata profile, on a fresh complete no-Git extraction. It does not install dependencies, execute data from unknown archives, or refresh a baseline automatically.

## Eight acceptance gates

| Milestone | Operational benefit |
|---|---|
| M2457 | Bind an explicit historical source revision, independent exact ZIP digest, canonical source inventory and expected byte/file counts. Refuse all unreviewed revisions and archive/inventory substitutions before executing code. |
| M2458 | Reuse bounded deterministic public-source archive verification and complete fresh no-overwrite extraction; no original working-tree imports or Git metadata in the extracted package. |
| M2459 | Independently check lock, project metadata, frozen generated fixture, CLI and runner module pins; require exact selected local interpreter/dependency metadata fingerprint before execution. |
| M2460 | Positively check extracted quantai import origin in a bounded isolated child and fixed runtime fingerprint without exposing local machine paths. |
| M2461 | Explicitly run the extracted source's own offline generated CI command with frozen expected receipt pin, separate output outside the source tree and bounded existing subprocess wrapper. |
| M2462 | Independently verify all nested generated CI artifacts/receipt and reverify source and archive before final completion; changed source or stale evidence cannot be promoted. |
| M2463 | Write deterministic final source-replay receipt only after all successful checks; expose separately pinned read-only archive/source/native output verification, no scoring or process-history authenticity claim. |
| M2464 | Two independent package builds and two actual full no-Git source executions with exact receipt parity, portable generated miniature-archive rejection tests and documented cross-platform limitations. |

## Build and run from the repository

Historical evidence is bound to this exact admitted revision, not current HEAD or a newer release. The original full versioned source archive is not committed or transferred as part of this addition; regenerate it locally from the already available Git objects using the existing package builder.

```powershell
python scripts/build_public_source_package.py build --revision d9266192e87a26edd6c6c1d994b316c5222efa2a --out <fresh-source.zip>
python scripts/run_sdk_extracted_source_ci.py profile
python scripts/run_sdk_extracted_source_ci.py run --archive <fresh-source.zip> --revision d9266192e87a26edd6c6c1d994b316c5222efa2a --archive-sha256 c12c7f961bdbfe5efb2d261e89c4df3844b1e7cf817be81369ba523206252c89 --inventory-sha256 e3ed9f27b7e5bc14a3f82580edad70442a55ab6f99d0c76343e92afc5dbee966 --workdir <fresh-local-run-directory> --execute-reviewed-generated
```

Use the same independently pinned archive/revision/inventory and workdir with the verify subcommand instead of run and pass --review-sha256 1861e196d0ec876c447f649e1e639c1330edae3aa03584b21b89c5e235c3e2e4. This is read-only verification of exact source/archive/output commitments, not proof of current runtime equivalence or authenticated process history. Explicit execute flag is required for scoring; new output path must not exist. A failed run may leave an isolated partial extraction/output directory without a final source-ci-review.json. It is not automatically deleted or overwritten.

## Actual source-package and runtime witness

Two independently built deterministic archives from local committed Git objects produced exact matching SHA-256 c12c7f961bdbfe5efb2d261e89c4df3844b1e7cf817be81369ba523206252c89:

- Historical revision d9266192e87a26edd6c6c1d994b316c5222efa2a.
- 2,028 tracked public-source files, 22,782,523 source bytes, 23,404,416 archive bytes.
- Exact inventory e3ed9f27b7e5bc14a3f82580edad70442a55ab6f99d0c76343e92afc5dbee966.
- Existing public source snapshot 323 exact public files, snapshot ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418.
- Requirements lock SHA 98dea7803a5c0d4ae7a319c0e5f326636d6a6e0555476557cf7dd7de6a3b9065.
- Project metadata SHA 1f2681d698fc5ea6e7a5346920496d7a06d4e6e49d6baf22db4c31190211b6e5.
- Exact source-extraction receipt content commitment ef9668c69adb01714e8d42e131102b3064b15e9346f5d9f58af2cf6df4851059.
- Runtime profile SHA 620590046d74037d1df491b5a03f30bdd0a13342eeb67f82e3173e54c91a1cf8: Windows AMD64, CPython 3.12.10, 64 bit, selected installed metadata numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, scikit-learn 1.10.0, quantai 0.1.0, fastapi 0.168.1, pydantic 2.14.4. This does not establish package file-content integrity, a complete dependency closure or lock consistency.

Two actual full source-only no-Git extractions ran the extracted package's own generated offline CI (nested exact receipt 58593d0b0c3f933e835b3e91aae7fedebe34d6323761bcdd30343ead79e41138), with genuine positive extracted import-origin check and full exact before/after source inventory, then identical 2,201-byte source replay receipts SHA-256 1861e196d0ec876c447f649e1e639c1330edae3aa03584b21b89c5e235c3e2e4. Independent actual CLI read-only verification of the first returned true. The native generated suite retains the same 19 files, not any actual customer data or model performance evidence.

14 portable focused unit tests pass using a genuine small synthetic public source archive and controlled child-result fixtures. They exercise explicit source revision/archive/inventory mismatch, runtime drift, same-size source and archive tamper, extra files, changed extraction marker and source receipt, stale source after scoring, import origin mismatch, frozen runner pin and no overwrite. They are distinct from and do not substitute for the above actual full local package executions.

## Limits and maintainability

This reviewed archive contains no standalone license file according to existing package verifier. Public availability and exact source integrity do not establish commercial redistribution clearance. No publisher signature or external provenance authority is verified.

Installed compatible dependencies already on the machine were reused; no wheel build, cold install, network fetch, deployment, independent research validation, trade, user data collection, or Linux runtime execution occurred. The source archive fixed bytes differ from a later Git revision: do not reuse this receipt to certify current HEAD. Source or runtime pin changes need a separately reviewed policy revision and another actual execution witness, not silent expected hash refresh. The runner's explicit runtime profile gate intentionally withholds unreviewed environments, including Linux; portable unit tests can validate refusal there but do not demonstrate Linux compatibility. The profile records selected installed distribution version metadata only; it is not an attestation of installed binary files, host settings, interpreter build bits or every dependency. No hostile filesystem/network sandbox or process-tree isolation is claimed. Fixed extracted runner invocation is bounded to 150 seconds (longer than the inner CI deadlines) and the separate import origin check is bounded to 20 seconds; ordinary package extraction and file verification are byte-bounded but not a hard wall-clock guarantee.

This does not change the current hosted CI or ordinary public source-package smoke procedure. It adds a deliberately narrow local regression proof for previously reviewed immutable source. Later releases can be independently admitted only after a new reviewed source/runtime baseline is established.
