# Regional and emerging factor-source validation (M1121–M1128)

Research and education only. This is a zero-cost, local-only source integrity and descriptive factor audit. No market execution, trading calls, portfolio performance forecast, distribution of original provider data or historical-as-issued claim.

| Milestone | Outcome and value |
|---|---|
| M1121 | Four pinned local ZIP files and exact independently checked download-receipt identity, strict bounded single CSV member and no extraction. Prevents hidden source substitution and archive ambiguity. |
| M1122 | Exact 202610 edition header, six factor fields, period-width grammar, distinct daily/monthly/annual blocks, decimal percentages and sentinel handling. Prevents treating -99.99 as a catastrophic return or concatenating annual and monthly records. |
| M1123 | Daily and emerging monthly/annual per-factor coverage audit, leading vs interior/trailing missingness. Demonstrates data maturity limitations and rejects silently filled rows. |
| M1124 | Matched weekday-label intersections/union and common six-factor support; no verified exchange trading calendar claim. Three daily-region shared printed RF checks expose common inputs. |
| M1125 | Same-day paired descriptive means/correlations and exact support counts; no inference independence between nested developed and regional universes. |
| M1126 | Correct approximate daily-to-monthly market-total and RF compounding on complete source-label month; separate arithmetic spreads for the other four factors. Demonstrates errors from naively compounding excess return. |
| M1127 | Four-source monthly matched-period descriptive comparisons, separate emerging direct monthly and annual source observations; strict capture vs 30/45/60-day publication-lag proxy with staleness gating. Prevents lookahead and false cross-frequency equivalence. |
| M1128 | Bounded CLI with no raw exports or writes; 16 focused tests, lint, and byte-identical repeated aggregate source audit. Increases reproducibility and documents commercial rights limitations. |

## Reproduction and evidence identity

Run from the QuantAI working copy with the existing Python environment:

```powershell
python -I -B scripts/audit_global_factor_source.py --source-dir <explicit-local-pilot-folder>
```

Four original provider ZIPs and the exact `fama-french-global-source-receipt.json` must match source pins. No remote calls, raw row exports, or new data-manifest admission. The pinned raw receipt SHA-256 is `aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b`. Four compressed sources total 275,123 bytes. Europe archive independently verified digest (including correct single 3 after f) `4bde3af1d9868af6970d20f3a416ea757d0b68728095fad192d3d7041ca00b70`. Other exact pins are included in the module and aggregate receipt.

Two final aggregate files, 25,549 bytes each (stdout newline included), match SHA-256 `af6f0e9a4a225dab295631f197f3e90fbe15e670f85c502affb334370a80ce1c`. Embedded canonical pre-digest SHA-256 `606675a6d6c8c0467d52c7c3fc2b29c17456058f12358b7bfe7c78a2e561285d`.

## Actual source coverage / descriptive findings

All three Developed, Europe, Japan archives: 9,480 dates each between 1990-07-02 and 2026-10-30, equal union/intersection of 9,480, equal full Monday-Friday label grid and all six factor values present. All three have identical printed RF (US risk-free) on all 9,480 dates; these are **provider weekday labels**, including 2024-07-04, not independently validated local stock exchange sessions or exact close clock. Developed includes European and Japanese stock universes, so overlapping samples and common RF are not independent evidence.

The separate Emerging source contains 448 monthly periods Jul1989–Oct2026 and 36 annual periods 1990–2025. Monthly RMW has 24 leading missing sentinel months, first July 1991; CMA has 36, first July 1992. Annual block separately has three missing SMB, two RMW and three CMA years. The monthly SMB series is populated despite early distinct missing annual SMB: do not assume annual reconstruction from monthly data. No annual records mixed into monthly comparisons.

All values are simple USD percentage returns. RF is US one-month T-bill return by source frequency. Market excess is value-weight regional market minus RF; SMB/HML/RMW/CMA are size/value/profitability/investment long-short spreads. For a daily-sourced complete weekday-label month, approximate daily market total r_t = (Mkt-RF_t + RF_t)/100 and f_t = RF_t/100. Reconstruct market excess in percentage points as 100[prod(1+r_t) - prod(1+f_t)] and RF as 100[prod(1+f_t)-1]. Printed daily rounding can affect comparison with direct monthly RF. Maximum absolute gap from naively compounding the *daily excess* alone: Developed 0.07098 pp, Europe 0.07158 pp, Japan 0.16326 pp. Other four long-short factor spreads are sums of daily percentage points, not investor-compounded returns. Daily-leg returns and rebalancing are not available; derived monthly spread sums must not be treated as independently formed monthly factors.

436 complete derived monthly periods per daily source, July 1990–Oct 2026. Four sources share 436 month labels, 412 with all six available across all four. Daily same-factor market-excess descriptive correlation Developed–Europe 0.8154, Developed–Japan 0.3663, Europe–Japan 0.2802 on each 9,480 pairs. Derived Developed market excess vs provider direct Emerging monthly correlation 0.7799 on 436 matched months; the derived RF vs direct Emerging RF correlation 0.9621 and mean difference -0.000860 pp demonstrate rounded/frequency-specific construction, not a source discrepancy threshold. No predictive claim or cross-region inference independence.

## Availability / source rights

Capture-only mode gates availability at the exact local retrieval instants in the pinned December 2026 receipt, and cannot support any of 108 hypothetical calendar month-start UTC decisions 2016–24; exact capture supports latest October 2026 age-two-month vector, just before capture unavailable. Month-completion UTC plus 30/45/60 calendar days is an explicit hypothetical publication-lag proxy, **not a verified provider update cycle or first-release/revision history**. Three-calendar-month stale cap. Developed hypothetical lag30 covers 108 labels (99 age 2, nine age 3); lag45 108 all age3; lag60 96 age3 and 12 stale. Identical historical as-issued data availability or prospective performance not inferred. No price labels joined, no previous locked test holdout accessed.

Sources: [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html), [developed factors methodology and overlapping country coverage](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5developed.html), [emerging factor methodology](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5emerging.html). The files identify the 202610 Bloomberg database edition. Source copyright and third-party terms, commercial usage and redistribution permissions are not established. Raw files remain local. Only aggregate audit code and findings with attribution are intended for project review. No raw data bundling or commercial permission claim.
