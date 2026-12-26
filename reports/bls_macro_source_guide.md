# Official BLS macro source and cross-source calendar support (M1553–1560)

One newly acquired official public macro source from the U.S. Bureau of Labor Statistics, extending QuantAI's global research inputs beyond positioning and market quotes. The U.S. national figures are not worldwide macro totals. No forecasting, trading, investment recommendation, executable prices, user financial data or live orders.

## Official source and rights

- [BLS API v2 documented request](https://www.bls.gov/developers/api_unix_v2.htm): public API POST for specified series and up to ten years, no registration for this bounded request.
- [BLS copyright information](https://www.bls.gov/opub/copyright-information.htm): published BLS material generally public domain except copyrighted imagery; cite BLS, no use of emblem or implied endorsement. Local research only; other sources retain conditional-review rights. No raw data redistribution or commercial clearance.
- Series metadata verified against official [CPI code reference](https://www.bls.gov/cpi/factsheets/cpi-series-ids.htm), [NSA CPI](https://data.bls.gov/timeseries/CUUR0000SA0), [SA CPI](https://data.bls.gov/timeseries/CUSR0000SA0), [CPS unemployment](https://data.bls.gov/timeseries/LNS14000000), [CES payrolls](https://data.bls.gov/timeseries/CES0000000001).
- [Shutdown CPI missingness](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm), [CPS shutdown missingness](https://www.bls.gov/cps/methods/2025-federal-government-shutdown-impact-cps.htm), [CPI seasonal revisions](https://www.bls.gov/cpi/seasonal-adjustment/) and [CES survey/benchmark context](https://www.bls.gov/web/empsit/cesfaq.htm). CPI seasonally adjusted history may be revised for five years; payroll estimates are preliminary/revised, CPS uses population controls. Absence of a footnote is not proof of unchanged historical vintage.

The documented official endpoint https://api.bls.gov/publicAPI/v2/timeseries/data/ was requested once without account or key, with four series and years 2017–2026, bounded to 1 MB, actual 42,111 bytes. Request canonical SHA 684954be257f54c773912136f5334b6d00d6d3f54f755e3b1046df2013101e57. UTC request start 2026-12-26T06:43:51.842448+00:00; response complete 2026-12-26T06:43:52.530682+00:00. Source file bls-macro-2017-2026.json SHA b0b3b21e0db74cb8a669ef82d48a2a0953d3062237aa922869e9bbb41c2c81d6; bls-macro-source-receipt.json SHA 4f54af2d0d469f9063ee22f3f325306eb9baab4688d53a93486d6ebf9a8438f8. Exact raw privately retained outside the checkout, no credentials, paid services or retry.

## Series and protocol

| Series | Identity and source unit |
|---|---|
| CUUR0000SA0 | All-items US city CPI-U, NSA index 1982–84=100, integer thousandths internally |
| CUSR0000SA0 | Same CPI-U, SA index 1982–84=100, integer thousandths internally |
| LNS14000000 | National CPS unemployment age 16+, seasonally adjusted percent, integer tenths internally |
| CES0000000001 | National total nonfarm payroll employees, seasonally adjusted thousands, integer thousands internally |

Admit exact receipt and request/response pins, bounded JSON, duplicate key rejection, exact API success/series IDs/schema, monthly M01–M12 only (no annual M13), exact order and period names, latest marker, typed decimal precision and validated source footnotes. 2017–Nov2026 are all returned month labels; no absent month imputation. October 2025 both CPI series and CPS unemployment explicitly unavailable during shutdown, while CES payroll data available. December 2026 absent in capture made December 26; not a late report claim. No hypothetical AS-ISSUED history reconstruction. Only exact response completion observation establishes this particular captured payload; before completion it is not observed.

Fixed descriptive chronological windows (2018–19, 2020–22, 2023–24, 2025–Nov26, with 2017 for trailing comparisons). Derive exact adjacent monthly CPI NSA and SA ratio percent changes and 12-month CPI NSA ratio percent change, CPS unemployment change in tenths percentage points, CES payroll change in thousands. All five required features on same target month label. Use 1e-6 percentage point integer ticks for percent ratios, exact rational round ties to even. No comparisons with prior *available* month if exact preceding month or year is missing. Sensitivity excludes all feature observations with preliminary or population-control-revision footnote on any required endpoint. Sign disagreements between SA and NSA CPI monthly changes and months where CPS unemployment rises and CES payroll falls are descriptive, not economic forecasts or instrument signals. CPS persons vs CES jobs are distinct definitions and not interchangeable.

Separately establish BLS/Treasury same reference-month overlap from native pinned 1990–2024 nominal/real archives, using matched 10-year par-yield spread mean of exact same-date pairs, min 15 observations and both endpoints within four calendar days of month boundary. Any observed missing leg rejects month. No fabricated current Treasury prices in 2025/26. Observed trailing CPI YoY and same-month nominal-real par-yield spread have distinct horizons and concepts (not true spot expected inflation or an error metric). No causal or forecasting comparison.

Separately establish BLS/current CFTC coverage from exact 2025/26 captures admitted by native parser. A month qualifies if the actual terminal source report label occurs within seven calendar days of month end with four reconciled selected contracts (BTC, micro BTC, EUR FX, E-mini S&P). Count common monthly labels only; no OI values, contract pooling, weekly-to-monthly interpolation, prediction or return comparison. Excludes incomplete Dec26 current archive and no matching BLS reference therefore no invented latest common month. Cross-source month alignment is retrospective and does not establish original release availability, same observation clocks or ability to trade. Suppress metric cells below 12 months.

## Actual aggregate findings

Actual 476 returned records (119 each), 473 numeric; the three explicitly missing October 2025, no missing CES month. Two preliminary CES rows October/November 2026 and one CPS January 2026 population-control revision. The exact common target monthly feature cohort has 104 of 107 candidate months: 24/36/24/20. Missing Oct and Nov 2025 (prior monthly base missing), Oct 2026 (annual base missing). In last window excluding required flagged endpoints yields 17/20. NSA vs SA monthly CPI change sign differs on 6/5/5/2 of included months, 18 total; illustrates unit and adjustment sensitivity, not error in either series.

Same-reference-month BLS/Treasury coverage exactly 84 (24/36/24/0); latest captured Treasury history ends 2024. Current captured CFTC terminal coverage 23 through November 2026 in final window, BLS feature intersection only 20. In other periods CFTC 2025/26 current archives outside scope. Four exact source cohorts have unique identities and no release-time alignment claim.

Two independent local aggregate runs and original source verification reproduced exactly 9,702-byte receipt SHA-256 2220ba7dcbefbb9bcdfeaac6aa3a500356d819882cca25c7d16354f25fa38c77; inner aggregate digest 61ad4ddb839d9d8446c03feba96ecbfbf2831e1914fa8aaee0e6765af3ea3a99.

## Reproduce from original local private inputs

```powershell
python scripts/audit_bls_macro_source.py --bls-source-dir "C:\private\bls-macro-private" --treasury-source-dir "C:\private\treasury-source" --cftc-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\bls-macro.json"
python scripts/audit_bls_macro_source.py --bls-source-dir "C:\private\bls-macro-private" --treasury-source-dir "C:\private\treasury-source" --cftc-source-dir "C:\private\cftc-current-private" --receipt "C:\private-output\bls-macro.json" --verify-sha256 <printed-digest>
```

Treasury source directory uses original source_receipt.json plus three native exact pinned archives; CFTC source directory uses exact current 2025/26 TFF ZIPs and receipt. Native Treasury may need installed timezone data. The CLI runs offline, creates only fresh receipt, no raw records, and exact verify recomputes from originals. Prospective reviewer can confirm source bytes, identities, missingness and footprint; no claimed model skill, customer demand, valuation, commercial licence, as-issued reconstruction or operational approval.
