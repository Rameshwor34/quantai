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
