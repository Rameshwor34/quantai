# B92 — Integrated 1,434-case expanded review and leakage regression

Local tested review revision `46181d370d886c93b52dfebf848c295804a8be13` (B91), main
`4815a803f655e1b7cfab3efed100d0e04d036694`. Extends B88 (1,323 cases) after B89
credit migration and CLI fixes, B90 actual Census taxonomy bridge and generated versioned
exposure comparison, and B91 intrabar ambiguity bounds. No model weights acquired,
dependencies or lockfile altered. The restored private CPU runtime is unchanged and not
fully CI-lock-equivalent.

Exact local selection: 55 added/modified top-level test modules relative to main, plus all
existing mandatory leakage cases:

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
PYTHONPATH=src OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q "${files[@]}" tests/leakage --junitxml <private-path>
```

**1,434/1,434 unique cases passed in one actual integrated run** (1,408 changed-module cases
and all 26 mandatory leakage cases including LSTM). Zero errors, failures, skips or
deselections. JUnit elapsed 345.468 seconds. Independent count of distinct case identities
and leakage cases from XML; this is not a sum of overlapping prior focused tests. Existing
AnyIO warning preserved. JUnit SHA-256
`6c0bd3e88ab52b3b4edfc0bed7e3054cba13f2b484e416b5dc43f8da99b1abdb`.
Ordered selection SHA-256 `5f7a4f07826b49389bd5141bdb9ea06c71d61a0e4af21da525e07615ad586b2e`.
Full repository Ruff clean.

Gitleaks 8.24.3 scanned 62 first-parent review commits, approximately 1.95 MB,
exit 0, no leaks. Log SHA-256 `784d784a978df624426c09cc4bfc1d21771e8e4579fbaab1dff53c45aaad7b84`.
All 323 public data artifacts independently passed their pinned byte receipt and catalogue
verification, snapshot SHA-256 `ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418`.
The verification output is explicitly the committed public demonstration, not financial validity.
Public data diff against unchanged main is empty. No actual market execution, customer
validation, licensed data claim, campaign rerun, main merge or deployment. Q014/Q293
retain their prior states; all 320 audit dispositions unchanged.
