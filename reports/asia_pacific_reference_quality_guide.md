# Asia-Pacific official reference quality audit (M1649–1656)

**New source blocked.** Official RBA daily exchange rate CSV request returned HTTP 403 on first attempt. No retry, alternative RBA endpoint, bypass, source payload, synthetic replacement or claimed RBA coverage. This milestone instead analyzes actual existing ECB and BIS pinned source archives on a newly specified Asia-Pacific cohort. No fees, trading, return prediction, executable quote, source redistribution or commercial authorization.

## Source and acquisition evidence

Official [RBA historical data catalogue](https://www.rba.gov.au/statistics/historical-data.html) and [statistical tables](https://www.rba.gov.au/statistics/tables/) link [F11.1 2023-current daily exchange-rate CSV](https://www.rba.gov.au/statistics/tables/csv/f11.1-data.csv). [Exchange-rate definitions](https://www.rba.gov.au/statistics/frequency/definitions-sources.html) describe Australian dollar reference rates per AUD, indicative rather than executable, Sydney fix and other sources. [RBA exchange rates notice](https://www.rba.gov.au/statistics/frequency/exchange-rates.html) cautions against regulatory/commercial reliance, [copyright/disclaimer](https://www.rba.gov.au/copyright/) includes attribution and conditions; no source-specific commercial permission claimed. One free bounded request (5 MB limit) Dec26 07:20:30.575353 UTC failed HTTP403. Exact private failed receipt rba-f11.1-source-receipt.json SHA c06c09bec209370db3cca78cf3a9f3572f5e34f528ce6fba39af028d4370ffb3. No source response-complete time or raw payload hash exists.

Actual reused sources: official [BIS policy rates](https://data.bis.org/topics/CBPOL), [BIS legal](https://data.bis.org/help/legal), [ECB euro reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), [ECB terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html). Four original native paired archive/receipt files independently pinned and re-admitted (eurofxref-hist.zip, ecb-source-receipt.json, WS_CBPOL_csv_col.zip, bis-policy-rate-source-receipt.json). These are earlier local captures, not newly acquired RBA data. Reference and policy observations conditional-review, research only; no raw rows copied or publication.

## Reproduce offline

```powershell
python scripts/audit_asia_pacific_reference_quality.py --existing-source-dir "C:\private\prior-fx-bis-source" --blocked-rba-receipt "C:\private\rba-f11.1-source-receipt.json" --receipt "C:\private-output\asia-quality.json"
python scripts/audit_asia_pacific_reference_quality.py --existing-source-dir "C:\private\prior-fx-bis-source" --blocked-rba-receipt "C:\private\rba-f11.1-source-receipt.json" --receipt "C:\private-output\asia-quality.json" --verify-sha256 <printed-digest>
```

Requires native timezone data for ECB parser. Exact new receipt and original source hashes recomputed offline, fresh output only. No new downloads.

## Fixed regional cohort and diagnostic

Explicit BIS policy area / ECB currency mappings: Australia AU/AUD base, New Zealand NZ/NZD, Japan JP/JPY, China CN/CNY, Korea KR/KRW, India IN/INR. Verify provider names, series frequency, exact integer policy ticks and absence of conflicting value/missing flags. ECB-derived foreign currency units per AUD, validate exact rational reciprocal and USD triangular arithmetic identity within same source rows. This is not independent market validation, cross-provider prices or a market signal.

Three fixed windows 2019–21, 2022–24, 2025–26 (actual ECB latest day 2026-12-24, last complete BIS calendar month November 2026). Count all ECB dates, pair-specific AUD cross and policy-rate presence, and strictly common six-policy/five-FX support. No implicit holiday/calendar mapping or carry forward. BIS daily status observed, explicit missing, before first numeric value, after last numeric value, internal blank. Current source label frontier compared to latest ECB label / November calendar month. Not a measured publication delay, stale live feed or historical actual availability.

Per month on exact pair-specific and all-six joint support: select last actual ECB source date with required cross quotes and observed BIS daily policy values. Only eligible within 4 calendar days of month end and with all applicable direct monthly BIS values present. Compare mechanical AU-minus-foreign differential from daily policy labels with direct monthly differential in same exact month. Ticks 0.0001 percentage point (0.01 bp). No invented instrument equivalence, monthly interpolation, retrospective fill, causal analysis or revision measurement. Monthly coverage reasons can overlap; do not sum them as exclusive rejections. Distinguish earlier-than-terminal eligible labels from exact terminal match.

## Actual existing-source quality evidence

Two independent actual ECB/BIS runs and original-source verification identical 17,786 bytes SHA 6c809fcca1187b467cf4051434d29a8f38e70d31a2f0450807bb2aeeff714d6b; inner d2e709fef88b0703466222ec7dbd31f90b9a7af4fe0fc9b4daf910298e817ee6. No RBA payload, raw rows or economic prediction.

- All five derived AUD cross reference quotes present on all 2,045 original ECB labels (770, 768, 507). Six-area same-label policy support only 1,726 (674, 679, 373). Pair-specific counts exceed common support; use fixed intersection when comparing. Exact reciprocity/triangle arithmetic passed; no independent quote-source accuracy claim.
- Complete calendar month support 95 (36, 36, 23). Exact eligible all-six monthly comparisons 92 (36, 36, 20); 82 terminal matches and 10 valid earlier matches. Within eligible comparison dates all five daily-minus-monthly mechanical policy differential residuals were zero. This is source-mechanics agreement only, not real-time publication or economic instrument equivalence. Pair-specific newest window 22 CN,21 IN,23 JP/KR/NZ.
- Last numeric daily labels relative to ECB Dec24: AU Dec17 (7 calendar days), NZ Dec18 (6), JP Dec21 (3), CN Dec19 (5), KR Dec7 (17), IN Oct19 (66). Monthly India latest September rather than November, two months shorter; other five have November. Label availability gaps and missingness are important for a global risk product, but these figures do not establish that BIS or any central bank is publishing late. Revisions/capture dates and policy-definition changes matter.

Prospective reviewer can validate actual regional coverage and join eligibility without inventing RBA access. Source rights, verified as-issued vintages, execution-grade rates and separately specified market evaluation required for operational claims. No new source admission, real trades, investment recommendation, forecast, portfolio economics or customer valuation.
