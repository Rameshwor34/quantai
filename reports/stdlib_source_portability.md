# Corrected source package stdlib-only portability (M2593–2600)

The earlier extracted-source CI is a historical Windows-only proof using an existing selected installed dependency profile. This separate gate tests the newly corrected reviewed source archive itself under two exact known CPython runtimes, from complete no-Git extracts, using fixed **site-disabled child interpreters** for the generated suite and numerical controls. This is not a cold package install, full dependency proof or all-module smoke.

## Eight acceptance gates

| Milestone | Capability |
|---|---|
| M2593 | Exact corrected committed revision, deterministic ZIP pin, source inventory/count/bytes, fixed complete marker. Unreviewed archive or revision refuses before child execution. |
| M2594 | Fresh verified no-Git source extraction on each runtime; exact corrected producer, synthetic forecast fixture and frozen generated recipe bytes. |
| M2595 | Positive extracted module origin and isolated/no-site/no-site-path/no-bytecode flags checked in a separate child; reviewed exact CPython binary64 runtime classes only. |
| M2596 | Execute extracted package's own fixed materialization and exact dry-review scripts using -I -S -B, no site initialization or packages installed; independently verify all 19 materialized generated files. |
| M2597 | Execute exact generated suite from extracted package using the same site-disabled child mode, preserve unchanged prior suite pin, independently verify nested native output inventory. |
| M2598 | Execute extracted numerical contract site-disabled, retain exact independently pinned platform-specific mathematical observation and five unchanged native variant hashes; repeat source/archive/full inventory checks after execution. |
| M2599 | Independently pinned canonical package observations, strict distinct declared Windows/Linux comparison, no automatic baseline refresh, no-overwrite and exact read-only comparison replay. |
| M2600 | Two actual independent runs per platform and two independent deterministic builds of the same source ZIP; 18 focused miniature-archive, real no-site origin and forged receipt refusal tests. |

## Local usage

Build the exact reviewed historical corrected package from already available local Git objects. No ZIP, extracted source directory or generated observation file is committed by this addition.

```powershell
python scripts/build_public_source_package.py build --revision 1666b76a1ddc6c335d3f6688782925d2750afbb0 --out <fresh-source.zip>
python scripts/review_stdlib_source_portability.py observe --archive <fresh-source.zip> --revision 1666b76a1ddc6c335d3f6688782925d2750afbb0 --archive-sha256 25a6ddcdf25d0125961ba9f4b637061986bb91592aef61b187fba058b715263e --inventory-sha256 1b8b1d16dd57d946793152067ac8abc954f9df5596643ab592781a6e569331fd --workdir <fresh-local-workdir> --execute-reviewed-generated --write-observation <new-observation.json>
```

Perform a separate actual observation in each compatible independently controlled runtime (Windows CPython 3.12.10 AMD64, Linux CPython 3.12.16 x86_64). Then compare with separate independently obtained SHA pins:

```powershell
python scripts/review_stdlib_source_portability.py compare --left <windows-observation.json> --left-sha256 <windows-pin> --right <linux-observation.json> --right-sha256 <linux-pin> --write-review <fresh-review.json>
```

Use --verify-review and --review-sha256 instead of --write-review for exact pinned comparison replay. Observation refuses without explicit execution flag, exact source revision/archive/inventory, matching reviewed runtime and fresh output paths. Failed observations may leave fresh partial local workdirs without final marker; no automatic deletion/overwrite occurs.

The outer review executes only reviewed fixed package scripts with the existing interpreter, -I -S -B, bounded captured streams and 30-second child deadlines (20 seconds for origin probe). This disables site initialization in those generated children; separate import-origin child confirms expected package path and site-disabled flags. It is not an OS network or process-tree isolation guarantee, dependency uninstall/installation, proof of all packages' contents or arbitrary source safety. The extraction and exact readback are byte-bounded, not a hard wall-clock resource guarantee. Other Python versions, architectures, source revisions or future package contents require explicit separate review. Comparison rechecks exact known commitments, not remote attestation or prior process-history authentication.

## Actual repeated source-only observations

Two independent local builds from the exact corrected historical Git revision 1666b76a1ddc6c335d3f6688782925d2750afbb0 yielded the same 23,831,953-byte archive SHA-256 25a6ddcdf25d0125961ba9f4b637061986bb91592aef61b187fba058b715263e. Complete no-Git source extracts each contained 2,099 files and 23,188,246 logical source bytes, inventory 1b8b1d16dd57d946793152067ac8abc954f9df5596643ab592781a6e569331fd and complete extraction marker content commitment 36a680688b3b65a8e3a87f3826fdaa9ec5770a300da20adf0750f1d680a813fc. The package verifier still found no standalone license file; no commercial redistribution clearance.

Two independently fresh actual Windows observations and two independently fresh Linux observations each ran the extracted source's own fixed site-disabled package scripts, with all flags/origin checks true, exact before-and-after source and original ZIP checks. Linux used only an already existing Python image, no pull/no network, read-only source/ZIP mounts, per-run disposable writable tmpfs for exact POSIX source mode preservation and separate output for each observation. Existing Docker configuration and other containers were unaffected.

| Evidence | SHA-256 | Bytes |
|---|---|---:|
| Windows package observation | 7a15955a18d87058191efc8e96e233a59d1bf835bf4d44bd420c35686a0ec14b | 2152 |
| Linux package observation | 326a6879b1d72065fa86946d55ddb336a9d85a12bac666bff35fa192139e662a | 2151 |
| Exact package comparison | 29cfc5ef01c0e716aa34e1d2070de11a19679d9d7757227f81552474ee1bd40a | 2331 |

Each run reproduced the existing frozen dry review 0e9b542949536c8c982aaba3840535d8a4ba183c4734d8121e79bdcc4f215a72 and passing generated suite 354ee3b850025b9b6717be9ec28d60941fb9888f0439ecf3ff04c2eef17361e2, with two positives/two expected negatives, 19 native output files, 28,519 logical native bytes and seven generated dispatch attempts. Each platform's numerical observation reproduced its prior exact pin (Windows 664397bc9046aa641a4d541ffab7247d2caed13a3601d8dd07b7aebaeb9870bb; Linux 7af04a573026ae1ba7e2f76c6e5ed96096958e55ce2113531829765a9a3b5566) with 208 label cases plus 208 low-context controls and all five prior native receipt variants. The two reversed-order actual comparisons matched exactly; separate pinned CLI verification returned true.

18 focused portable tests passed. They use a real small synthetic archive with controlled generated result fixture, actual isolated no-site import origin child, wrong revision/archive/inventory, unsupported runtime, changed source after scoring, same declared runtime, resealed origin/numeric/suite/authorization claims and no-overwrite refusal controls. These unit controls are separate from the four actual full source-package executions above. Ruff passed. No historical source archive, frozen expected baseline, existing generated fixture, actual customer data, external services, fees or trading was changed.
