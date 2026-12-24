# CLAUDE.md — agent rules for QuantAI (roadmap project F7)

QuantAI is an **evidence-first quant research platform**. It measures how much of a machine-learning
trading edge survives point-in-time data, purged validation, trading costs and multiple-testing
correction, and whether the answer differs between equities and crypto.
A negative result is a valid outcome. Never tune the story to a preferred answer.

> Research and education only. Not financial advice. No live trading or mining.
> Nepal Rastra Bank prohibits cryptocurrency trading and mining. Keep BTC-X and MineAI as analysis and
> simulation only: no exchange account, wallet, order routing or mining code. Do not market the site as
> trading or investment advice.

## Non-negotiable guardrails

1. **Never upload raw data.** `data/` is local and git-ignored (only `data/manifest.yaml` and
   `data/README.md` are tracked). Never commit `*.csv`, `*.parquet`, `artifacts/`, `.env`.
2. **Never publish Elliptic rows.** Elliptic is CC BY-NC-ND 4.0: non-commercial, no redistribution of raw
   or modified data. Only aggregate metrics and the licence-safe *synthetic* example graph may ship.
3. **No exchange keys, orders, wallets or mining code.** No exchange account, no wallet, no order
   routing, no rig control, no pool client.
4. **Ask before spending or publishing.** No AWS resource is created until the user sees the resource
   list + monthly cost and a US$5 budget alert plan. The GitHub repo is **public** by the
   owner's decision (24 December 2026). Everything pushed is published, so rules 1, 2 and 6 apply to every
   push and the gitleaks scan in CI must pass before a merge into `main`.
5. **Keep folder + Docker use under 10 GB** (hard cap 15 GB). Run `python scripts/size_check.py` (or
   `make size`) before commits that add dependencies or artifacts.
6. **Secrets stay out of commits and chat.** `.env` is git-ignored; gitleaks runs in pre-commit and CI.
7. **Only these AWS services:** S3 (two private buckets), CloudFront, Lambda (+ Function URL), ECR,
   CloudWatch, Budgets, IAM OIDC role. **No EC2, NAT, RDS or SageMaker endpoints.** Tag everything
   `project=quantai`. Region: `ap-south-1` (Mumbai). GitHub Actions deploys via OIDC, no long-lived keys.
8. **Honest reporting.** Label synthetic/simulated numbers as synthetic/simulated. Never present them
   as backtest results on real market data. Report negative results and failures.

## Research protocol (do not weaken)

- **Headline numbers come only from purged walk-forward** with an embargo of about 1% of T. Tune inside
  each training window only (nested split). Freeze the last 18 months as a holdout and open it once.
- **Fit scalers, feature selection and universe filters on training rows only.**
- **Labels** may never cross the train/test boundary; drop train rows whose label window overlaps a
  test window, then drop the embargo after each test window.
- **Every configuration tried is appended to the trial log** (`artifacts/trials.jsonl`, hash-chained).
  DSR and SPA count every trial. Never delete or edit log lines.
- **Six leakage checks must pass in CI** (`tests/leakage`): truncation, canary (planted future column
  caught), shuffled labels (skill ≈ 0), one-bar delay (signal trades no earlier than next bar), cost
  monotonicity (higher fees never raise net return), universe (no ticker trades outside membership).
- **Pre-registered hypotheses H1–H4** live in `reports/preregistration.md`. Do not edit them after runs.
- **Verdict gate:** a headline cell passes only if the fully honest cell also passes DSR and SPA.

## Architecture

Heavy work stays on the desktop; AWS only serves.

```
Desktop\quantai\
├─ apps\api          FastAPI + Pydantic + Mangum (serves stored runs, small optimisations)
├─ apps\web          Next.js (static export) + TypeScript + Tailwind + ECharts + Sigma.js
├─ src\quantai\
│  ├─ data           loaders, point-in-time universe, manifest (SHA-256 admission gate)
│  ├─ backtest       engine, cost model, baselines + ML models, alpha survival ladder
│  ├─ validate       purge + embargo splitters, DSR, SPA/reality check, bootstrap, DM test, trial log
│  ├─ portfolio      HRP, mean-variance (Ledoit-Wolf), 1/N, CVaR programme, VaR/CVaR, stress
│  ├─ btcx           BTC-X graph data, node/graph models, per-step protocol
│  ├─ mine           miner simulator (margin/day, break-even tariff, loss probability, halving)
│  └─ report         report + figure builders
├─ tests\            unit tests + tests\leakage (6 mandatory look-ahead tests)
├─ scripts\          download, demo data, campaigns, BTC-X, MineAI, report, size check
├─ infra\            SAM template.yaml, samconfig.toml, teardown.ps1
├─ data\             (git-ignored raw + processed data; manifest.yaml is tracked)
├─ artifacts\        (git-ignored runs, public exports, trials log, report data)
├─ reports\          pre-registration, paper-style report, figures
├─ ship.ps1          one command: test → commit+push → build web → sam deploy → sync → invalidate
└─ .github\workflows\ci.yml   lint, tests, leakage suite, web build, OIDC deploy
```

## Commands (Windows PowerShell; Git Bash syntax works too)

```powershell
# setup
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -e ".[dev]"
python scripts\build_demo_data.py        # deterministic synthetic demo datasets + manifest
python scripts\audit_data.py             # schema checks + split/bad-tick scan (vendor-error control)
python scripts\verify_data.py            # compare each real dataset with an independent source (exit 1 on a miss)
python scripts\run_campaign.py           # factorial ladder + trials log + artifacts/public
python scripts\run_btcx.py               # BTC-X leaderboard (5 seeds)
python scripts\run_mine.py               # MineAI readings A-D
python scripts\build_report.py           # reports\paper.md + figures
python scripts\export_web_data.py        # public JSON for the static web app
python scripts\run_regimes.py            # yearly + volatility-regime breakdown (regime control)
python scripts\build_real_panels.py       # real S&P 500 panel; all real-study commands are in DATASETS.md
python scripts\run_diagnostics.py        # PBO, factor alpha, break-even cost (after a campaign)
pytest -q                                # all tests (includes tests\leakage)
ruff check .                             # lint
npm --prefix apps/web run build          # static export to apps/web/out
python scripts\size_check.py             # folder + Docker disk guard
```

## Conventions

- Python 3.12, `src/` layout, package `quantai`, API package `quantai_api` (under `apps/api`).
- Deterministic: every random step takes an explicit seed. Default seed 42.
- Data: Polars + DuckDB for loading/features, NumPy/SciPy for math, PyTorch/PyG for graph models.
- Money = amber, risk = teal, leakage warnings = red, dark "terminal" theme.
- The site footer always shows: `QuantAI · F7 · Research and education only. Not financial advice. No live trading or mining.`
- Do not add live trading, wallets, exchange connectors, or real mining control. Ever.
- Tests before features. Commit and push to the **public** repo after each green milestone.
