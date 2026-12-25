# QuantAI second extension: milestones M41–M80

**Date:** 25 December 2026. **Starting revision:** 30ec0a4. This register follows
[M01–M40](extension_40_milestones.md). Scope: independently tested engineering builds,
research workflows and reproducible exploratory audits, not investment advice or live activity.

| ID | Verified deliverable | Industry or research value |
|---|---|---|
| M41 | Validate dated membership snapshots and explicit known-through/end cutoffs | Prevents ambiguous as-of universe assumptions |
| M42 | Exact annual member/price coverage over every observed market session | Quantifies missing data rather than sampling over it |
| M43 | Compare matched adjacent return intervals by membership spell; mark insufficient overlap unknown | More reliable vendor reconciliation |
| M44 | Symmetric conflict sensitivity with explicit return assumption and previous date | Avoids interpreting a corporate-action proxy as truth |
| M45 | Duplicate-key-safe, atomic deterministic YAML manifest update | Protects data evidence against partial/corrupt writes |
| M46 | Validated historical ticker splices with instrument seam/assumed-return fields | Exposes identity ambiguity instead of hiding it |
| M47 | Chronological unique price/PIT model admission and positive labels horizon | Prevents invalid training inputs |
| M48 | Unique chronological OOF prediction and fold integrity; PIT-only LSTM scaling | Prevents duplicate forecasts and nonmember scaling |
| M49 | Exclude forward label starts that touch frozen holdout | Separates model selection from held-out labels |
| M50 | Validate trial hash chain before append/read; external head/count pin | Detects corruption and, with separate pin, suffix deletion |
| M51 | Causal regime classification with full preceding market history | Avoids losing pre-evaluation volatility history |
| M52 | Deflated-Sharpe invalid/zero-variance checks and stable tail quantiles | Prevents meaningless significance results |
| M53 | Signed empirical VaR and fractional-mass integrated ES | Better finite-sample tail-risk definitions |
| M54 | One-observation-ahead rolling risk forecasts using preceding-only observations | Auditable chronological forecasting |
| M55 | Strict/weak exceedance and hit-transition diagnostics | Describes coverage and clustering |
| M56 | Quantile pinball and joint VaR/ES identification residual | Evaluates forecast quality, not just risk levels |
| M57 | Paired circular block-bootstrap uncertainty on fixed forecast sequence | Describes dependence-aware sampling variation |
| M58 | Peak/trough/recovery drawdown episodes including initial NAV and open episodes | Adds duration and recovery information |
| M59 | Full graph temporal-edge and known-label coverage audit | Reveals chronology and class imbalance |
| M60 | Train-quantile Jensen–Shannon feature divergence diagnostics | Measures distribution shift without training on test |
| M61 | Fixed-bin calibration, Brier/ECE and class support in future benchmark runs | More complete probabilistic evidence |
| M62 | Operating economics with uptime, auxiliary energy and fixed costs | More realistic scenario accounting |
| M63 | Independent-path simulation error, first/longest loss-duration diagnostics | Exposes Monte Carlo sampling variation |
| M64 | Common-seed scenario sensitivity using explicit assumptions | Reproducible comparison without claiming forecasts |
| M65 | Filtered paginated read-only run catalogue | Discover saved evidence through an API |
| M66 | Deterministic same-market/vintage descriptive run comparison | Prevents misaligned differences being presented as valid |
| M67 | Evidence and reported data-source provenance endpoint | Makes lineage and status visible to integrations |
| M68 | Returns-set metadata and date/asset dimension discovery | Supports compatible portfolio inputs |
| M69 | SHA-256 strong ETags with conditional GET and 304 | Byte-based identity and efficient client revalidation |
| M70 | Capabilities and limits endpoint | Predictable integration contract |
| M71 | Manifest-backed saved A/B experiment comparison | Repeatable research workflow in static mode |
| M72 | Exact common dates and explicit comparability gate; chart/table | Avoids unfair performance differences |
| M73 | Local JSON export of selected aggregate evidence and metadata | Independent audit and portability |
| M74 | Dynamic index evidence-status panels | Distinguishes historical outputs from refreshed calculations |
| M75 | Validated shareable state, restore/reset/copy controls | Collaborative experiment reproduction |
| M76 | Seed-sensitivity chart/table/mean/range with noninferential label | Reveals variation across random seeds |
| M77 | Frozen clean-commit experiment plan, input/lock/runtime identities, real-holdout reopen requirements | Reproducible local job preflight |
| M78 | Fresh output folders with subprocess log, input byte check and output receipt, no overwrite | Detects changed artifacts and incomplete runs |
| M79 | Explicit descriptive comparison of named scalar outputs and changed decisions | Supports transparent errata between historical and corrected runs |
| M80 | Common label-safe development boundary for campaign PWF and K-fold, protocol version | Removes residual holdout-boundary mismatch from orchestration |

## Evidence

Integrated suite: **476 tests passed**, five existing non-fatal warnings. Ruff clean.
Targeted group runs: data 64; model/validation 60; risk 62; graph/mining 55; API 81;
web structural/quality 19. These overlap with the integrated suite, not additive.
The original and new web runtime contracts, TypeScript and production static export passed.
Headless browser verification exercised hydrated A/B selection, shareable URL, reset,
JSON download, and Method evidence-version panel; this is not a human usability study.

### New data and model audit findings

Both existing archived membership histories loaded (765 and 2,720 snapshots); the 22-file
manifest verified. Across the observed real equity panel sessions, full-history-denominator
price coverage ranged from **86.10% (2018) to 98.50% (2026)**. The priced-members-only
denominator gave 86.49% and 99.30% respectively. This is a read-only replay, not independent
external evidence. Cached vendor comparisons exposed conflicts and a historical instrument
identity seam; a zero-return sensitivity proxy is not a verified corporate-action return.
The splice helper now exposes per-row provenance; persistence in the panel-building
pipeline is an outstanding integration, not silently represented as complete.

The corrected campaign boundary was checked against actual local calendars (no training):

| Data / market | First holdout date | Last eligible development label start | Common evaluation observations |
|---|---|---|---:|
| Synthetic equities | 2025-07-22 | 2025-07-14 | 1,158 |
| Synthetic crypto | 2025-07-02 | 2025-06-26 | 1,073 |
| Real equities | 2025-06-24 | 2025-06-13 | 1,188 |
| Coin Metrics crypto | 2024-11-22 | 2024-11-16 | 1,438 |

Each fold's last eligible label start plus the five-observation horizon ends strictly
before the holdout boundary. Both split families now use the same development cutoff.
Random K-fold remains deliberately optimistic inside development; it must not access
the frozen holdout. Future campaign outputs mark the protocol `label-safe-development-v2`.
The historical tables and old forecasts remain labelled historical.

### Risk and graph exploration (not external validation)

Nine synthetic risk combinations used preceding 120-observation windows, 888 evaluation
observations each, and a predeclared equal-weight return stream. At 95% confidence, strict
exceedances were 50/888 (crypto), 56/888 (equities), 54/888 (multi-asset), with no ties.
Observed hit counts are descriptive and not evidence of real market calibration.
The block-bootstrap intervals are conditional on fixed forecast sequences and do not
guarantee nominal coverage.

Both local full graph datasets passed the temporal support audit; the real graph's
234,355 edges are same-step as represented, whereas the synthetic graph contains
145,206 forward and 89,149 same-step edges. No causal backward arcs were admitted.
Train-referenced maximum post-shift Jensen–Shannon divergence was approximately
0.000612 for synthetic feature f2 and 0.755886 for real anonymized feature f136.
This describes distribution shift, not a causal conclusion or corrected H3 score.
New class-support/probability-calibration diagnostics will accompany future benchmark runs.

### Frozen replay witness

The complete corrected synthetic MineAI reference script ran from detached revision
`30ec0a4c6b5ef9fe46f963ead7bb3e4010b34107` in 42.125 seconds. Its original input
bytes stayed unchanged and four result/log/plan files matched the local receipt.
Compared against the prior committed readings, eight named numeric fields changed,
18 fields were added, and no named decision changed. The three reference path-month
loss fractions changed as documented in [M01–M40](extension_40_milestones.md);
the synthetic H4 DM statistic remained 4.57509. This is an actual replay of the first
extension's code, not a full real-data retraining or the later M59–M64 scenario diagnostics.
No historical output was overwritten. The replay tool now also includes installed
runtime versions. Local run receipts are corruption checks, not externally signed attestations.

## Run and verify reproducible jobs

Use a clean checkout of the desired commit; the controller can reside separately.
For a real campaign the prior-trial count and explicit holdout-reopen reason are mandatory.
This does not recreate an untouched holdout.

```powershell
python scripts/replay_quantai.py plan --repo <clean-repo> --data-dir <local-data> --kind mine --data synthetic
python scripts/replay_quantai.py run --repo <clean-repo> --data-dir <local-data> --kind mine --data synthetic --job-id mine-replay-01
python scripts/replay_quantai.py verify <clean-repo>/artifacts/research-replays/mine-replay-01
python scripts/replay_quantai.py compare <historical-results> <new-results>
```

The comparison reports only named scalar fields and lengths of arrays, not row-level
array matching or statistical significance. It cannot substitute for paired evaluation.

Other commands: `python scripts/audit_graph_mine.py --dataset synthetic --skip-mine`
or `--dataset elliptic --skip-mine` with existing data; `--dataset none` for synthetic MineAI sensitivity.
`node apps/web/tests/extension-web-v2.cjs` checks client contracts;
`--browser` optionally exercises the static app after a base-path build with local Chrome.

## Boundary of completion

M41–M80 are implemented engineering/data-quality/workflow milestones, each with targeted
regressions or read-only evidence. Full corrected equities/crypto campaigns and the
registered 5-seed BTC-X benchmark remain separate experimental jobs. Independent
vendor validation, instrument corporate-action reconciliation, new untouched test data,
and prospective model evaluation remain unresolved scientific work. No AWS deployment
or paid service was authorized or invoked.
