# US industry weighting sensitivity and BTC context (M2321–2328)

New actual free-to-download provider research benchmark, **private noncommercial research only**. Broad industry portfolios relevant to the technology ecosystem are not an AI-sector purity screen, S&P500 constituent file or investment products. No prices/returns redistributed; code and generated tests are reusable. BTC actual source use remains noncommercial.

## Eight concrete acceptance gates

| Milestone | Evidence/value |
|---|---|
| M2321 | Single bounded official Fama-French provider CSV ZIP capture, receipt/time/hash and exact byte counts; public direct no-key/no-fee access, copyright and unverified commercial rights retained. |
| M2322 | Strict one-member compressed archive identity, capped expansion, exact preamble, credit, 49 headers, eight native section identities, row widths and distinct monthly/annual period axes. |
| M2323 | Native decimal percentages converted exactly to bp; explicit missing return sentinels distinct from firm count zero; nonpositive/missing firm count excludes comparison; no missing value repair. |
| M2324 | Fixed six broad industry labels and four calendar windows; paired VW and EW differences, means/absolute deviations, sign disagreement/ties and firm-count support; own and six-industry common support. |
| M2325 | Integrate exact pinned BTC community full calendar-month price return with same native industry month, no partial month bridging; no claim of matching total-return or timestamp convention. |
| M2326 | Fixed prior study windows and exact descriptive signed Pearson correlation-squared for both weighting schemes, six-industry common sample; constant/sparse support withheld. No optimized weight/sector selection. |
| M2327 | Negative and mixed outcomes retained; provider SIC/classification/revision limits, weighting differences not HHI or causal concentration, overlapping market/regime effects and BTC license constraints explicit. |
| M2328 | Two exact private actual aggregate receipts plus existing-file verify; 26 generated tests passed and Ruff; no raw row export, trade execution or valuation/security claims. |

## Official provider and terms

Direct link listed under 49 Industry Portfolios CSV on [French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/data_library.html): https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/ftp/49_Industry_Portfolios_CSV.zip . [Official definitions](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/Data_Library/det_49_ind_port.html) report monthly coverage July 1926–October 2026, annual returns 1927–2025, NYSE/AMEX/NASDAQ stock assignment by latest available four-digit SIC each June, portfolios measured July through next June. [Classification change note](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library/changes_ind.html) distinguishes Computer Hardware, Computer Software and Electronic Equipment industry revisions. Labels Hardw/Softw/Chips are broad SIC industries not an AI exposure or AI revenues classification. Technology-related businesses within industries can be heterogeneous. Controls Util/Oil/Banks are fixed contrasting industries, not recommendations.

Provider rebuilds full histories each month and revisions to CRSP can change earlier observations. File created with 202610 CRSP database; capture Dec26 2026. Preamble separates value and equal weighting, portfolios formed June, annual returns January–December, missing sentinels -99.99 / -999. Copyright Eugene F. Fama and Kenneth R. French. No explicit commercial reuse permission established. No raw or derived proprietary financial values published. Public data access is not a licence to commercialize. Source remains private. [Coin Metrics source](https://github.com/coinmetrics/data) expressly [CC BY-NC 4.0](https://github.com/coinmetrics/data/blob/master/LICENSE), attribution Coin Metrics Inc. Neither actual data source is cleared for commercial use.

One direct no-key HTTP200 GET, response content type application/x-zip-compressed. Request 2026-12-26T10:51:22.313490+00:00, completion 2026-12-26T10:51:24.584393+00:00, 490,180 B SHA256 13935b0f6e099f8c37561e111a9c4c4e8658b9be53e52db540f96ff3c8c1522e. Source receipt SHA256 63cf677e38b776f9ffa8f8e6f7dd412d8a8a9e6530cd6ce344378b5c77443e9c. Single member 49_Industry_Portfolios.csv size 2,266,301 B and compressed 489,994 B. Keep both ignored/private.

## Method

Eight sections: monthly VW/ EW returns 1,204 labels each, annual VW/EW returns 99 labels each; monthly firm count and average size 1,204 each; BE/ME sum and value-weighted mean 101 annual labels (1926–2026), not treated as annual returns. Validate all section schema and dates, retain exact native missing flags. Return numbers are basis points from decimal percent. Firm counts are constituent counts, not market capital weights or measures of HHI. Only monthly VW/EW and matching positive count data used for study; no claim of comparing average sizes/BE-ME or annual forecasts. Four fixed periods 1990–99, 2000–09, 2010–19, 2020–October 2026. Paired quantity EW minus VW is a weighting sensitivity diagnostic, not a feasible long-short trade or profit. Sign disagreement (negative/zero/positive separate), direction of difference, count and mean/mean absolute non-investable return differences. No optimization.

Separate BTC comparison on complete UTC-labelled calendar price month with previous endpoint per existing pinned BTC parser; current BTC archive ends May24 2026, May incomplete. Windows 2015–19, 2020–22, 2023–April2026 fixed from earlier studies. Industry returns include dividends; BTC price-only not total-return equivalence. Same month labels not identical close time or historical availability. Compute exact signed r² as sign(cov) and cov²/(var_x var_y) with min six observations and strictly positive variances, not squared regression with predictive ability. Same six-industry support used for both weighting schemes. No inference, no p values or causal interpretation. No model training/selection or forecasting; later outcomes are previously examined.

## Actual support and conclusion (financial values private)

Full native archive includes 49 industry columns and 1,204 July1926–Oct2026 monthly labels. Explicit unavailable cells in each monthly returns and average-size section 2,868; firm count has none; annual return sections 229 each unavailable; BE/ME sections 246 each unavailable. Missing not zero. Six industry common support 120/120,120/120,120/120,82/82 for fixed weighting windows. No low-count months under threshold20 in selected sample; this cannot establish diversified capital weights or investability.

Both weighting schemes differ in sign during some dates in every industry in each fixed window. Magnitude differences vary materially by sector/period; one weighting scheme is not always directionally interchangeable or superior. BTC/industry common same-month support 60/60,36/36,40/40 across fixed windows, including distinct industry/crypto return conventions. The sign of contemporaneous association is not uniformly stable across weighting variants: certain industry signs differ in older and latest windows, and intermediate-window positive associations are unlike other periods. Exact values, denominators and negative results are retained in private receipt only; no disclosure of source-derived proprietary values. No sector or weighting selection.

## Local offline replay

Use project environment; source folder containing original private FF ZIP/receipt and existing private BTC folder containing btc.csv (BTC SHA256 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3).

    python -I -B scripts/audit_ff_industry_weighting_context.py --industry-source-dir PRIVATE_INDUSTRY --btc-source-dir PRIVATE_BTC --receipt NEW_RECEIPT.json

Repeat in different fresh private file. Verify existing receipt with --verify-sha256 eed4ae947f2a07c54c008cd711111f3e0f7addeff93ba2765fe5b50913176a9c. Exact byte-identical actual output digest that value, interior canonical digest 304bee1f8321467192a39b6bdebe57cb92266f593478df3c843c9a2d88783305. 26 focused generated tests pass, Ruff clean. Actual receipts remain private and no commercial/research performance, source-time vintage, or execution authority is certified.
