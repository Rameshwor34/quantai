# BIS–ECB macro/FX alignment (M1201–M1208)

**Research and education only.** Pinned historical snapshots are used to test source alignment, availability and descriptive co-movement, not to predict exchange rates, implement carry trades or establish a historically published vintage.

| Milestone | Deliverable and value |
|---|---|
| M1201 | Reuse the exact previously admitted BIS and ECB source ZIP/receipt loaders, reject source identity mismatches and symlinks, and validate explicit area–currency names. Prevents source substitution and implicit jurisdiction/currency mapping. |
| M1202 | Fixed US/USD, XM/EUR, JP/JPY, GB/GBP, CH/CHF mappings; USD-base foreign-currency-per-USD quotes with exact rational direction and US-minus-foreign rates in basis points. No reciprocal ambiguity or mixing percentage rates with FX price changes. |
| M1203 | Exact same-date overlap accounting on ECB calendar reference labels; distinguish quote availability, daily pair rate availability, three-way matching and rate-only source days. Makes selection and source time-grid incompatibility visible. |
| M1204 | Last jointly observed ECB/BIS daily date within each completed month compared mechanically with directly published BIS monthly differential; measure delay from independent terminal ECB row and quantify mismatches without asserting synchronized closing prices/business dates. |
| M1205 | Separate both-source actual-capture clock and conservative retrospective release-lag proxies. Latest eligible calendar month selected before checking data; no fallback over missing rate, no same/current-label leakage and stale prior-month/matched-row gates. |
| M1206 | Independently defined adjacent calendar month-terminal reference changes; require prior terminal quote known by fixed issue using separate ECB clock. Future target availability is checked only after input eligibility, never as feature selection. |
| M1207 | Fraction-based exact covariance and Cauchy–Schwarz check, minimum 12 paired observations and nonconstant support; compare both rate constructions on identical samples plus all-four identical-month cohort. Report sensitivity to clock-induced selection rather than a trading or causal inference. |
| M1208 | Read-only aggregate CLI, 10 focused tests, lint, repeated actual two-source audit with exact output hashes. Auditable integration with no paid services or raw data exports. |

## Reproduce

```powershell
python -I -B scripts/audit_macro_fx_alignment.py --source-dir <local-admitted-global-pilot-folder>
```

The folder must contain the exact four pinned files already admitted by the original source modules: BIS ZIP/receipt and ECB ZIP/receipt. No download, source mutation, data export, registered equity/crypto holdout access, model fit or live processing. The original source modules are reused rather than copied/reimplemented.

- BIS source SHA `3b6083d6c3ff64e603890ded24f69aa1895fea1039667b73468f7c9adadbb54d`; receipt `9506b2c8da636a256ffdf44345e40a314c45c1937f4ada2124b8e70c060da427`, capture 2026-12-26T04:59:06.651088Z.
- ECB source SHA `94a5631a48939beac1bd4478b7982057fa4142902cd9ad2fbfe20ee5abca37bd`; receipt `9a3773504b8fa2394e4529e16ee9ad1514023c0aa2b85a7d21d82c6b22b9cbe8`, capture 2026-12-26T04:32:51.840630Z.
- Two final real-source aggregate outputs 90,027 bytes each (including stdout newline), identical file SHA-256 `f8637849f81670fb239473b98415c08f4808c6438232cb9bcf056709779ad696`; embedded canonical pre-digest SHA-256 `2db6395eb349dd3fa31bb9b15db1aaf40efc4a9909dfc21954a74c0e8f2507e1`.

## Actual observed overlap and selection

ECB historical reference archive 7,165 provider dates Jan1999–Dec24 2026. All four selected reference currency pair quotes exist on all 7,165 days. Exact same-date three-way (ECB plus both BIS daily rates) support EUR 7,162, JPY 4,615, GBP 7,047 and CHF 7,158, respectively. JPY 2,550 quote days lack at least one BIS leg; 977 joint BIS dates have no ECB source row inside the ECB calendar span. ECB dates and daily BIS date labels are not necessarily synchronized times.

January 1999 through November 2026 contains 335 completed monthly labels. EUR, GBP and CHF have both direct BIS monthly and latest matched same-date daily differential for all 335, exact equality on all. JPY has both on 219 months, of which 218 equal and one differs by 50 bp (mechanical discrepancy, not a declared provider error). Rates absent in both constructions for 116 month labels. Three JPY joint snapshots are more than four calendar days older than the independent terminal reference row (largest gap 27d) and excluded as inputs. No missing leg forward-filled; no current-month latest partial label used.

The exact directional outcome is 100(q_current/q_prior − 1) with q = foreign-currency units per one USD, so positive means more foreign units per USD in the ECB reference quote. It is not carry-adjusted, does not model execution, commissions, funding, bid/ask, exchange calendars or holding-period trading returns. Rates are BIS US minus mapped foreign annual policy/reference rate in basis points (1 annual percentage point = 100 bp); definitions, target corridors, monetary regime and splices can differ.

## Clock and descriptive association constraints

Predeclared target months 2016–2024 (108); issue is UTC start of target month. Covariate selection uses the most recent prior calendar month for which full-period lag clock permits both direct monthly and last matched daily construction. Age limit two calendar months and matched row no more than four calendar days older than terminal ECB row. The ECB month-terminal quote and matched quote must be clock-available. A missing covariate in the eligible month blocks input instead of reverting to older missing values. For target change, prior and current calendar month ECB terminal quotes must be adjacent, and prior quote independently available at issue within four local calendar days. Future terminal target is never considered to determine rate eligibility or baseline input eligibility. Strict capture-only requires both actual source captures; no historical issue has any triplet, and exact current capture boundary tested.

Retrospective BIS release lag = completed monthly period plus 7,14,28 UTC calendar days; ECB lag = local Berlin midnight after 1,2,7 calendar days from reference row. These are declared hypothetical sensitivities, not original publication/revision clocks. Nine combinations fixed and none selected. In this fixed issue schedule all supported rate source ages are two months; BIS lag alternatives happen to produce identical period choices.

At ECB lag1 (each BIS lag), EUR/GBP/CHF complete triplets 108 each, JPY 98 due 10 missing prior-rate pairs. ECB lag2 allows only 31 terminal baselines and triplets 31 for EUR/GBP/CHF; of those only 28 JPY complete. ECB lag7 none; no fabricated correlations. Both direct and matched rate correlations identical within each actual admitted association sample (no mechanical discrepancy present in chosen prior-rate samples). On all-four identical 98-month subset at ECB lag1: CHF −0.0157, EUR +0.0182, GBP +0.00895, JPY −0.0296. On identical 28-month subset at ECB lag2: CHF +0.1044, EUR +0.1623, GBP +0.1599, JPY +0.1365. This sensitivity is a different clock-induced sample, not evidence that one lag/model is superior. Minimum correlation count 12, exact Fraction centered products, undefined zero variance, no inferential testing or independence assumptions among pairs sharing USD and overlapping policy inputs. Observational correlation is not causal, forecast or investment evidence.

## Attribution and restrictions

- [BIS Central bank policy rates](https://data.bis.org/topics/CBPOL), source WS_CBPOL 1.0 accessed 26 December 2026. [BIS legal terms](https://data.bis.org/help/legal) include attribution and no additional charge for inclusion in commercial product; no clearance or paid source use claimed.
- [ECB euro foreign exchange reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), historical reference archive accessed 26 December 2026, not executable trading prices. [ECB terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html). Commercial redistribution and product rights remain unverified; raw data stay local and this aggregate audit makes no commercial-use authorization.
