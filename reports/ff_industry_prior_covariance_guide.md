# Fixed prior-window industry weighting covariance accounting (M2361–2368)

Private, noncommercial retrospective accounting of covariance between published monthly return series, not an executed or recommended portfolio. Distinct from earlier same-label correlation and direction studies. This benchmark answers whether historical covariance-based variance accounting changes with reported constituent weighting or adding BTC to an illustrative equal series average.

## Gates
| Milestone | Acceptance and value |
|---|---|
| M2361 | Re-admit exact Fama-French industry and Coin Metrics BTC pinned sources, no download or raw redistribution; source revisions and strict rights retained. |
| M2362 | All six fixed industry labels each with VW, EW, positive firm counts, plus complete BTC calendar-month return; common support only, explicit missing-period exclusion. |
| M2363 | Four base illustrative groups: Hardw/Softw/Chips vs Util/Oil/Banks each VW and EW; fixed equal arithmetic mean, then corresponding four-series average including BTC; no sector or weight selection. |
| M2364 | Exactly 36 contiguous prior calendar months ending t−2; no current month or t−1 fit input. Missing prior months cannot compress; revised archives not historical as-issued evidence. |
| M2365 | Exact rational population covariance n denominator; equal series variance w′Cw, diagonal/cross and per-row contributions, exact nonnegative variance reduction relative to mean single-series variance. No covariance repair or unsupported HHI. |
| M2366 | Eight fixed contrasts on identical support: EW versus VW, with/without BTC separately; BTC row contribution, negative cross terms retained without clipping. No model/weight promotion. |
| M2367 | Fixed realized centered squared movement versus prior variance and count above four prior variance, no Gaussian or calibration claim; fixed 2015–19/2020–22/2023–Apr26 periods, qualitative negative findings and no inference. |
| M2368 | Two actual exact private aggregate receipts and explicit existing-receipt verification, 20 generated tests, Ruff clean. No raw rows, commercial clearance or real actions. |

## Source and design

[French 49 industry definitions](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/Data_Library/det_49_ind_port.html) reflect US NYSE/AMEX/NASDAQ broad historical SIC industry categories, not S&P500 and not pure AI, not a market-cap concentration measure. Underlying portfolio construction and [monthly history revisions](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/data_library.html) make latest reconstructed series not historical first release. Copyright Eugene F. Fama and Kenneth R. French; commercial rights unverified. [Coin Metrics archive](https://github.com/coinmetrics/data) [CC BY-NC 4.0](https://github.com/coinmetrics/data/blob/master/LICENSE) expressly noncommercial with attribution to Coin Metrics, Inc. Actual payload and actual receipt stay private. No raw or derived proprietary financial values publicly distributed.

Existing source pins: FF industry ZIP SHA256 13935b0f6e099f8c37561e111a9c4c4e8658b9be53e52db540f96ff3c8c1522e; receipt 63cf677e38b776f9ffa8f8e6f7dd412d8a8a9e6530cd6ce344378b5c77443e9c. BTC native SHA256 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3. Both are previously inspected latest historical vintages; the present benchmark is fixed but not a time-stamped pre-registration, no pristine holdout.

Use source monthly industry total returns in exact displayed integer basis points and BTC calendar month complete price-only return rounded to nearest integer bp, ties-to-even. Equities include dividends, BTC price-only not equivalent total return. Same observation-month labels do not guarantee identical closing times, historical availability or tradability. Each month includes six fixed industry labels under both weight variants, positive firm count and complete BTC. Require 36 contiguous monthly common observations ending t−2 and complete current month. No forward-fill, no current/t−1 covariance input. Label-based prior exclusion is not historical release-clock validation.

For any dimension d=3 or 4 and equal vector w_i=1/d, calculate exact population covariance C_ij = (n sum(x_i x_j) - sum(x_i)sum(x_j))/n² for n=36. Illustrative series average variance = w'Cw = sum(diagonal)/d² + sum(off-diagonal)/d². Row contribution = sum_j C_ij/d²; negative contributions are valid; row contributions sum exactly to variance. Compare variance to arithmetic mean single-series variance (nonnegative variance reduction by Jensen inequality), distinct from comparing with previous three-series illustrative average when adding BTC changes weights and risk mix. The former algebraic relation does not imply any economic diversification benefit; the latter is not a prospective risk estimate or a recommendation. Variance is bp², not annualized, no annualization or HHI.

For current realized arithmetic average, compare squared deviation from the prior mean with 4×prior variance and descriptive count only. No normality, probability or calibrated two-SD claim, no signal. All contrasts same common target support. No live/simulated orders, fees, portfolio optimization or returns forecast.

## Actual outcome (private values withheld)

189 source common native monthly labels and all 60/36/40 target months admissible in fixed cohorts across eight groups. In these selected historical windows, adding BTC to the equal industry-series average increases absolute prior covariance variance compared with the three-industry series average across every tested group-window pair. At the same time, the algebraic reduction relative to the mean of the four individual variances can still be positive, demonstrating why a diversification claim depends on the reference. This is an important negative finding for interpreting risk-diversification marketing. Published value/equal sector weighting affects variance in different directions in earlier technology-related periods; adding BTC can also change which variant is higher, rather than preserving the existing ordering. Some off-diagonal covariance sums are negative, but the absolute variance can still increase. No model, sector, weighting or asset is selected; no conclusion about future Bitcoin inclusion or safety. Current realized deviation counts also vary across windows—no calibration claim. Exact private receipts retain all aggregates and denominators; no actual financial metric values published.

## Offline private replay

Existing project environment only; no fetch. Original private industry folder ZIP+receipt and BTC CSV source folder. Run:

    python -I -B scripts/audit_ff_industry_prior_covariance.py --industry-source-dir PRIVATE_INDUSTRY --btc-source-dir PRIVATE_BTC --receipt NEW_RECEIPT.json

Repeat to a separate new private receipt; verify existing receipt with --verify-sha256 45751ab2a2f665049d16f0c660137e8084274eaf5dd1d672c31f9043d0eef45e. Two actual byte-identical outputs, canonical interior digest 84a1b632e6529cfe8d998985b546ba78c299d665a52320b7e6813d506ba506f9. 20 focused generated tests passed, lint clean. All actual output remains private noncommercial, no independent validation, historical as-issued proof, investment recommendation or execution capability.
