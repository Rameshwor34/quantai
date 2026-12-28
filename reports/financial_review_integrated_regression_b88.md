# B88 — Integrated 1,323-case expanded review and leakage regression

Local tested review revision `efcd0add4553b8b83ef25871e738bdeb8d1f6b2c` (B87), main
`4815a803f655e1b7cfab3efed100d0e04d036694`. This extends B84's 1,216-case integrated receipt
after B85 source-rights routing, B86 Federal Reserve FX correction review and B87 enforcement of explicit
cross-role quarantine exclusions. No new model weights, dependencies or lockfile edits. The restored
private CPU runtime is unchanged and not fully CI-lock-equivalent.

Exact local selection: all 52 added/modified top-level test modules relative to main and the entire
existing mandatory leakage suite:

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q "${files[@]}" tests/leakage --junitxml <private-path>
```

**1,323/1,323 unique cases passed in one actual integrated run** (1,297 changed-module cases and
all 26 mandatory leakage cases including LSTM). No failures, errors, skips or deselections.
JUnit duration 207.913 seconds; independent unique identity count from XML. Existing AnyIO warning
preserved. JUnit SHA-256 `f004f58adf7a1103e429714652af9e625a1649d365f8b8fb99e910df5be20124`.
Ordered selection SHA-256 `972311b60972e0a4adef8fe7a8dea99c0bfa3c4fc0a1e29da425c8454ae1051c`.
Full repository Ruff clean.

Gitleaks 8.24.3 with unchanged policy scanned 58 first-parent review commits, 1.86 MB, exit 0
and no leaks; log SHA-256 `8919deb2bb6325c871bc9c022d3b630dfa96ccd55a3ffb27474233865d9d4665`.
All 323 public data artifacts remain byte-identical to main. No main merge, deployment, new customer
validation, market-data license or claim of financial profitability. Q014 and Q293 retain their prior
dispositions. This is engineering verification only; all 320 audit dispositions are unchanged.
