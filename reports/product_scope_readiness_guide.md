# Private installation-free product scope and dependency handoff

The verified portable return trial and the optional full stack are deliberately different.
The existing 45-file archived generated trial requires only standard-library Python with
the fixed isolated launcher. This tool independently re-verifies its retained output first,
then probes a **specific current committed source revision**, not assuming the older
archive proves the current full product can run.

```bash
python scripts/probe_product_scope_readiness.py \
  --repo . --revision REVIEWED_CURRENT_COMMIT \
  --archive-revision EXACT_OLDER_TRIAL_COMMIT \
  --archive artifacts/current-return-trial.zip --archive-sha256 ARCHIVE_PIN \
  --extraction artifacts/current-return-extraction --completion-sha256 TRIAL_PIN \
  --support-dir artifacts/current-return-support --support-sha256 SUPPORT_PIN \
  --static-root apps/web/out --output-dir artifacts/product-scope-readiness
```

The current Python lock and project are independently read from local Git. Only relevant
declared direct package metadata is observed, with exact pinned version, installed version,
range and exact-lock status separately. The optional Python lanes run only fixed tiny
synthetic arithmetic: NumPy/SciPy solve and pandas/Polars/Arrow/in-memory DuckDB
(the connection forbids external access and automatic extension install/load),
scikit-learn CPU linear fit, and a tiny CVXPY/Clarabel convex problem.
No full research model training, LightGBM import/artifact loading, Torch/GPU or graph
execution, Matplotlib rendering, provider fetch or network service is attempted.

The generated API lane independently materializes the exact current committed core source,
reviewed local factory modules, and eight fixed synthetic fixture files in fresh temporary
scratch. It constructs the factory OpenAPI and performs direct expected-response generation
for its four synthetic families; it does not start HTTP, import the public app, or read
historical data. Child probes have a process socket/child-execution audit guard, fixed
80-second timeout and bounded thread settings; these are narrow trusted local probes,
not a sandbox for arbitrary external software. No packages installed, modified or upgraded.

Node runtime and installed npm name/version metadata are observed separately using the
existing exact lock auditor. No npm package code, install or build is run. Existing static
export files are checked against exact current committed route declarations and public data
receipt using the native bounded inventory validator. This reads files only; no server,
browser, build, hydration, network or proof of source build provenance follows.

Each lane is classified as generated probe passed with exact direct metadata, passed but
lock drift remains, failed/unavailable, or metadata-only/unprobed. Passing tiny operations
does not prove transitive dependency completeness, supported target hardware/GPU,
full feature behavior, vulnerability status, source authenticity or rights.

## Actual example observation (owner laptop, generated-only)

On current reviewed commit 1666b76a1ddc6c335d3f6688782925d2750afbb0 and the separately
verified older generated archive 0afeaecfffe7f83819e86d6c946c50248529ba7b:

- Tiny numeric/tabular, CPU sklearn and convex solver probes passed with exact direct
  selected metadata. No actual market input or full model was used.
- The exact current generated API factory schema and four synthetic expected-response
  families passed. FastAPI installed metadata 0.168.1 differs from current lock 0.168.3;
  a passing miniature probe is not lock conformance or public API readiness.
- Torch metadata 2.15.0+cpu differs from lock 2.16.0; Torch graph/GPU and LightGBM
  paths were intentionally not executed. Current dependency security and use scope require
  separate review; no automatic upgrade.
- Node v24.17.0 and npm locked inventory: 148 positions, 113 exact installed metadata,
  3 optional absent, 32 incompatible-platform optional absent on Windows. Metadata is
  not code authenticity or a full build.
- Existing static route/public data inventory matched 41 routes, 518 files, 15,833,877
  logical bytes; artifact inventory digest is distinct from Git build provenance.

The actionable plan is to use the verified narrow generated standard-library trial now;
keep optional stack work gated by direct drift and transitive advisories, source/runtime
QA, separate source-build provenance, rights and actual authorized evaluator needs.
No source/installed version changes, spending, deployment or external sharing occurred.
Retain the printed report pin privately. Verify current observations using the same
arguments and `--verify-readiness-sha256 READINESS_PIN`; if current runtime or artifact
inventory changed, the historical record cannot be silently reused. Create a new local
report instead. No customer acceptance, production capacity, security certification,
commercial valuation, permission to share or trade is established.
