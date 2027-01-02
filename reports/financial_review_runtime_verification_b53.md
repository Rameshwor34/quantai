# B53 — restore the pinned CPU test runtime and reverify the review branch

The [B51 integration record](financial_review_integration_b51.md) and [B52 data-source record](financial_monthly_partition_archive.md) correctly retained their original failures: a missing PyTorch import for one mandatory LSTM leakage test and a missing NetworkX import for one legacy synthetic-data test. The latter was resolved in the B52 isolated venv using its exact lock. This is a separate evidence update; the historical failure receipts are not rewritten. No feature, market result, dependency lock, CI policy, test assertions or live deployment changed.

## Exact scoped runtime recovery

At the verified review baseline `bc2719df5b67c49ee789b0698d27118b4a7de5f6` (main `4815a803f655e1b7cfab3efed100d0e04d036694`), the private cloud venv lacked torch, filelock and fsspec. From the official CPU PyTorch wheel index and public PyPI, obtained the already locked binary versions, no dependency upgrades, no external service credentials, no model-weight download or GPU use. These are exact existing repository constraints, not new product dependencies or a vulnerability-remediation claim. Wheels were installed in the private cloud verification venv using `--no-index --no-deps`; NumPy and other existing libraries were left in place. The previously installed NetworkX 3.7 remains.

| Dependency | Exact installed version | Downloaded wheel SHA-256 |
|---|---|---|
| torch CPU | 2.16.0+cpu | `3fbb45061f100b1ecc181ae0f4cae84f485569b51b59d069dff1127e2afb199e` |
| filelock | 4.6.1 | `0f1ee9110f1af1516e3261b747b6b0e37329f441130399837c305e1d1344a091` |
| fsspec | 2026.9.0 | `8dd6e646e99ea382bd85f97a45e6b526a442d79423a7dc673f1e2756d05fcb5f` |

The CPU torch import succeeded, CUDA unavailable as intended, basic CPU tensor operation returned the expected result. This does not establish a complete lock-equivalent runtime; the cloud venv retains NumPy 2.3.5 (different from the CI constraint 2.5.5), among other differences. No wheel bytes are stored or redistributed in the repository. Source and runtime version proof are separate from security, data validity or profitability.

The exact previously blocked existing case was rerun unmodified with bounded OMP/MKL thread counts:

```bash
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q 'tests/leakage/test_universe.py::test_out_of_fold_scores_exist_for_members_only[lstm]'
```

It now passes. This is a generated membership/OOF leakage test under the actual installed pinned CPU runtime, not evidence of an independent historic equity cohort, financial prediction quality or performance of the user's laptop. No test skip or skip-policy change.

## Integrated selection

Select every added/modified review test module relative to actual current main and **all** mandatory leakage tests, no deselection. The test run is distinct from the 369-case scoped B51 rerun and the source/partition-focused 129-case B52 suite; overlapping passes must not be added as unique tests. The previous main's hosted CI remains a different commit.

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q "${files[@]}" tests/leakage --junitxml <local-junit-path>
```

**411/411 passing** in one actual local integration run: 385 tests across 23 changed review test modules, and 26/26 existing mandatory leakage tests. Zero failures, errors, skips or deselections. Wall-clock pytest JUnit duration 171.419 s. Full repository Ruff clean. One existing AnyIO deprecation warning remains. That includes the now-passing LSTM test and all new monthly partition cases, so do not add previous overlapping counts.

Exact unchanged LSTM standalone JUnit SHA-256 `fd3cac2247a352927cbfbba294e3413b9b59479787aaf5951bdfa23af4948674`; integration JUnit `48a904d028bb795217428a9a11f5550ce79fa7f6eee22607ffd4f8f733688249`; ordered test-module selection file `e7ed31de8fceb06eb415064114570cf3015eee12251083444018848739aaf630`. Logs and wheels remain private local files, not repository fixtures. Exact local runtime Linux x86_64, Python 3.12.16, torch 2.16.0+cpu, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, sklearn 1.8.0, PyArrow 25.0.1, NetworkX 3.7, setuptools 84.2.1; torch intra-op thread count 1, CUDA unavailable. Not full project test suite, exact lock-matched CI or an independent reviewer signoff.

This resolves the **two observed local missing-dependency blockers** from the prior verification runs. It does not replace hosted CI for the exact new review revision, validate every project test, prove that every leakage path is eliminated, or establish actual historical security memberships, market outcomes or commercial readiness. Q014's generated membership proof remains scoped; Q293 gains a concrete verified local runtime recovery.
