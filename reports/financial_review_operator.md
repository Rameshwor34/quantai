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

### Hosted installed-wheel gate passed; cross-host discrepancy retained

The corrected required gate independently passed in [run 52255728287](https://github.com/Rameshwor34/quantai/actions/runs/52255728287) (artifact [18034345981](https://github.com/Rameshwor34/quantai/actions/runs/52255728287/artifacts/18034345981), independently downloaded ZIP SHA-256 `416159cf52a1109ba226ecb4a1d843492a1bdce69bd0919611532441acc96ca2`, receipt SHA-256 `508b73e2283bfef504810a526b719ee5115f57a714820d498a6543e3adc22963`). Its PR merge checkout and actual wheel differed from the prior local build, but 589 exact source modules reconciled and all six installed operations matched source execution in their respective runtime; all six deliberately invalid input pins failed. The hosted and local receipts each recorded the same eight exact dependency versions and CPython 3.12.16. Five of six result digests agreed exactly; the stipulated option-chain output differed despite an identical fixture pin. This is not evidence of a financial misvaluation or automatically harmless floating-point noise. The actual magnitude and cause remain unknown because the earlier receipts stored only native digests.

The existing exact public synthetic option-chain fixture (SHA `88dce56a5974888a3a02a4cc6c7fd8dab74d38bdd88a88d8528f833e8312d35c`) was independently rerun in a new local disposable NumPy 2.5.5/SciPy 1.18.1 environment; it reproduced the previous local native digest `859a299c1d35ca58301f5c9d82c4562088ded031541d594f80780aa604d8a8dc`, conditional feasible status, six points, total absolute midpoint movement 0.010000000000000009, and all five recorded residuals zero. The hosted digest `4fad2f51dcba708f2e02b7abb5223640e77769fa06a5082aa9af4363c39314de` remains unresolved. The candidate hosted gate retains the full native **stipulated synthetic** report and sanitized BLAS/LAPACK labels/versions only when the exact known public fixture pin matches; no arbitrary input or other model output is publicly copied. This will permit a real coordinate-by-coordinate comparison of economics and residuals without guessing a tolerance or cause. See both machine-readable reviews. No real quote data, independent price calibration, commercial readiness or claim of exact cross-host reproducibility.

### Cross-runtime option-chain difference quantified independently

[e9d hosted installed finance artifact 18034163877](https://github.com/Rameshwor34/quantai/actions/runs/52257849169/artifacts/18034163877) matched the advertised ZIP SHA `daa5f7ef4e61c455c68a848728026caeab888bb3ac212aa43ba02dc286ae805b`. Exact JSON SHA `c73170ab48478dac2de116507ddc8fea7ead14f13545a3e46de9f1f32105be49` is preserved in `reports/installed_finance_option_hosted_detail.json`. It passed all six actual installed/source cases and exposed the fixed synthetic option report, reproducing the earlier hosted native digest exactly. The BLAS/LAPACK labels and versions matched the independently repeated local environment too.

Field-by-field comparison admits **only** ten differences in the two derived annual-IV/total-variance diagnostics across five of six points. Maximum absolute difference `3.3306690738754696e-16`; all quote identities, normalized/native fitted prices, midpoint adjustments, reported objective, statuses and constraints are exactly equal. Both reported objective values are 0.010000000000000009 and all five recorded residuals zero. The separate `scripts/compare_option_reproducibility.py` validates both report digests and the fixed fixture pin, refuses even small non-IV/variance discrepancies, then independently recomputes economics with mpmath 1.3.0 at 80 decimal digits using an erfc-based CDF, not the production float CDF. Maximum independently recomputed grid residual 3.33e-18 on both; maximum IV repricing residual 3.41e-17 local / 5.44e-17 hosted; maximum independently recomputed source/native scaling field discrepancy 4.44e-15 on both. The independent objective is identical, 0.010000000000000033. The two actual report SHA values necessarily remain different. No model rounding or financial data changed.

Machine-readable exact comparison: `reports/option_chain_cross_runtime_comparison.json`, SHA `6b9749483d5161750718e1f6044f1c09e422080653bf7dad1291ca7656e2bcbb`. Two tests passed, including the exact observed difference and deliberate wrong report pin, changed price at even tiny scale, larger IV variation and missing grid. The diagnostic comparison limits are 1e-12 for those two dimensionless diagnostics and 1e-10 for independent numerical residuals, not a general economic or regulatory materiality rule. This resolves the observed fixed synthetic discrepancy economically/numerically, not its precise platform floating-point implementation cause, real chain calibration, customer acceptance, or cross-host byte identity.
