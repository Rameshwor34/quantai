# Local global regional factor / Treasury / FX risk comparison (M1353–1360)

This study provides a reproducible descriptive factor-risk diagnostic, not a tradeable allocation, market prediction, valuation, commercial data approval or investment recommendation. It uses the exact existing local historical capture from the Kenneth R. French Data Library (Bloomberg source vintage as printed by provider), U.S. Treasury annual par-yield curve quotations, and ECB euro FX reference-rate archive. Fama-French data remain research-only; other rights require review. Do not publish source records or these aggregate results without addressing applicable terms. No source records, financial positions, account data, credentials, trading, deployment or market feeds are included.

## Reproduce privately

From the repository root, using the existing project environment:

```powershell
$source = "C:\path\to\private-pinned-source-folder"
python scripts/audit_regional_factor_risk.py --source-dir $source --receipt "C:\private-output\regional-factor-risk.json"
python scripts/audit_regional_factor_risk.py --source-dir $source --receipt "C:\private-output\regional-factor-risk.json" --verify-sha256 <printed-digest>
```

The original native source receipts identify the exact aggregate-only pinned archive files. Native admission verifies their bytes, schema and bounds. Treasury and ECB timezone metadata require the existing installed timezone data. No download, shell execution outside this CLI, or overwrite; final receipt is newly created only. Exact verify reruns original source parsing and the aggregate computation.

## Protocol

Fixed windows: 2000–07, 2008–15 and 2016–24, recorded before this implementation's first numerical computation (not time-stamped historical preregistration). The daily factor cohort is the intersection of developed, Europe and Japan provider labels for five factors (market excess Mkt-RF, SMB, HML, RMW, CMA). The provider's printed factor percentages have two decimals; represent each as an integer in 200 ticks per percentage point so an illustrative exact 50:50 Europe/Japan market-excess-factor combination can be represented without float rounding.

This combination is an arithmetic same-label factor exposure, not a rebalanced tradable portfolio or realized market return. Compare its population variance with each regional factor on exactly the same rows, using exact integer variance and covariance identity:

```
Var[(X+Y)/2] = (Var[X]+Var[Y]+2 Cov[X,Y])/4
```

The identity is checked *before* aggregate rounding. No annualization, wealth compounding, portfolio pricing or inference of investment superiority. Developed includes overlaps; regional series and labels are not independent.

For cross-market joint stress, require the current label and identical immediate predecessor labels across all three daily factor region axes, the Treasury nominal and ECB axes. Maximum calendar gap four days, no filling, joining to older observations or pretending session calendars/closing times are known. Exclude failures in a mutually exclusive waterfall. Measure nominal US Treasury 10-year minus 2-year annual par-yield slope change in basis points, not a bond holding-period return. Measure USD-per-EUR and USD-per-JPY adjacent reference price percentage change with exact rational/ties-even ticks (1e-8 percentage point). Descriptive stress flags: absolute slope change at least 10bp and/or absolute either reference FX change at least 1%. These are contemporaneous same-label stress groupings; they are not pre-trade signals, and there is no claim of same information availability across regions.

Report per-factor negative and <= -1 percentage point counts, mean absolute factor magnitude and population variance (rounded integer ticks), regional market both-negative counts, equal-exposure covariance reconciliation. Cells with fewer than 30 labels are suppressed; leave-one-year-out mean absolute equal-exposure range only if all omissions retain 30 or more labels and at least two original years. This range is not a confidence interval. Emerging-market archive is monthly only: separately count observed and complete labels, never synthesize daily emerging returns, pool frequencies or call it a comparable daily stress cohort.

## Actual local evidence

Latest-capture historical evidence, not as-issued or model-performance validation. Two independent private executions and exact source recomputation produced an identical 48,239-byte receipt, SHA-256 7ff769554c29fe5ec0e02c1412055193b22db53dac881311dfc77bd5be022701; inner aggregate digest 725e6774a91d951a3d1d74ef4a7071f1d3152f3b12aaf834d4d23cfc06127b8b.

Coverage findings: 6,522 common complete regional daily labels, 5,895 qualifying matched external labels. The joint sample loses 333 current labels without both external rows, 292 immediate predecessor disagreements, and 2 endpoint/gap failures. Joint windows: 1,885/2,086, 1,888/2,088, and 2,122/2,348. Emerging-market coverage separately complete 96, 96, 108 monthly labels. The rare dual-stress cells contain 8, 43, 15 labels respectively; first and last suppressed. Exact analytical covariance reconciliation passed for every unsuppressed group. The illustrative equal-weight market excess variance is lower than both regional constituents in all three joint windows, but is higher than developed in the first window. That is a same-sample factor variance identity/result, not a portfolio benefit or a recommendation. Missing-label selection and small stress groups matter; a prospective evaluation must not silently discard them.

Institutional reviewer acceptance: rerun exact source and aggregate pins, inspect mutually exclusive coverage and thresholds, confirm no daily emerging proxy and unit distinction, test variance identity independently and assess timing/source limitations before developing any market application. Actual user savings, expected returns, customer demand, commercial licensing and valuation remain unknown.
