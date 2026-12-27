# Financial validity audit — Phase A, milestone A1

**Scope:** research and education only, offline, no trading or investment advice. Baseline `abc6dc0069f7513ffb72c69d5d5095a1e2997a60`. The 27 December 2026 audit contains 320 entries, including 36 critical gates. This milestone addresses the first directly actionable financial-arithmetic and admission items. It does **not** constitute completion of the audit, commercial clearance, a new real-market result or a profitable strategy.

## Implemented in this milestone

| Audit item | Implementation | Remaining boundary |
|---|---|---|
| Q161 | Matched dated, same-currency period risk-free returns; separate raw and excess Sharpe for gross, net and benchmark | Caller must establish as-known source/vintage and rate conversion. No cash interest or financing P&L is added. |
| Q162 | Expected/admitted/missing/rejected counts are separate; summary withholds unsupported quantities | Declared calendar must itself be checked against an authorized source. |
| Q163 | Strict held-return rejection in the new financial replay; unheld missing cells counted | Delisting, corporate-action reconstruction and bounded stale marks are separate work. |
| Q164 | Explicit total-return benchmark, source, currency and complete eligible-weight coverage for every date; no fallback zero-fill | Supplied coverage and point-in-time eligibility are declarations, not independently verified vendor history. |
| Q221 | Nonzero modeled impact requires valid volatility and ADV on each traded asset; fee-only is allowed only with an explicit zero impact coefficient | ADV is a capacity proxy; the cost model is not calibrated to executable venue depth. |
| Q165, Q167, Q173 | Elapsed-time CAGR and defined/null metrics rather than degenerate zero for Sharpe; arithmetic volatility/Sharpe retain disclosed period scaling | HAC, mixed calendar risk, independent valuation/cashflow reconciliation remain open. |
| Q171, Q172 | Explicit gross traded-weight fraction and sum of periodic cost fractions | Compounded dollar fee/impact ledger, counterfactual wealth and one-way turnover remain separate work. |

The historical `run_backtest` and `summarize` interfaces and existing report artifacts are unchanged in meaning. They are legacy conventions, not new audited evidence. Use `run_financial_backtest` or the local finance-audit entry point below for strict replay; it does not replace the registered historical campaigns.

## Metric dictionary for the new replay

All inputs are simple return fractions, not percentages. `raw_sharpe = mean(r) / sample_sd(r) * sqrt(periods_per_year)`; `excess_sharpe` uses the matched vector `r - rf` in both numerator and denominator. The latter is not a subtraction of an annual rate from a daily return. Gross, net and benchmark appear in separate objects, on the **same** dates including the initial cash bar. These are conventional arithmetic Sharpe estimates; serial dependence and inference are not addressed. A constant or insufficient sample has no defined Sharpe. Missing or rejected strategy returns suppress the performance summary rather than dropping periods. Missing reference rates suppress excess Sharpe in the standalone summary; the strict replay rejects an incomplete reference entirely.

Total return compounds the admitted cashflow-free return vector. Elapsed CAGR raises the compounded wealth ratio to `1 / elapsed_years`, where elapsed years are actual seconds from the declared initial valuation time to the last return date divided by `365.2425 * 86400`. This is a declared ACT/365.2425 convention, not a money-weighted IRR or time-weighted portfolio with external flows. Drawdown includes initial capital. Full loss followed by later returns needs a cashflow ledger and is withheld. Annualized volatility/Sharpe still apply the declared periodic scaling, not an irregular-time or autocorrelation adjustment.

The cost model uses static assumed capital for its nonlinear impact calculation. Capital, fee bps, half-spread bps and impact coefficient must be supplied. The report labels the sum of period cost fractions and mean gross traded-weight change; neither is a dollar cost or a one-way turnover. The engine retains its one-bar decision-to-holding convention; no fill/settlement or interest-on-cash claim is made.

## Local import → strict replay → aggregate report

Run in a configured local Python environment, with no network required:

```sh
PYTHONPATH=src python scripts/run_financial_audit.py --input /path/to/private-input.json > /path/to/private-report.json
```

The following complete example is deliberately **synthetic**, hand constructed for arithmetic reconciliation, not a market dataset. The arrays are in the declared date and security order. A `null` all-weight row holds the drifted book; a partially specified weight row means unspecified assets target zero (legacy engine convention). A missing return on any held instrument fails. Supply `sigma` and `adv` matrices of the same shape if modeled impact is nonzero. Each input row must correspond to a physically declared period; the tool cannot infer a missing calendar day or a provider's publication timestamp from a date string. Use only authorized research inputs. Do not commit client inputs, output receipts or downloaded data to the public repository.

```json
{
  "schema": "financial-audit-input-v1",
  "data_scope": "synthetic",
  "dates": ["2025-01-02", "2025-01-03", "2025-01-07", "2025-01-10"],
  "assets": ["A", "B"],
  "weights": [[1, 0], [null, null], [null, null], [null, null]],
  "returns": [[0, null], [0.02, 0.01], [-0.01, null], [0.03, 0]],
  "returns_basis": "total_return",
  "benchmark_returns": [0, 0.01, -0.02, 0.015],
  "benchmark_coverage": [1, 1, 1, 1],
  "benchmark_basis": "total_return",
  "benchmark_source": "synthetic independent reference fixture",
  "benchmark_currency": "USD",
  "risk_free_returns": [0.001, 0.001, 0.003, 0.002],
  "risk_free_source": "synthetic period cash reference fixture",
  "risk_free_currency": "USD",
  "currency": "USD",
  "sampling": "irregular endpoints; 252 scaling illustrative",
  "periods_per_year": 252,
  "initial_valuation_time": "2025-01-01",
  "cost_model": {"fee_bps": 1, "half_spread_bps": 2, "impact_kappa": 0, "capital": 10000}
}
```

The one-bar delay yields gross `[0, .02, -.01, .03]`. Entry cost is `.0003`, giving net `[0, .0197, -.01, .03]`. The exact compounded return is `1.0197 * .99 * 1.03 - 1`; the benchmark is supplied independently. The support is 4/4 dates and two missing unheld asset cells. The expected rate vector represents the same holding periods. Change benchmark coverage to `.95` on a date, remove a rate, or change the return on held A to `null`; the replay fails. With positive impact, omitting volatility or ADV also fails. The output is restricted to aggregate summaries and methodological labels and always states `rights_verified: false` and `data_lineage_verified: false`; a declaration is not evidence of legal rights or predictive accuracy.

## Gate before any fresh real-data result

The audit's data/evidence gates (including Q001–Q006, Q041, Q081–Q083, Q101–Q103, Q123, Q141–Q144, Q281 and Q301–Q305) remain unresolved by this milestone. Start with the existing rights register and source clocks, then one authorized narrow equity and cash/FX study, independently reconstructing corporate actions and benchmark coverage. Register dates and a practical equivalence region before observing any new test data. Preserve historical and negative evidence, omit unsupported metrics, and defer live brokerage, mining, commercial redistribution, spending, external outreach and deployment. No raw source data or corporate customer files are included here.

## Verification at this milestone

The new arithmetic/CLI tests, existing cost/metric/engine checks and all six existing leakage-test files ran locally on Linux CPU: **59 passed** (including six new targeted checks). The first run lacked PyTorch; installing the CPU runtime enabled the existing LSTM universe regression. Ruff and `git diff --check` passed for changed Python files and the staged patch. A separate complete-repository CI run, data-rights review, corrected real campaign, and customer validation have not been performed by this milestone.
