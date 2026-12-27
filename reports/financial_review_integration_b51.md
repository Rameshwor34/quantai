# Review-branch integration verification and isolated-source CLI repair (B51)

This is an engineering integration check, not a financial-validity result or complete hosted CI. At the remote B50 revision `c760ad6f2b01aec052e73757e240ee3714c29a60`, main was independently at `4815a803f655e1b7cfab3efed100d0e04d036694` (its push CI run 117 completed successfully). No main modification or deployment. Compare all 21 newly added test modules between main and review, together with the **unchanged** leakage suite. The run collected 344 new review tests and 26 leakage tests. The original exact JUnit recorded 370 cases, 365 passing, five failures, zero skips/errors. Preserve the failing result rather than declaring all previous tests green.

## Six real standalone CLI import failures, fixed

The existing package-path declaration in pytest config exposes the source inside the parent Python process, but a fresh subprocess does not inherit that Python import path. The following four review CLIs failed in a source checkout without an installed editable package: `ModuleNotFoundError: No module named 'quantai'`.

- `scripts/audit_counterparty_recovery_review.py`
- `scripts/audit_filing_text_admission.py`
- `scripts/audit_garch_conditional_review.py`
- `scripts/audit_pretrained_forecast_boundary.py`

A separate isolated --help smoke of all 20 added review CLIs from outside the checkout found two more affected entrypoints: `scripts/audit_historical_curve_scenario_review.py` and `scripts/audit_historical_joint_factor_review.py`. These lacked the same checkout path bootstrap; their module-level tests passed because they did not exercise the direct source CLI.

Each now explicitly locates its own checkout's `src` directory from the resolved script file and adds it to the import search path before importing the local QuantAI modules, consistent with the other review CLIs. No package upgrade, model, result algorithm, fixture, source data or financial claim changed. The original four existing roundtrip tests now invoke Python with `-I -B` (isolated execution without bytecode writes), verifying reproducible receipts with the documented mode rather than relying on ambient `PYTHONPATH`. All four isolated `--help` calls and 102 tests across those four test modules pass. A new parameterized test exercises all 20 added CLI help entrypoints from an empty unrelated working directory and checks they leave it empty. Full-repository Ruff clean. This was an actual local portability failure, not proof a fully installed CI environment would fail.

## Remaining verification boundary

One pre-existing mandatory leakage test failed at importing the optional runtime dependency PyTorch: `tests/leakage/test_universe.py::test_out_of_fold_scores_exist_for_members_only[lstm]`. Neither the cloud verification venv nor its base Python provides torch. The CI configuration explicitly installs the pinned CPU torch wheel; the code and test remain unchanged versus main. This is an environment dependency blocker, not evidence of LSTM leakage or a passing LSTM test. Cache inspection was unavailable, and no arbitrary dependency installation, unpinned wheel, test change, skip policy change, or claim of full CI was made. Repeat that exact test in the approved complete runtime or hosted CI.

The integration rerun explicitly deselects only this one known-unavailable LSTM test. Example:

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
python -m pytest -q "${files[@]}" tests/leakage '--deselect=tests/leakage/test_universe.py::test_out_of_fold_scores_exist_for_members_only[lstm]'
```

The original full run used the identical selection without deselection. The rerun after the initial four CLI fixes passed **369/369** with one explicit deselection, zero errors/failures/skips (344 added tests + 25 leakage cases). The subsequent two import-only entrypoint repairs and new 20-case help suite were tested separately. This is a deliberate partial-run scope, not the project's mandatory leakage gate or a reason to change CI. Full hosted CI for the current review lane remains unverified; the main run 117 is a separate prior commit. Q293 gains real source-entrypoint failure recovery; no customer support SLA, installed distribution assurance or financial-market evidence is implied.

The original and scoped-rerun local JUnit SHA-256 commitments are respectively `d7127e3803213661acdb16369cadb33d9bb192f54d13e0f176d8d50d5e4a33fd` and `6aeef17273e4a1c21ffcfc086cf8816f9f928f4649be94f9d2dfc765219291e3`. Test logs and local environments are not published. One previously observed AnyIO pytest deprecation warning persisted.

After the additional two source-import fixes, all **41/41** focused tests passed: 20 new isolated CLI help cases plus 21 historical curve/joint-factor module cases. Separate local JUnit SHA-256 `c835c107c1adc1d4e96d3369e37c57ed47eb64388a2856a3693a28772f8273d0`. The 21 focused module cases overlap the prior 369-case integration run; do not add them as unique cases. Across the verified scope there are 389 unique passing test cases (369 plus 20 newly introduced help cases), one explicitly unavailable mandatory LSTM case, and no claim of a single complete hosted CI run.
