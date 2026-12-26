# BTC versus regional equity factor attribution (M2289–2296)

Local **noncommercial research only**. Coin Metrics community archive and Fama-French regional sources previously acquired are not new downloads. This is ex-post risk attribution, not next-month forecasting, a trading strategy, model promotion or evidence of commercial readiness. Keep actual raw and derived native receipts private. No customer data or external services.

## Eight substantial checks

| Milestone | Evidence/value |
|---|---|
| M2289 | Exact local BTC CSV byte/hash and Fama-French source receipt/ZIP pins; strict native BTC calendar axis and positive finite price grammar; provider attribution and non-commercial rights. |
| M2290 | BTC complete UTC-labelled calendar month plus previous-month-end endpoint; no weekend deletion, missing-price fill, partial boundary or gap-bridging. |
| M2291 | Native Fama-French developed/Europe/Japan complete weekday-label market and RF compound separately—not compound excess spreads; emerging native published monthly excess separate. Same USD unit, distinct clocks. |
| M2292 | Fixed integer basis point precision with ties-to-even, BTC price-only market return less matched source RF, exact same-month regional factor and separate region-specific panels. |
| M2293 | Exact OLS with intercept fitted on exactly 36 prior consecutive calendar months ending t−2, no compressed missingness, no target or t−1 in fit; constant-factor/insufficient support withheld. |
| M2294 | Ex-post same-month factor attribution residual versus same-fit-window prior mean-only baseline; private exact rational beta, MAE, squared residual, paired changes, support and no raw monthly output. |
| M2295 | Fixed multi-period cohort and same four-region support intersection; report negative results and dependence, no best model or policy selected. |
| M2296 | Offline exact actual duplicate receipts/replay and independently generated tests; no market orders, forecasts, raw redistribution or commercial rights claim. |

## Provenance and use limits

[Coin Metrics community archive](https://github.com/coinmetrics/data), [CC BY-NC 4.0 license](https://github.com/coinmetrics/data/blob/master/LICENSE), and [community documentation](https://github.com/coinmetrics/product-docs/blob/master/docs/access-our-data/api/README.md) confirm noncommercial community use with attribution; the existing local base BTC file is 2,488,849 bytes, sha256 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3. Provider/date labels are not source-time vintage credentials. Archive has 6,351 native daily labels from January 3, 2009 to May 24, 2026, 5,789 positive numeric prices and 562 unavailable; no as-issued release evidence. Source archive potentially revised; no new requests. Attribution: Coin Metrics, Inc. This file is not licensed for commercial use; evaluate a separate commercial source and rights approval before productization.

[French data library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html), [developed factors](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5developed.html) and [emerging factors](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5emerging.html) specify region value-weight equity market excess over US one-month Treasury bill, USD basis, equity total returns. Source files captured Dec26 2026 with existing pinned receipt aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b. The daily compound rounded total market (=Mkt−RF+RF) and RF separately to get monthly regional market excess; emerging source is native monthly. Do not compound daily long-short spreads; study uses only market factor. Daily regional RF shared; monthly emerging RF precision/method differs from compounded daily RF, so BTC excess baseline can differ by region slightly, no automatic rankings. Developed includes Europe and Japan, not independent samples. No attribution for equity dividends in BTC price-only return, no fee/funding adjustment; BTC price index vs an actual execution venue are distinct. Fama-French downstream commercial rights unverified. Neither source is approved for raw redistribution in this workflow.

## Fixed benchmark

Use complete BTC months including every calendar-day price and exact calendar month-end predecessor. BTC monthly simple price return = p_end/p_previous_end−1, rounded to integer bp, subtract matched regional RF in bp. Factor x is regional total-market excess in integer bp. Use complete factor months. Do not claim matching time-of-day across crypto and equity trading calendars.

For every target t, fit y = a + b*x on the 36 native consecutive calendar months ending t−2, exact rational ordinary least squares with intercept. Baseline a0 = prior mean y on identical training support. No parameter, cohort, lag, factor selection by outcomes. Target y and realized x_t used only in ex-post residual y−a−b*x_t, compared with y−a0 on same target. Current realized equity market factor is not available at start of target, and historical input values from retrieved revised archives do not prove any as-issued observation. Prior observation-label fit and t−1 exclusion are not historical availability proof. Fixed windows Jan2015–Dec2019, Jan2020–Dec2022, Jan2023–Apr2026. The windows may have been examined in prior work; no pristine holdout or inference. No actual trading, causal factor effect, portfolio return or financial recommendation.

## Actual support and findings

Private actual witness covers 185 candidate months Jan2011–May2026, 184 complete BTC and equally complete joint factor-month labels per all four regions; May2026 partial withheld. Each developed/Europe/Japan factor archive contains 436 complete provider weekday-label months; emerging native 448 monthly labels. No missing rolling fit in fixed evaluation: common 60,36,40 targets across all four respectively. Own and common cohort support equal, no selective deletion. All reported metrics and per-region coefficients are kept in private receipt because of noncommercial source rights. Qualitatively: realized market-factor attribution reduced mean absolute residual in some fixed region/windows and increased it in others, so the factor is not uniformly preferable to mean-only attribution. A few windows have reduced residual more often while still worse on mean absolute magnitude. This is not forecasting—a contemporaneous realized factor will often mechanically improve attribution—and cannot support a trading, valuation, commercial eligibility or risk-model promise. The actual receipt records each denominator and both negative and positive outcomes. Do not use these results to choose a live strategy.

## Offline local replay

Project Python environment. Existing source root containing native `btc.csv`, and Fama-French private root with four ZIPs/receipt. No fetch and no output row export.

    python -I -B scripts/audit_btc_regional_factor_attribution.py --btc-source-dir PRIVATE_BTC --ff-source-dir PRIVATE_FF --receipt NEW_RECEIPT.json

Repeat to a distinct fresh file; verify existing file with same command and --verify-sha256 17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5.
Actual receipt exact digest 17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5; canonical interior 81cd230d5fb0e93998d754a675d4b1472e1816f93cec05548c2cb326d53e9638; 22 generated tests passed and Ruff clean. Code and generated tests only are reusable; exact actual receipt remains private.
