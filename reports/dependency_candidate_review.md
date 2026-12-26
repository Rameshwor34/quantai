# Dependency candidate gate: Pillow and LightGBM (M1969–1976)

This is a bounded release-availability review and compatibility baseline, not a vulnerability fix, reachability proof, production clearance, or a package update. No paid services, deployment, installation, lock rewrite, development/nightly build, external model artifact loading or historical evidence mutation.

## Exact observed dependency distinction

Review started from Git 5bc90d5. The exact working pyproject and lock remained unchanged throughout the candidate check, SHA-256:

- pyproject.toml: `4eaa0631b1fdd3154615ca8a92c88b3d93d03184304d33d6b1ff5335b8b0aefe`
- requirements.lock: `98dea7803a5c0d4ae7a319c0e5f326636d6a6e0555476557cf7dd7de6a3b9065`

The lock contains Pillow 13.0.0 through Matplotlib, not a direct root runtime declaration. Matplotlib 3.11.2's installed distribution metadata requires Pillow >=9. LightGBM 4.7.0 is the lock's direct runtime package (declared LightGBM >=4.3). Existing Python 3.12.10 AMD64 Windows environment independently reports installed versions Pillow 13.0.0, LightGBM 4.7.0 and Matplotlib 3.11.2. The role statement concerns these reviewed declarations and installed metadata, not a complete installed dependency graph.

## Pillow: the vendor patch is not yet an installable release

The authoritative [Pillow GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) lists 13.1.0 as the patched version. The existing OSV detail has no fixed range event: preserve that source discrepancy, do not change the historical advisory evidence. The vendor's [13.1.0 release notes](https://pillow.readthedocs.io/en/latest/releasenotes/13.1.0.html) explicitly mark it unreleased, and its [release cadence](https://pillow.readthedocs.io/en/latest/releasenotes/index.html) lists January 2 as a normal quarterly release date. [Official PyPI Pillow](https://pypi.org/project/pillow/) still lists 13.0.0. The expected release cadence is not a guarantee.

Independent live, fixed public official registry metadata checks, 2026-12-26 08:59:32–33 UTC:
- exact candidate https://pypi.org/pypi/pillow/13.1.0/json: HTTP 404, 24 bytes, SHA-256 `b82014934f66beeb9e05a37f65357c4b50db0349d25d68d818ed0319dd4feb40`;
- exact baseline https://pypi.org/pypi/pillow/13.0.0/json: HTTP 200, 82822 bytes, SHA-256 `e6483bc523d9733e48f8f93fac998afa1db6feab6c3ed63d04bf595d11fed7fe`;
- current lightgbm registry https://pypi.org/pypi/lightgbm/json: HTTP 200, 169179 bytes, SHA-256 `fe8f9750ae7b9360de304179efed807c3b00f5f16f3890edee341744c5312be0`, latest version 4.7.0.

These were bounded metadata GETs, no credentials, redirects, package download or install. Private exact raw responses and capture record are intentionally kept outside the repository. Capture record SHA-256 `c5f9064c0248f6c4373fef993a81363d7ba7550b887d3d604687d524b69f45fe`.

**Candidate status: unavailable at this capture.** No compatible candidate wheel is present; therefore no candidate-specific compatibility test is possible. Do not substitute an unreleased source build or nightly, silently install 13.0.0 again, change the package name, or present the baseline smoke as a test of the fix.

Offline candidate gate recognizes a future exact Windows CPython 3.12 AMD64 wheel only if the official fixed-version registry metadata identifies the exact package/release, unyanked bdist_wheel, compatible Python requirement, official files.pythonhosted.org origin, size <=16 MiB and valid published digest. Metadata admission is not downloaded wheel verification. If the stable official release becomes available, separately capture the release metadata; download only the exact wheel, verify its expected SHA and byte bound, inspect its metadata and dependency constraints, install no-deps into a separate isolated candidate target/runtime, run baseline-compatible generated tests and full required regressions, renew advisory review against the actual resolved graph, and review historical replay impact. Never alter the active venv or frozen historical lock without separate approved migration. No automated package downloads or installs are performed by this offline tool.

The scoped committed source search found no direct production PIL import or ImageMath call; Matplotlib report generation uses locally generated figures. This reduces known exposure in the reviewed code but cannot establish that the vulnerable Pillow pathway is absent in every optional workflow or dependency. Do not add untrusted image processing while the candidate is unavailable.

## LightGBM: no established patched release; preserve narrow training-only scope

[GHSA-fhjh-xqqj-cjf5](https://github.com/advisories/GHSA-fhjh-xqqj-cjf5) identifies affected versions through 4.7.0 and no patched release, involving untrusted model artifact parsing and feature-contribution prediction. [Official LightGBM PyPI](https://pypi.org/project/lightgbm/) and the captured current-version metadata agree on 4.7.0. No arbitrary replacement or nightly is supported.

The two reviewed production callsites, src/quantai/backtest/models.py and src/quantai/btcx/models.py, instantiate new in-memory LGBMRegressor/LGBMClassifier estimators, fit recorded arrays and call ordinary predict/predict_proba. No external trained-model file/string admission or SHAP/contribution prediction is currently supported. Existing code and pinned historical results are not modified.

A fail-closed static review guard checks the explicit source/API/script Python tree for newly introduced direct/dynamic LightGBM import patterns, known model loaders or contribution-related keyword patterns, escaped known aliases, and changes to the two reviewed constructors or fit/prediction call signatures. Unreviewed patterns fail regression tests and require a human security review; it is not a runtime sandbox, complete AST security analyzer, or evidence the advisory is unreachable. Dynamic dispatch, dependencies, native internals and non-Python surfaces are outside its coverage. The actual read-only source scan found zero flagged patterns across 580 scoped Python files and two expected reviewed callsites. Do not accept external artifacts or expose feature contribution inference until a separately reviewed mitigation/vendor fix and testing establish an acceptable boundary.

## Offline reproducible review and baseline smoke

CLI (private captures from fixed endpoint checks; no network):
```text
python scripts/review_dependency_candidate.py --repo <checkout> --pyproject-sha256 <pin> --lock-sha256 <pin> --capture <private-capture.json> --capture-sha256 <pin> --write-review <new-local-review.json>
```
Verify a separate result with --verify-review <existing-review.json> --expected-review-sha256 <independent-review-pin>. Never overwrite. Registry captures are independently pinned, bounded and explicit UTC. HTTP 404 known exact Not Found is distinct from unavailable/failed registry observation. Future wheel metadata without candidate testing is explicitly withheld. The output review reports captured status and manifest/metadata commitments, not raw registry bodies, exploit samples, or actual compatibility claims.

Actual two offline CLI reviews exactly identical 2150B SHA-256 `af447fe4b4c86445a231784ec5fea1e65792cd732c40e2d160319844b6072bbb`; independent pinned verifier succeeded. Result candidate_downloaded/installed/runtime_tested all false, LightGBM vendor-patched release unestablished, no security approval.

Focused generated tests 21 passed, Ruff clean. Existing baseline smoke (unchanged installed environment with isolated temporary Matplotlib config/cache) rendered and decoded a self-generated 160×80 PNG via Matplotlib/Pillow, trained in-memory ordinary project LightGBM regressor on synthetic arrays and got 4 finite predictions, trained ordinary BTC-X classifier on generated graph/labels and got 8 finite in-range probabilities. No external model file/string or feature contribution path was used. Two repeat baseline aggregate receipts were exactly identical, 398 bytes SHA-256 `69a22610d2a20ce5d94cbe3c00f891cec9e0b3188c1fd35472c02e48bc8e793c`. This is **baseline** compatibility on this Windows environment; no candidate wheel or cross-platform execution. No crafted exploit input is used.

## Eight meaningful acceptance criteria

1. Pin exact current declared lock and pyproject, distinguish direct vs other lock component and separately observe installed versions.
2. Check authoritative vendor advisory and official release metadata, report missing OSV fixed-event discrepancy without altering frozen evidence.
3. Exact bounded official registry capture with independent digests and explicit availability clock; no alternate repository or install.
4. Fail-closed future compatible-wheel metadata gate (exact tags, Python version, size, origin, published hash) and explicit absence status today.
5. Separate candidate-not-tested from safe generated current baseline compatibility probe, avoiding claims of an unavailable upgrade.
6. Audit actual LightGBM in-memory callsites and require static review of introduced artifact or contribution pathways, not reachability proof.
7. Deterministic private offline candidate review with no-overwrite verify, no raw captures in repository.
8. Adversarial metadata and static guard controls, 21 tests/Ruff, actual repeated candidate-status and baseline receipts, preserve unresolved risk.
