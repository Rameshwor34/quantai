# Statistical-input integrity audit

**Date:** 2026-12-25. **Base revision:** 2f269c2 (provenance PR merge).
This is a post-registration engineering audit and replay of stored artifacts,
not a new model-selection campaign or independent external verification.

## Defects and countermeasures

| Before | Risk | Correction |
|---|---|---|
| Paired bootstrap, DM, SPA and reality check paired arrays by position | Equal-length but different date ranges could evaluate different observations as if matched | Equal lengths; labelled series/matrices must have unique, increasing and identical indices; strictly finite inputs |
| PBO converted absent returns to zero | Invented cash-like returns alter Sharpe, ranks and inferred overfitting | Reject missing/non-finite data rather than impute them |
| PBO used full-sample lexicographic sorting for deduplication | Exact IS ties could select a different winner based on OOS values | Keep original column order after deduplication; first configuration wins exact ties |
| Bootstrap accepted invalid block lengths or sample counts | Undefined resampling or misleading empty quantiles | Validate positive counts, block size and confidence level |
| DM accepted mis-shaped pairs and invalid horizon/loss power | Shape errors or invalid loss estimates | Validate horizon, power, pairs and loss differential; use survival function for tail precision |
| Cross-source authenticity could pass an infinite metric | Invalid evidence could receive pass and poison JSON | Non-finite metrics are unavailable, never pass; require finite thresholds |
| Break-even cost averaged gross and turnover independently | Different dates or missing observations could combine unrelated quantities | Strict pairing; nonnegative turnover |
| H4 took differences between adjacent rows irrespective of calendar | A missing month or duplicate could turn a multi-month change into a nominal one-month forecast | Require one consecutive month per row, positive finite difficulty, finite returns after the first month |

A fabricated four-block PBO witness produced 2/6 under the old ordering and
1/6 under the stable input-order policy. The new result agrees with a direct
split-by-split oracle. The name `prob_oos_loss` remains for compatibility:
it describes the fraction of splits with negative OOS Sharpe, not the
probability of a compounded monetary loss.

## Stored-artifact replay

The new CLI reads the existing local net/gross/turnover panels and monthly BTC
series, checks exact calendar/configuration agreement and finite data, and prints
aggregate statistics. It does not retrain, regenerate outputs, or upload raw data.

| Panel | Observations | Configurations | Honest PBO | SPA consistent p | H1 gap (annual Sharpe) | 95% CI |
|---|---:|---:|---:|---:|---:|---|
| Real crypto | 1,441 | 288 | 0.04172494 | 1.0 | -0.55201 | [-1.68910, 0.65348] |
| Real equities | 1,190 | 288 | 0.04545455 | 1.0 | -0.31697 | [-0.74165, 0.09168] |
| Synthetic crypto | 1,076 | 288 | 0.05034965 | 1.0 | +0.16401 | [-1.22513, 1.50810] |
| Synthetic equities | 1,161 | 288 | 0.00000000 | 1.0 | -2.03644 | [-2.96512, -1.15539] |

Each honest PBO uses 16 blocks (12,870 splits, 10 distinct configurations).
All four honest PBO result objects were numerically identical under the old and
new ordering (maximum absolute metric difference 0.0). This was a stored-return
replay, not model training, and does not establish that the underlying data are
free from survivorship or measurement error.

H4 monthly records were contiguous: real 190 months (first price return missing),
synthetic 120 months. Replaying produced 166 real forecast comparisons
(DM 0.349799, one-sided p 0.363245) and 96 synthetic comparisons
(DM 4.575090, one-sided p 0.00000238008). The old and new monthly forecast code
returned identical results when using the same DM implementation.

## Interpretations and limits

* H1's interval crossing zero does not prove practical equivalence, no edge, or
  a profitable strategy. The existing registered rejection rule is unchanged.
  The legacy bootstrap tail fraction is not a null-centered p-value.
* CSCV is exploratory; its contiguous-block splitting is not a prospective
  chronological deployment validation. Stable column order resolves exact
  in-sample ties only; identical configurations are still deduplicated by
  full-sample equality under the existing protocol.
* The strict contracts cannot establish whether timestamps are truthful,
  whether a data vendor had look-ahead bias, or whether the assets could be
  traded at assumed costs. The existing real-data limitations remain.
* Research and education only; no live trading or mining.

## Verification

Full isolated-worktree suite: 241 passed, 1 skipped (generated BTC-X graph not present). The skipped schema/count test was replayed separately using the original checkout's existing synthetic graph and passed, so all 242 collected tests passed across the two runs. Ruff passed across src, scripts, API and tests. Ten pre-existing warnings in the full suite remain; these include dependency deprecations, moment-calculation precision, and invalid-input simulator warnings.

## Reproduce

From an installed QuantAI environment:

```powershell
python scripts/audit_statistical_inputs.py --artifacts-dir artifacts --data-dir data
python -m pytest tests/test_statistical_input_integrity.py tests/test_statistical_replay.py tests/test_h4.py
python -m pytest
```

For a separate worktree, supply the original checkout's artifact and data
directories as absolute arguments. No raw files are copied into the new branch.
