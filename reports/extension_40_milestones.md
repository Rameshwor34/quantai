# QuantAI engineering extension: 40 milestone register

**Date:** 25 December 2026. **Starting revision:** 470533f, after the statistical-input integrity work.
**Scope:** engineering, reproducibility and research correctness. No live trading, mining,
AWS deployment, expenditure, or claim of independent external validation.

Each milestone below has an implementation and an acceptance check. This is a coordinated set of
code and governance improvements; the historical pre-registered campaigns are not being represented
as fresh results from the corrected code. Group-level test counts overlap and must not be added.

| ID | Deliverable | Industry or research value | Acceptance evidence |
|---|---|---|---|
| M01 | Fail-closed manifest gate, selected-key and byte-count checks | Reproducible data identity | Manifest tamper/unknown-key tests; 22 existing files verified |
| M02 | Correct snapshot transition boundaries | No departing member carried into the next snapshot date | Membership transition oracle |
| M03 | Price, volume, ticker, and duplicate validation | Cleaner ingestion and reproducibility | Malformed price/duplicate regressions |
| M04 | Explicit membership interval and date-label alignment | Prevents invalid universes and silent open intervals | PIT interval tests; seven memberships loaded |
| M05 | Compare identical adjacent vendor return intervals | Meaningful cross-source agreement | Vendor gaps and duplicate-input regressions |
| M06 | Strict complete-month BTC aggregation | Prevents partial-month evidence masquerading as monthly data | Calendar-hole and partial-boundary tests; H4 sensitivity |
| M07 | Exact trading-frame and finite-target admission | Correct instrument and date joins | Frame/label regressions |
| M08 | Explicit missing return policy with coverage diagnostics, optional fail-closed mode | Reveals missing held-asset observations | Missing held-asset witness |
| M09 | Valid cost parameters, matched labels, optional strict impact inputs | Defensible execution costs | Scalar/vector parity and alignment tests |
| M10 | Insolvency guard, starting NAV drawdown, finite constant-series moments | Avoids fabricated recoveries and invalid risk reports | Analytical drawdown/insolvency fixtures |
| M11 | Hold-aware target turnover and empty-universe cash rebalance | Avoids phantom trades | Hold and no-eligible-asset regressions |
| M12 | Complete finite factorial/Shapley input and verdict checks | Defensible attribution evidence | Missing/invalid factorial cases |
| M13 | Finite unique portfolio return data and exact weight labels | Reliable allocation inputs | Label and nonfinite fixtures |
| M14 | Correct HRP cluster-leaf-to-asset mapping | Allocations attach to correct assets | Nonidentity leaf-order covariance oracle |
| M15 | Bounds enforcement and solver success checks | Does not silently report infeasible portfolios | Bound and solver cases |
| M16 | Covariance labels, symmetry, PSD and achieved-return frontier diagnostics | Numerical and interpretive reliability | Invalid covariance and frontier regression |
| M17 | Initial-NAV drawdown and finite tail-risk statistics | Correct immediate-loss representation | Analytical tail-risk and first-loss tests |
| M18 | Rolling month-end rebalancing, target turnover and stress diagnostics | Clear and time-consistent Risk Studio outputs | Rebalance/stress tests; refreshed snapshots |
| M19 | Graph IDs, schema, registered steps, feature ordering and edge references | Prevents graph misalignment and malformed nodes | Graph schema fixtures and both original graphs loaded |
| M20 | Causal edge orientation and non-future degree features | Eliminates implemented future-neighbour leakage | Future-feature perturbation witness |
| M21 | Tie-neutral retrieval metric and H3 eligibility gates | More defensible benchmark protocol | Metric and seed/family validity tests |
| M22 | Finite, bounded Monte Carlo parameters and path-month resource cap | Reliable scenario service | Invalid/extreme simulation fixtures |
| M23 | Rig hashrate, efficiency, and power consistency | Physically coherent assumptions | Contradictory hardware specification tests |
| M24 | Lagged price-to-difficulty response and fractional halving via log1p | Corrects simulation time and unit mismatch | Deterministic two-month hand-calculation |
| M25 | Strict typed finite requests and extra-field rejection | Prevents unintended experiment configuration | Actual TestClient invalid requests |
| M26 | Bounded path-contained JSON, duplicate/nonfinite rejection and cache isolation | Protects artifact/service integrity | Malformed/path/cache/size tests |
| M27 | Unique catalogue/run identity and count validation | Prevents serving wrong research output | Catalogue mismatch tests and 288-record read-back |
| M28 | Complete finite dated return panels and annualization metadata | Correct risk input contract | Malformed panel cases and all three sets |
| M29 | Truthful degraded health and sanitized failure states | Observable, safer API failure | 503/404/422 TestClient cases |
| M30 | Enforce actual HTTP POST size, including streamed bodies | Mitigates request resource exhaustion | Streaming and declared length tests |
| M31 | Bounded fetch with response/config identity checks | Prevents stale/hung or mismatched experiments | Executable Node contract (288 runs, 24 risk records) |
| M32 | Preserve chart dates and correct time-step drift annotations | Accurate visual inference | Category and drift tests |
| M33 | Keyboard graph selector and WebGL fallback | Resilient accessible graph examination | Structural accessibility tests and build |
| M34 | Semantic numeric evidence tables for charts and allocations | Visible and auditable quantitative results | Web acceptance tests |
| M35 | Loading, stale/error/retry, pressed state and reduced motion | Clearer and more reliable product interaction | Structural web acceptance plus build |
| M36 | Unknown-vs-failed verdicts, probability precision, H1 limitation and evidence-vintage notices | Avoids overstated research results | Formatting tests, visible historical notices |
| M37 | Strict public JSON and cross-file catalogue audit | Makes released data auditable and rejects dangling/incorrect records | 323 files: 288 runs, three risk sets, 24 risk results; corruption tests |
| M38 | Deterministic SHA-256 public evidence receipt | Exact released-byte identity and tamper evidence | Repeated receipt equality, byte-change test, cross-platform LF policy, new synthetic risk snapshot |
| M39 | CI receipt + executable interface checks and explicit cloud deployment opt-in | Catch corrupt releases without inadvertently deploying paid infra | Workflow contract tests; no AWS opt-in configured |
| M40 | Static publication gate for actual referenced Next assets, path/links and built data receipt | Prevents broken or inconsistent website releases | Missing asset/traversal cases and base-path build verification |

## Verification and scientific impact

The integrated Python suite passed **394 tests with 5 non-fatal warnings** using the existing
synthetic BTC-X fixture; Ruff passed. The 47 data, 59 execution, 51 portfolio, 41 BTC-X/MineAI,
and 51 API targeted checks passed before integration (overlapping suites, not additive).
The web enhancement passed 14 structural/quality checks, TypeScript, production static build, and
an executable Node contract covering all 288 saved run records and 24 risk records. This was not
an interactive usability study with real users.

* All seven existing local price panels and seven membership files loaded under the new guards;
  all 22 registered existing files matched their manifest. This is local evidence, not a fresh
  independent vendor comparison.
* **Complete-month BTC sensitivity:** the original 190-month series included 14 days in July
  2010. A read-only rebuild yielded 189 complete months and 165 H4 forecasts (formerly 166).
  DM statistic changed from 0.349799 to 0.453012, one-sided p from 0.363245 to 0.325270.
  H4 remains unsupported; the historical stored result is not overwritten.
* **Risk Studio:** all 24 static configurations were regenerated from exactly the three existing
  committed synthetic return panels using the corrected risk code. The six HRP cases changed
  weights; maximum absolute allocation change across them was 0.423862 (42.3862 percentage
  points, multi-asset). Other primary allocation weights did not materially change. This is not
  real-money portfolio performance. The public receipt records the refreshed byte snapshot. Git attributes pin public data to LF bytes across platforms; the exporter emits LF.
* **BTC-X:** both existing real and synthetic graph inputs loaded (203,769 nodes, 234,355 edges).
  Fixed causal attention and prior-neighbour leakage in code. The full corrected registered
  five-seed, six-model benchmark has not run, and no new H3 conclusion is claimed. Old graph
  outputs remain historical; raw feature temporal provenance is a separate research question.
* **MineAI:** the corrected lagged-difficulty simulator was replayed in memory on the 24-month,
  2,000-path, seed-42 reference scenarios. Path-month loss fractions changed from
  0.995917 to 0.994250 (S19j Pro), 0.764000 to 0.760417 (S21 Pro), and 0.658104
  to 0.667542 (S21 XP). Static daily break-even tariffs were unchanged. These are simulated
  frequencies, not empirical probabilities or investment recommendations. Stored readings remain historical.
* **Backtest:** point-in-time transition and execution/risk arithmetic fixes can change
  future campaigns. The full 288-run campaigns and corrected graph experiment are not rerun in
  this engineering extension. H1 confidence intervals crossing zero do not prove equivalence.
  Existing raw datasets, holdouts, historical artifacts and research logs are preserved.

## Repeat the engineering and release checks

From an installed environment:

```powershell
python -m ruff check src scripts apps/api tests
python -m pytest
python scripts/verify_public_artifacts.py --verify-receipt reports/public_artifact_receipt.json --summary
node apps/web/tests/extension-web.cjs
$env:NEXT_PUBLIC_BASE_PATH = "quantai/app"
$env:NEXT_PUBLIC_API_BASE = ""
npm --prefix apps/web run build
python -c "from scripts.publish_site import check_app; from pathlib import Path; check_app(Path('apps/web/out'))"
python scripts/verify_public_artifacts.py --root apps/web/out/data --verify-receipt reports/public_artifact_receipt.json --summary
```

After an authorized, reviewed regeneration of public data, run
`python scripts/verify_public_artifacts.py --write-receipt` and review the byte changes before publication.

## Next experimental work (not represented as completed)

Run the corrected full synthetic and real campaigns against separately named artifact directories.
Repeat the BTC-X registered benchmark on original local graph inputs; use `scripts/run_btcx.py --data synthetic`
and `--data elliptic` in separate directories via `QUANTAI_ARTIFACTS_DIR`, with `QUANTAI_DATA_DIR` pointing
to the existing data. Recompute all corrected scenario readings with `scripts/run_mine.py` in another
artifact directory. Validate result differences, record versioned errata, and never silently overwrite
the historical research snapshot. Use held-out data only under the registered evaluation plan.

A successful engineering milestone does not establish a publishable trading edge, independent
scientific validation, or acceptance by an academic venue. AWS deployment is separately gated and
not performed.
