# Local no-install remediation decision: runtime drift versus historical advisories

This targeted private review addresses four concrete optional-stack blockers discovered
during the actual feature-specific readiness probe. It does not re-run model training or
install, change, download, refresh pins, deploy, contact any registry or claim current
security. It independently reads the current exact Git lock and project, observes only
four relevant installed package metadata versions, rechecks the prior scope's committed
declarations and exact generated API source/fixture inventory, and replays retained
historical advisory and registry-candidate records offline. A matching older source and
metadata identity does not convert the earlier generated probe into a new runtime test.

Use the privately retained exact files and independent pins from the previous scope,
declared OSV query capture/detail/report, and registry candidate capture. The old captures
were obtained via authorized official public evidence; this review never refreshes them.

```bash
python scripts/review_runtime_remediation.py \
  --repo . --revision REVIEWED_CURRENT_COMMIT \
  --scope-file LOCAL_OLDER_SCOPE.json --scope-sha256 SCOPE_PIN \
  --bom HISTORICAL_BOM.json --bom-sha256 BOM_PIN \
  --capture HISTORICAL_OSV_CAPTURE.json --capture-sha256 CAPTURE_PIN \
  --details HISTORICAL_DETAILS.json --details-sha256 DETAILS_PIN \
  --report-dir HISTORICAL_REPORT_DIR --report-sha256 REPORT_PIN \
  --candidate-capture HISTORICAL_REGISTRY_CAPTURE.json --candidate-capture-sha256 CANDIDATE_PIN \
  --output-dir artifacts/runtime-remediation
```

Actual local metadata on reviewed commit bf3feeae360a93cdd67176f14347511a10bf4e3c:

| Target | Lock | Installed metadata | Declared role | Decision |
|---|---|---|---|---|
| FastAPI | 0.168.3 | 0.168.1 | direct | Range met, exact lock drift; previously generated API smoke passed but locked candidate not runtime-proven. |
| Torch | 2.16.0 | 2.15.0+cpu | direct | Range met, exact version and wheel variant drift; optional graph/GPU lane unprobed. |
| LightGBM | 4.7.0 | 4.7.0 | direct | Exact metadata, historical advisory match; vendor patched release not established by captured review. |
| Pillow | 13.0.0 | 13.0.0 | transitive lock | Exact metadata, historical advisory match; vendor-designated 13.1.0 returned not found at prior official registry capture, candidate not downloaded/installed/runtime tested. |

The earlier generated API source closure (52 source/fixture files) exactly matches the
current committed closure, historical project/lock bytes are unchanged, and FastAPI,
Torch and LightGBM installed-version identities match the older scope. The prior API
probe is therefore linked to matching source and version metadata but **not re-executed**
in this remediation decision. Torch was not executed in the historical scope either.

The historical declared OSV snapshot was independently reconstructed from its trusted
Git BOM and retained exact raw query/detail captures. It returned no matches for the
then-declared exact FastAPI 0.168.3 and Torch 2.16.0; this is **not** evidence for installed
0.168.1 or 2.15.0+cpu, which were not among those historical exact queries. The snapshot
returned one package-version advisory match each for LightGBM 4.7.0 and Pillow 13.0.0.
Counts are version/advisory records, not proven exploitable or unique vulnerabilities.
No current advisory status, current registry availability or safe/clean status is inferred.
A generated smoke pass cannot clear a historical vulnerability or prove the locked candidate.

Preserve the existing environment and lock. Only after separate authorization, obtain
current exact-version advisory/registry evidence, decide the intended supported CPU/GPU
wheel, verify compatible candidate artifacts, then validate in a separate isolated runtime:
FastAPI exact OpenAPI and generated response contract plus actual middleware/transport and
error regression; Torch CPU/graph and GPU only if required. LightGBM and Pillow require
specific vendor remediation evidence before candidate testing; do not import untrusted
model/image/font artifacts or assume a training-only boundary establishes security.
Do not rewrite the lock to hide drift. The narrow generated standard-library trial has
separate evidence and does not depend on these optional lanes.

The report and actionable Markdown plan remain private. Retain the printed remediation
pin separately and repeat the command with `--verify-remediation-sha256 REMEDIATION_PIN`
to recompute exact current metadata and captured-evidence source integrity. Changed metadata,
source or report requires a fresh review, not historical evidence overwrite. No customer
data, real trading, deployment, rights/legal clearance, security certification or paid service.
