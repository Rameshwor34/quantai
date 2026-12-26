# Private generated results handoff: backup and restore without execution

The selected pilot launcher already reproduces native demo outputs and verifies their original inputs. This additional task preserves **only those generated demonstration outputs** so a founder can safely move or recover the local demo folder without rebuilding software. It contains no source checkout, dependencies, actual user inputs, market history or customer data. The generated job example backup is retained as opaque existing demo output, not unpacked or executed. There is no external release permission.

**Build** requires original independently pinned request, scope, launch completion, explicit selected lane set and trusted exact full Git commit. It first replays the existing launcher against the original complete directory, rechecks the fixed inventory and native digest commitments, then creates a fresh canonical stored ZIP with one fixed private handoff descriptor.

```bash
python -I -S -B scripts/backup_private_pilot_outputs.py build --repo . --revision TRUSTED_COMMIT --request REQUEST.json --request-sha256 REQUEST_PIN --scope-dir SCOPE_DIR --scope-sha256 SCOPE_PIN --lane return_audit --launch-dir GENERATED_DEMO --launch-sha256 LAUNCH_PIN --archive artifacts/demo-results.zip
```

Use `--lane return_audit --lane risk_arithmetic` only for an admitted dual-lane scope. Record the returned archive digest and existing native launch digest separately. Archive path cannot be inside the retained demo inventory. No ZIP output is overwritten.

**Verify, recover and check locally** using the trusted script, no repository-source replay, no network or installation required for these stages. They check independent archive and launch pins, fixed member allowlist, strict declared scope, canonical ZIP bytes, size and native manifest digests. They do NOT prove authentic source/workflow replay; report explicitly says `current_source_replay_verified=false`.

```bash
python -I -S -B scripts/backup_private_pilot_outputs.py verify --archive artifacts/demo-results.zip --archive-sha256 ARCHIVE_PIN --launch-sha256 LAUNCH_PIN
python -I -S -B scripts/backup_private_pilot_outputs.py restore --archive artifacts/demo-results.zip --archive-sha256 ARCHIVE_PIN --launch-sha256 LAUNCH_PIN --output artifacts/recovered-demo
python -I -S -B scripts/backup_private_pilot_outputs.py verify-restored --archive artifacts/demo-results.zip --archive-sha256 ARCHIVE_PIN --launch-sha256 LAUNCH_PIN --output artifacts/recovered-demo
```

Restore only creates a fresh ordinary flat directory with the original demo files; no `extractall`, scripts, commands, nested archive expansion or automatic browser loading. Native completion is written last. Partial output is not accepted. To independently check strong replay of recovered bytes, invoke the original `launch_selected_private_pilot.py --verify-sha256 LAUNCH_PIN` with the same original source/request/scope and the recovered folder. A repinned fabricated archive cannot establish provenance without that independent source check. Keep the ZIP, all pins, generated numerical examples and results local until separate rights and owner review; no buyer acceptance, commercial release, actual trading, valuation or customer data permission.
