# B73 — Integrated local verification after signed derivatives and CI portability repair

At review revision `92183a91c63eb3f5990eea78864a974f74c35728` (B72)
and main `4815a803f655e1b7cfab3efed100d0e04d036694` the cloud runtime
had been restored without the previously installed optional/project
dependencies. Recovered the existing locked CPU and portfolio solver
dependencies in the isolated private venv. No repository lockfile,
test selection, assertions, source model, campaign or deployment was
changed for this recovery.

## Actual environment recovery

The official CPU PyTorch and PyPI downloads gave exact matching SHA-256
bytes for the four packages already documented in
[B66](financial_review_secret_scan_and_regression_b66.md):
torch 2.16.0+cpu, filelock 4.6.1, fsspec 2026.9.0 and NetworkX 3.7.
Polars 2.2.0 and its runtime 2.2.0, requests 2.34.2 and urllib3 2.8.1
were also restored at the pinned project CI versions. No model
weights downloaded or CUDA use.

The initial actual collection failed on three review modules
(counterparty recovery, conditional GARCH and shared volume) because
CVXPY was missing. The aborted JUnit SHA
`82a179814dfc55a1bcdc17a88f137d506be333261e0518a0e5fc135da5c1253e`
is retained locally. Restored existing constrained CVXPY 1.10.0,
CLARABEL 0.11.1, HiGHS 1.16.1, OSQP 1.1.3, QDLDL 0.1.9.post1,
SCS 3.4.0 and Jinja2 3.1.6 in the same isolated venv; verified that
CVXPY imports and recognizes CLARABEL, SCS, SCIPY, HIGHS, OSQP.
No tests were removed. The test selection did not exercise other
optional capabilities (e.g. Jinja2 templating); the current base
runtime is not a fully lock-equivalent environment.

Actual local Python 3.12.16; torch 2.16.0+cpu, NetworkX 3.7,
Polars 2.2.0, requests 2.34.2, NumPy 2.3.5, pandas 2.2.3,
SciPy 1.17.0, PyArrow 25.0.1, sklearn 1.8.0, CVXPY 1.10.0;
CUDA unavailable. OMP and MKL threads limited to one. All local
downloads/wheels and raw receipts remain outside the repo.

## Exact integrated result

Selected every added or modified top-level review test module relative
to current main and the entire existing mandatory leakage suite:

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q "${files[@]}" tests/leakage --junitxml <private-path>
```

**869/869 passing in a single actual run**, no failures, errors, skips
or deselections: 843 tests across all 40 changed review modules plus
all 26 mandatory leakage cases including LSTM. Unique case IDs: 869.
This is not an addition of overlapping earlier counts. JUnit duration
113.404 seconds; isolated final JUnit SHA
`6deddf74050f3d68b09c578e49e0d539d7284b9249ce77aef13751611a1293a1`;
ordered 40-file selection SHA
`ac8181dcdebf07e03367de8ee0b16b3aa89fbd3a894dfa38cf413f801154c646`.
Full repository Ruff passed. The existing AnyIO deprecation warning
is retained. Gitleaks 8.24.3 with existing exact narrow public-hash
allowances scanned 43 first-parent review commits, zero findings.
All 323 public JSON artifacts remain byte-identical to main; verified
using `git diff --exit-code origin/main HEAD -- apps/web/public/data`.
No historical portfolio campaign, target holdout, source dataset,
deployment or headline result reran.

Hosted state: B68
[CI run 52201934843](https://github.com/Rameshwor34/quantai/actions/runs/52201934843)
passed all required jobs, deployment skipped. B69 and B70 failed the
same new over-broad whole-report assertion (B72 records correction).
B72 [run 52206425748](https://github.com/Rameshwor34/quantai/actions/runs/52206425748)
had web-build and secret scan passed at local receipt time; lint-and-
test still in progress. The local 869-case result is distinct from
the complete hosted job.

Q014 remains scoped generated membership/leakage evidence and Q293
remains partial local compatibility/receipt evidence, no actual
customer acceptance, deployment SLA, market validation or full
runtime lock equivalence. All 320 earlier dispositions unchanged.
