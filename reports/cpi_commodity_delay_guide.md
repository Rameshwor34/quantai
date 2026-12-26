# US CPI adjustment and commodity release-proxy sensitivity (M2521–2528)

Fixed retrospective descriptive benchmark of existing actual BLS CPI-U and World Bank Pink Sheet source panels. Distinct from same-month macro coverage, commodity H10 breadth, Brent forecast and CFTC work. Practical question: does a descriptive relation between earlier commodity category price changes and later US CPI monthly changes survive issue cutoff, release-delay, adjustment and older comparison sensitivity? No prediction, cause or market exposure claim.

## Eight acceptance gates

| Milestone | Evidence/value |
|---|---|
| M2521 | Re-admit existing exact BLS and World Bank source bytes/receipts; no new requests and revised-vintage constraint. |
| M2522 | Adjacent CPI-U NSA and SA monthly ratio changes separately in integer bp, no annual conversion or imputation across shutdown. |
| M2523 | Nine fixed source-aware commodity category medians, positive adjacent prices and no definition crossing, no unit pooling. |
| M2524 | Fixed issue days5/10 UTC and native second-weekday proxy plus midnight + delays0/3/7, strictly before cutoff; age1/2 clock choice never fallback for missing data. |
| M2525 | Older 12-month same-label category comparison with separate eligibility, stale comparison not causal placebo. |
| M2526 | Exact signed r² and sign agreement min12 for association, same cohort across six modes/both CPI variants/three categories, explicit sparse cells. |
| M2527 | Primary day10/delay3 fixed calendar-year delete sensitivity, no inference or choosing favored clock; negative results preserved. |
| M2528 | Two actual private deterministic replays and existing-file verification; 25 generated tests/Ruff; no raw records or commercial clearance. |

## Sources and design

[BLS CPI-U NSA](https://data.bls.gov/timeseries/CUUR0000SA0), [SA](https://data.bls.gov/timeseries/CUSR0000SA0), [seasonal adjustment](https://www.bls.gov/cpi/seasonal-adjustment/), [shutdown missingness](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm). US city CPI-U index 1982–84=100, US national not global consumer prices. Source: U.S. Bureau of Labor Statistics; [copyright](https://www.bls.gov/opub/copyright-information.htm) generally government public domain subject to exceptions and no endorsement. Original source SHA b0b3b21e0db74cb8a669ef82d48a2a0953d3062237aa922869e9bbb41c2c81d6 and receipt 4f54af2d0d469f9063ee22f3f325306eb9baab4688d53a93486d6ebf9a8438f8. Seasonal history can revise; no original issue archive.

[World Bank Commodity Prices History and Projections](https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections) catalog says typically updated second business day; CC BY4 with [additional terms](https://datacatalog.worldbank.org/public-licenses), third-party rights/attribution exceptions. Attribution: The World Bank, Commodity Prices–History and Projections, Pink Sheet, accessed Dec26 2026. Source workbook SHA d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14 and receipt a5f213e599885f5567950021543b8410fd40ff4b094906f3903e708201082bc3. Source values and receipts private, no new fetch or commercial clearance.

Target month t BLS CPI-U SA and NSA exact adjacent index ratio changes rounded bp. CPI is distinct from commodity reference average and no pass-through causal model. Input medians of three fixed adjacent monthly commodity reference-price changes per energy/agriculture/metals category, using existing source-aware breadth definitions. No native unit pooling, reference quote changes not investable returns. Clock chooses age1 or2 prior completed calendar month by native WB proxy: second Mon–Fri day of next month plus next UTC midnight and fixed delay0/3/7 calendar days. Strictly before day5/day10 UTC issue. This approximates timing, not actual holiday calendar or original first-release clock; if chosen month is missing/nonpositive or crosses definition break, reject, don't fall back to another value. Older comparison exactly 12 months before chosen source month, same seasonal month label, not causal placebo/exchangeability assumption. Current and older and all three categories must be complete in all six modes. CPI target realized later; all source files captured later and can revise, so zero historical capture-only support. No forecast fit.

Signed r² = sign(cov) × cov²/(var_x var_y), exact, not conventional unsigned regression R² or causal coefficient. Requires >=12 same-support pairs and nonzero variance. Sign agreement/opposite/zero counts descriptive only. Primary day10/delay3 frozen; delete each calendar year once, min12 left, no confidence intervals/p-values, no independence or model tuning. Earlier tested outcomes not pristine holdout.

## Actual outcome

2018–19, 2020–22, 2023–24 and 2025–Nov26 candidate target months 24/36/24/23, common all-mode support 24/31/22/13. Exclusions due to missing exact CPI endpoints (Oct/Nov2025) and current/older source-definition breaks, no fill. CPI SA/NSA directions disagree 6/5/5/1 on common support. Day10 delay0/3 choose age1 throughout, day10 delay7 and day5 delay3/7 choose age2 throughout, day5 delay0 age1 17/22/16/12 and age2 7/9/6/1. These are deterministic modes, not independent datasets. Primary calendar year deletion supported first2 (12 left each), middle3 (19/21/22), third1 (12 left, other10 withheld), latest none (7/6 both below min12).

Qualitatively, prior energy association strengthens during 2020–22 relative adjacent windows but weakens/reverses depending on timing. The older comparison can exceed current category association, including in recent agriculture and metals. SA/NSA sometimes give different signs on the same support. Latest small cohort lacks year-delete support, so do not interpret apparent stronger or negative correlations as evidence of stable forecast skill. No optimal delay or relation selected. Private exact metrics are retained only in local aggregate receipt.

## Repeat offline

Use original private BLS source folder and WB workbook/receipt folder and project Python environment:

    python -I -B scripts/audit_cpi_commodity_delay.py --bls-source-dir PRIVATE_BLS --wb-source-dir PRIVATE_WB --receipt NEW_RECEIPT.json

Repeat in distinct fresh file, then verify existing with --verify-sha256 b64944acf3ce25a7ec0a84267c9bc6d5db6ef9276b19c113fb9ba5fc252000f3. Two exact actual private replays with same digest; canonical interior b86b4b3594821cca46ce55d9103b3daf2f232766f4ca1fc1aabbd4b155554242. 25 generated tests and lint passed. No raw sources/actual metrics published, no historical as-issued proof, new dataset, prediction or trade authorization.
