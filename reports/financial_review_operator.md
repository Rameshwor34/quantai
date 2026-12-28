# Private finance review operator

Audit Q286, Q289, Q299, Q300. One installed-package command exposes
six independent financial models without reimplementing their equations.
The operator explicitly selects kind and supplies an independently retained
SHA-256 of the exact local input. Input is bounded, strict JSON, local regular
file only, with no arbitrary source execution, uploads or dynamic module
names. The returned native report retains its original semantics and withheld
fields, with a new envelope binding the input bytes and canonical native
report. A hash is not a rights grant, provenance authentication or financial
certificate. The output is private; no automatic report upload or persisted
public dataset.

Supported kinds: horizon-risk, factor-stress, liability-gap, option-chain,
cross-market-fund and perpetual-economics. Example from a reviewed checkout:

    quantai finance-review --kind horizon-risk --input scripts/fixtures/financial_horizon_risk_synthetic.json --expected-input-sha256 fc3e4f20574a2305fbcf260a082e09b5a70f92c149c270d310aca78004a99037

With the repository source on PYTHONPATH the equivalent entrypoint is
python -m quantai.cli. For a fresh wheel, package build and dependency
installation remain separate. No actual installation acceptance or data
rights clearance is implied.

In the integrated worktree, each of the six actual command routes executed
on its own pinned fictional fixture; five previously saved native JSON
results matched the wrapped model result exactly after removing the preexisting
script-level input digest. The option-chain result was admitted separately
with its native canonical hash. An incorrect input digest was rejected.
A normal report explicitly denies actual execution, commercial clearance and
external release authority. Scoped Ruff passed; no new tests added.

The operator is not a single investable multi-asset strategy. Inputs across
these profiles are disjoint and should not be combined into a return,
portfolio valuation or performance claim. Complete rights-cleared data,
independent reviewer validation, supported platform/install/security
assurance and external integration remain unresolved.

## Actual installed-wheel acceptance (2026-12-28)

The wheel built from exact review revision `fd3f0b95b8bfe67d9eea6d6039d20a238a174454`
(SHA-256 `1d52ac1257e3628a4449db515428d63721da1c59b5ba6d4636bfef0b7c4a98cc`)
first encountered a missing CVXPY dependency in the preexisting cloud Python.
No dependency or numerical smoke success was claimed. In a disposable virtual environment
with the eight recorded exact CPU dependency versions from the supported constraints, the
existing direct-wheel numerical/CLI smoke subsequently passed. The verified wheel was then
actually installed using pip with no index, no dependency changes during installation and
no editable source substitution. All 589 source Python module bytes matched exact Git blobs
and the installed files; doctor and each of six actual installed console commands were
executed from a temporary working directory, compared to source execution under the same
runtime and verified byte-bound result identity. All six incorrect input pins were
rejected and no financial/commercial/release authority was asserted. Exact wheel, input,
result and runtime metadata are in `reports/installed_finance_wheel_review.json`.

The reusable `scripts/verify_installed_finance.py` requires a real virtual environment, the
exact wheel SHA, exact source module inventory and pinned synthetic fixtures, not a source
checkout import dressed up as an install. Hosted CI now independently builds and installs
the wheel in a disposable environment reusing its existing locked CPU dependencies and
runs this gate; CI rerun pending. The local evidence covers eight dependency versions and
six operations, not a fully resolved dependency set, Windows/macOS install, physical
device operation, independent financial confirmation, customer data/rights, support SLA,
licensing or release permission. All Q286/Q289/Q299/Q300 statuses remain partial.

Hosted a855 run 52250049785 reached the new wheel gate and failed at build receipt creation, not six-case financial execution: the runner had no installed `wheel` distribution metadata although its setuptools build completed. The required CI gate now explicitly installs the observed builder version `wheel==0.48.0` before building. Local installed-wheel evidence is unchanged; the hosted complete installation and six-case verification remains pending.
