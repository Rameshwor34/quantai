# B84 — Integrated 1,216-case expanded review and leakage regression

Local tested review revision `87f78ff96b1f3b091cf0fb5426cae8894b21d420` (B83), main
`4815a803f655e1b7cfab3efed100d0e04d036694`. This extends B79's 1,069-case integrated receipt after
B80 issuer earnings revisions, B81 FRN auction reconstruction, B82 commodity pool documentary basis, and B83
actual Toyota ADS ratio and dividend basis. Source/economics claims remain limited to each detailed report.
No new dependency download, model-weight acquisition or lockfile change for this run; the restored private
CPU runtime used in B79 is unchanged, not fully CI-lock-equivalent.

Exact local selection from every added/modified top-level test module relative to unchanged main and the
entire existing mandatory leakage suite:

```bash
mapfile -t files < <(git diff --name-only --diff-filter=AM origin/main HEAD -- 'tests/test_*.py')
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -m pytest -q "${files[@]}" tests/leakage --junitxml <private-path>
```

**1,216/1,216 unique cases passed in one actual integrated run** (1,190 cases across 49 changed modules,
and all 26 mandatory leakage cases including LSTM). Zero failures, errors, skips or deselections.
JUnit duration 181.083 seconds; unique case identities independently counted from XML. This is a single
test execution, not the sum of earlier overlapping focused results. Existing AnyIO warning preserved.
JUnit SHA-256 `ed77a2d3274f49c666b1d271acf4323d967cbba4a1046617bdaa5a995ec60178`.
Ordered selection SHA `50ea80cb0c4cfffa32e1974e98d5778c4bb6ee97e85864fe47150348e8e2ff80`.
Full repository Ruff clean.

Gitleaks 8.24.3 with unchanged narrow policy scanned 54 first-parent review commits, 1.76 MB, exit 0
and no leaks; log SHA `aee411734bdb3183303cafcbad9cdea129cae3e12cc4913ad71f08816b3daca3`.
All 323 public data artifacts remain byte-identical to main; historical campaigns, targets, deployments,
public data outputs and main are unchanged.

Hosted B80 and B81 all required jobs green, deployment skipped; B82 web and secret scan green and unit
job pending at local receipt; B83 hosted result separately observed. No main merge or deployment.
This is an engineering receipt, not proof of independent market truth, licensed data, actual customer
acceptance or backtest profitability. Q014/Q293 remain their prior states, and all 320 audit dispositions
are unchanged.
