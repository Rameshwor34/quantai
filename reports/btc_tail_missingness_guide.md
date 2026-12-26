# BTC empirical downside tail under hypothetical missingness (M2641–2648)

Private noncommercial methodological stress on actual historical source inputs. No new observed outages: the source archive is complete over selected prior windows, and all removals are explicitly hypothetical. This study tests data-admission fragility, not a return forecast, calibrated value-at-risk, expected shortfall or trading decision.

## Eight acceptance gates

| Milestone | Evidence/value |
|---|---|
| M2641 | Independently rederive original industry/BTC prior-covariance actual receipt from existing pinned native files; refuse quiet source/protocol changes, no new fetch. |
| M2642 | Same six industry VW/EW and BTC complete calendar-month panel. Strict 36 consecutive prior labels ending t−2; target/current and t−1 never used for tail estimation; real missing labels withhold. |
| M2643 | Exact integer-bp empirical lower 10% nearest-rank order statistic and mean of the lowest rank values; no distribution, fractional ES or calibrated probability promise. |
| M2644 | Predeclared hypothetical three-row removals: latest three prior calendar months; three largest absolute equal-series technology VW changes; three worst BTC prior returns (explicit adversarial stress). Tie earliest label. |
| M2645 | Compare full complete history against deliberately invalid available-only and zero-fill after deletion; strict fail-closed status withholds all hypothetically incomplete histories. No recommendation to use invalid alternatives. |
| M2646 | Exact paired threshold/tail mean shifts and observed target below/equal/downside-gap counts, same complete original target support, no model tuning. |
| M2647 | Fixed three previously examined historical windows and calendar-year block deletion min24; negative and null findings retained, descriptive ranges only. |
| M2648 | Two actual-input stress receipts byte-identical and explicit verify; 20 generated tests and Ruff passed, no raw records or financial metrics published. |

## Source and method

[Coin Metrics community archive](https://github.com/coinmetrics/data), [CC BY-NC 4.0 licence](https://github.com/coinmetrics/data/blob/master/LICENSE) explicitly noncommercial with attribution Coin Metrics Inc. [French 49 industry definitions](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/Data_Library/det_49_ind_port.html) historical US industry portfolios, copyright Eugene F. Fama and Kenneth R. French, commercial rights unverified, reconstructed/revised archive. Existing BTC source SHA 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3, industry ZIP 13935b0f6e099f8c37561e111a9c4c4e8658b9be53e52db540f96ff3c8c1522e and receipt 63cf677e38b776f9ffa8f8e6f7dd412d8a8a9e6530cd6ce344378b5c77443e9c. Original covariance receipt exact digest 45751ab2a2f665049d16f0c660137e8084274eaf5dd1d672c31f9043d0eef45e independently rederived. Reproducibility, not external replication. No financial source values or derived metric values published; actual receipts private.

Use existing native panel of six fixed industries (Hardw/Softw/Chips/Util/Oil/Banks, both provider weighting variants) and complete BTC calendar-month price-only percentage change, rounded bp. Equity returns include dividends, BTC price-only; same label not timestamp equivalence. The technology trio is a broad SIC grouping, not pure AI or S&P500. Equal arithmetic mean of three industry VW series merely a fixed contextual stress selector, not an investable or recommended portfolio.

For each target calendar month t, require 36 exact consecutive complete prior observations t−37...t−2 on full panel. Empirical lower-tail order statistic nearest rank ceil(0.1 n), hence fourth smallest with n36 and after available-only n33. Lowest-rank mean is average of same lowest order-statistic count, not fractional-mass expected shortfall. Target strictly below threshold counts as breach, equality separate; downside gap max(threshold−target,0). Diagnostic only, not calibrated probability or VaR forecast. Prior observation labels from current revised archives do not establish as-issued availability or untouched evidence.

Remove three rows in each fixed hypothetical case: latest three prior calendar labels (e.g. outage), three largest absolute equal arithmetic mean tech-VW monthly moves (informative industry-stress deletion), or three worst BTC returns (intentionally adverse stress using already realized prior values, not a historical missingness mechanism). Earliest date tie. Do not remove target or search favorable offsets. Using actual observed underlying loss rows gives a stress comparison but cannot infer what missing real data contain. Available-only and zero-fill after deletion are **counterexamples**, not selectable production paths. Strict fail-closed returns no estimate for any incomplete prior window. Both naïve methods use same rank in these sample sizes; zero can fail to affect negative lower tail, so equal numerical results do not validate filling missing prices with zero.

All complete targets shared across baseline and stresses. Fixed historical windows 2015–19,2020–22,2023–Apr26. Calendar-year delete-one on paired threshold differences, min24 retained; range not statistical interval, no independence or p-value. No live position/order, forecast, causality or investment recommendation.

## Actual negative findings (financial values remain private)

189 common native source months, all 60/36/40 fixed target months with full prior support, all three hypothetical deletions withhold strict estimate on all these targets. Both naïve alternatives produce numerically identical threshold/lowest-tail means in the tested stresses, because zero replacement never enters the relevant negative lower order statistic rank and rank stays four after removal; **this is not a justification for zero filling**. Removing the worst three BTC prior months shifts the threshold and bottom-tail mean upward every target, meaning the empirical loss magnitude is made less severe by losing precisely severe information, and increases observed target breach count relative to complete history in all periods. Ordinary latest-three deletion affects a subset; high-tech-absolute-move deletion mostly does not affect the old period, but its impact is stronger in the latest window. Thus choosing an ostensibly unrelated sector stress subset can produce time-varying bias, and missingness handling must not be silently assumed harmless. Calendar-year omission shows the adversarial effect persists across all fixed blocks, but that is a finite observed stress under deliberately adverse deletion, not evidence of actual outages or future risk rates. The robust production policy is to preserve missingness explicitly and withhold in absence of validated coverage, not to select whichever naïve stress appears numerically least harmful. All exact financial metrics, counts of breaches and threshold shifts retained only in private receipt, not publicly redistributed.

## Offline replay

Use original private industry ZIP/receipt folder and BTC csv folder with project Python environment.

    python -I -B scripts/audit_btc_tail_missingness.py --industry-source-dir PRIVATE_INDUSTRY --btc-source-dir PRIVATE_BTC --receipt NEW_RECEIPT.json

Repeat in distinct fresh file and verify existing receipt with --verify-sha256 bc45b26fe40ea7ff12b74cfed6f6f82120252cb0bf681ce2ce97c21357b78f92. Two private actual-input receipts share digest, interior 9006093929a391db32d03704bda3a8f30fad4917bf47ce504cecc52856bab5a8. 20 focused generated tests passed; lint clean. Actual-source no actual outage, forecast, commercial clearance, or trade authority claimed.
