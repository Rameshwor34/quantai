# B83 — Toyota ADR ratio change, mixed dividend share basis and reference FX clocks (Q011, Q013, Q030, Q031, Q040, Q054, Q101, Q103)

**Scope:** actual issuer/depositary documentary terms, public central-bank reference labels and explicitly
hypothetical share-price arithmetic. No actual synchronized local/ADS prices, holder FX settlement,
custody, tax, realized return or trading recommendation. This is a distinct ADR documentary lane; the
earlier generated market-clock and share-class accounting models are unchanged.

## Documentary terms

Toyota's [May 12, 2021 financial results presentation](https://global.toyota/pages/global_toyota/ir/financial-results/2021_4q_presentation_2_en.pdf)
and [later 2022 Q2 presentation](https://global.toyota/pages/global_toyota/ir/financial-results/2022_2q_presentation_2_en.pdf)
confirm ordinary-share split 5-for-1, record September 30, 2021 and effective October 1.
The sponsored depositary's [September 3 corporate action notice](https://www.adrbny.com/content/dam/adr/documents/corporate-actions-dr/files/ad961127.pdf)
identifies NYSE TM and an unchanged ADS security identifier, old 1 ADS:2 ordinary shares, new 1 ADS:10 ordinary, effective
October 1. It states that the ADS quantity and CUSIP were not changed by this event; there was no required
ADS exchange. Issuance and cancellation books were to close at September 30 end of business, with
reopening on October 1 anticipated (not verified actual opening).
Toyota's [September 30, 2021 stock information](https://global.toyota/pages/global_toyota/ir/library/annual/2021_001_integrated_en.pdf)
shows the old 2-share ratio; its [March 31, 2022 stock information](https://global.toyota/pages/global_toyota/ir/library/annual/2022_001_integrated_en.pdf)
shows the new 10-share ratio. The [issuer-hosted FY2022 description of ADS terms](https://global.toyota/pages/global_toyota/ir/library/sec/20-F_202203_final.pdf)
describes the amended September 21, 2021 deposit agreement. Neither ratio document establishes a
holder's actual custody, post-split transaction or actual historical receipt. The bounded documentary
ratio inference runs from the September 3 notice through the March 31, 2022 issuer information label.

The depositary notice also distinguishes actual currency execution and fees from any public reference rate.
The [BNY ADR identifier disclaimer](https://www.adrbny.com/dr_disclaimer.html) documents third-party
identifier rights assertions; this report cites the notice without exporting an identifier database or asserting
security-master redistribution rights.
No fee waiver, native cash payment to an ADS holder, advantageous exchange rate or exemption from withholding
is assumed. These documents are used as limited factual citations, not a licensed stock/FX feed or an SEC
company-concept export; the earlier blocked SEC acquisition remains untouched.

## Actual mixed-basis dividend entitlement

[November 4, 2021 issuer interim dividend notice](https://global.toyota/pages/global_toyota/ir/stock/share/dividends_20211104_en.pdf)
specifies ¥120 per **pre-split** ordinary share, September 30 record and November 25 domestic effective date.
[May 11, 2022 issuer year-end dividend notice](https://global.toyota/pages/global_toyota/ir/stock/share/dividends_20220511_en.pdf)
specifies ¥28 per **post-split** ordinary share, March 31 record and May 27 domestic effective date.

| Fiscal 2022 dividend | Ordinary-share basis as reported | Post-split equivalent | Conditional gross JPY per continuously held ADS |
|---|---:|---:|---:|
| Interim | 120 pre-split | 24 | 120 × 2 = 240 |
| Year-end | 28 post-split | 28 | 28 × 10 = 280 |

The correct annual normalized sum is ¥52 per post-split ordinary share (¥260 pre-split equivalent)
and conditional ¥520 gross per continuously held ADS. The unnormalized addition 120+28=148 mixes two
share units and has no coherent per-share meaning. Toyota's [FY2022 financial summary](https://global.toyota/pages/global_toyota/ir/financial-results/2022_4q_summary_en.pdf)
explicitly leaves the mixed-basis annual table cell unset and independently states the normalized ¥52 and
¥260. The reported domestic payment dates are not assumed to be ADS payout dates: ADS record eligibility,
actual gross receipt, execution FX, fees, tax withholding and holder net USD remain unknown.

## Actual dated H.10 references and clock separation

The Fed's [October 4, 2021 H.10 archived release](https://www.federalreserve.gov/releases/h10/20211004/)
reports JPY per USD 111.5000 (Sept30) and 110.9700 (Oct1). The [November 29 archive](https://www.federalreserve.gov/releases/h10/20211129/)
shows **ND** for November 25, the interim domestic dividend effective date and U.S. Thanksgiving.
No adjacent Nov24 or Nov26 rate is substituted for the missing same-day reference. The [May 31, 2022 archive](https://www.federalreserve.gov/releases/h10/20220531/)
states 127.1400 for May27; conditional gross ¥280 / 127.14 is about $2.2023. This is a retrospective
same-date reference conversion only, explicitly not the executed BNY rate, date, fee or net cash distribution;
the weekly archive was labeled after the domestic effective day. No annual USD payout is computed
because the interim sample is missing and neither is a real ADS settlement.
The attempted 2021 daily BOJ PDF references were unavailable in the text reader, not retried or
reconstructed, and no BOJ quote is claimed.

[JPX's dated 2024 announcement](https://www.jpx.co.jp/english/corporate/news/news-releases/1030/20241105-01.html)
and [trading-hours history](https://www.jpx.co.jp/english/equities/trading/domestic/tvdivq0000006blj-att/tradinghours_eg.pdf)
document the old Tokyo afternoon close 15:00 JST and changed 15:30 JST from Nov5, 2024.
For Sept30/Oct1 2021, scheduled Tokyo close 06:00 UTC, H.10 NY noon label 16:00 UTC and regular NY close
20:00 UTC, gaps 600 and 840 minutes. For Nov5 2024, nominal values 06:30, 17:00 and 21:00 UTC (630 and
870 minutes), illustrating the simultaneous impact of the TSE hours regime and U.S. daylight saving.
These calendar-label conversions are not authenticated quote timestamps, actual FX trade times or
proof of same-time observations. No local/ADS market prices or independent quote rights are claimed.

A **fictional** ¥10,000 pre-split ordinary price and ¥2,000 post-split reference price preserves
local economics under the 2→10 ratios. With the dated public FX references the conditional USD values
are $179.3722 and $180.2289, change ~0.47761% attributable only to the stipulated FX scenario, not actual
Toyota performance. Reusing old 2-share ratio on the post-split price produces $36.0458, an 80%
undervaluation relative to the correct hypothetical reference. Do not double-adjust the ADS quantity.

## Verification

`src/quantai/research/adr_ratio_documentary_review.py`: exact bounded documentary ratio, pre/post ordinary basis,
unchanged ADS conditional count, dividend entitlement versus actual receipt, explicit missing same-day FX
gate and dated nominal timezone conversions. It does not execute a trade, conversion, custody transfer,
or infer actual holder taxes/fees. `scripts/audit_toyota_adr_ratio.py` independently reconciles issuer
normalized annual dividend, local gross amounts, ratio and nominal clocks; repeated aggregate SHA
`c02da86557440434d5ac0c89ae2b16baffc39f009123c4648fb1ab226d7ee485`.
38 new cases + 18 previous endpoint clocks + 13 cross-venue exposure + 15 stock distribution basis =
**84 passes**, no failures, skips or errors, JUnit
`90b3a39737cec2be7487cfea99ea0f07ccfab1ec970e93cbdaff7ba3a38d276e`. Full Ruff clean.

Q011/Q013/Q030/Q031/Q040/Q054/Q101/Q103 remain their prior dispositions: real authorized raw synchronized
prices/FX, depositary account proof, fees, withholding, actual settlement, complete source rights and
historical receipt remain unavailable. No original historical campaign or holdout is rerun.
