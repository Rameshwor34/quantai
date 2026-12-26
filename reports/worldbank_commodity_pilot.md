# World Bank commodity archive pilot (M1081–M1088)

**Research and education only.** The World Bank Pink Sheet edition dated 2 December 2026, downloaded 26 December, is a compact latest-captured historical reference. This is not evidence of historical first-publication vintages, a forecast, an exchange-grade feed, or a tradeable return series.

| Milestone | Deliverable and value |
|---|---|
| M1081 | Exact independently pinned source/receipt SHA-256, byte limits and local-only read contract. Makes data identity reproducible. |
| M1082 | Bounded standard-library ZIP/XML reader validates named visible Monthly Prices and Description sheet relationships; rejects traversal, duplicate names, entities, formulas, invalid typed cells. Never executes spreadsheet connections or extracts archive paths. |
| M1083 | Exact 803 consecutive calendar months and selected names/units, explicit nominal USD vs dimensionless index, structural missingness and excluded source defects. Prevents silently converting unlike prices. |
| M1084 | Actual source-description provenance and known methodology changes: 17/19 selected series name non-World-Bank sources; no commercial redistribution clearance. Treats source licensing and heterogeneous definitions as measurable gates. |
| M1085 | Nineteen adjacent-month quoted percentage-change features with no gap bridging, explicit known-break crossing exclusions, and no changes touching recent provider-estimated Japan LNG months. Avoids interpreting series redefinitions/estimates as realized market gains. |
| M1086 | Five same-month, same-unit price spreads and ratios. Quantifies relative commodity context without mixing dimensions. |
| M1087 | Separate exact capture clock and second-weekday-plus-lag release emulation with two-calendar-month staleness gate, no same-month observations. Demonstrates timing sensitivity without historical observability claims. |
| M1088 | Deterministic aggregate-only CLI, 18 focused tests and Ruff, repeat real-archive audit with exact file and embedded evidence hashes. Supports independent review without raw data or paid dependencies. |

## Reproduction

Run from the QuantAI checkout with the existing Python environment:

```powershell
python -I -B scripts/audit_worldbank_commodity.py --source-dir <explicit-local-pilot-folder>
```

Directory must contain exact original workbook `CMO-Historical-Data-Monthly.xlsx` and `worldbank-commodity-source-receipt.json`. Both are pinned in code; only aggregate JSON is printed. No network requests, data writes, extraction, macro processing, formulas, external connections, third-party services, or changes to the registered historical result manifest. Isolated implementation requires only Python 3.12 standard library.

- Raw workbook: 588,632 bytes, SHA-256 `d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14`.
- Capture receipt: SHA-256 `a5f213e599885f5567950021543b8410fd40ff4b094906f3903e708201082bc3`.
- Two final repeat local aggregate files: 61,769 bytes each (including stdout newline), identical SHA-256 `fb557c6a1e59f5ddaa58cded1dd716f9cb7f3b9c1158d53c913b6074e9e88248`.
- Embedded canonical pre-digest aggregate SHA-256 `deedb40d8493e2ef60fdb79d2ecd06405b7598fbc64c4dd588dc2e7415fe91aa`.

## Actual evidence

803 monthly observations from January 1960 through November 2026, continuous unique labels; 19 selected energy, agriculture and metal references. WTI has 264 leading months missing (539 observed); Australian coal 120 (683 observed), Japan LNG and gas index 204 each (599 observed), remaining 15 references complete. No interior or trailing missingness in selected sets. Missing is not zero. Four #VALUE! cells observed in an unselected rice series; that series is not admitted. Iron ore remains excluded: column header $/dmtu conflicts with description's spot USD/dry ton and historical contract US cents/dmtu. Underlying source/commodity definitions and units were not homogenized.

24 features: 19 quoted monthly percentage changes requiring a strictly adjacent month pair, plus Brent–WTI and EU–US gas spreads ($/bbl and $/mmbtu), gold/silver, wheat/maize and copper/nickel dimensionless same-unit ratios. The Brent–WTI spread has 539 jointly observed months, range -5.3 to +27.3 USD/bbl. The World Bank workbook describes structural changes including Australian coal to futures in February 2022, European gas definition changes, soybean origin/product/market changes, selected metals changing from cash to settlement, and gold from London fixing to spot average in June 2025. Explicit known transition-month exclusions applied to adjacent changes only; list is not exhaustive. Levels and cross-commodity spreads/ratios may still be affected by definition changes. Gas index weights can change periodically (not independently modeled). Japan LNG October/November 2026 are provider-estimated; those two quote-change pairs are excluded, leaving 596 admitted adjacent-month changes, last eligible September 2026 (stale at observed December capture). The observed estimate statements do not validate any value.

## Timing and licensing

The [World Bank catalog](https://datacatalog.worldbank.org/search/dataset/0038238/commodity-prices-history-and-projections) describes a usual second-business-day update. No actual historical issue time, holiday calendar, first release or revision vintage is supplied. Emulation uses the second Monday-Friday date of following month, next UTC midnight plus 0, 3 or 7 calendar days, and two-calendar-month age cap. It is explicitly a proxy, not an assertion that any historical quote was available at that time. Hypothetical UTC clips use the first, fifth, tenth and fifteenth of each month 2016–2024, 108 labels per day-of-month. Strict capture mode blocks every historical label. At exact observed 2026-12-26T04:41:33.854842Z, Brent–WTI is supported by latest Nov2026 observations and immediately before is unavailable. In the proxy, fifth-day Brent–WTI has all 108 labels age one month at delay0, all age two months at delay3 or7. Tenth-day delay7 yields 61 labels age one, 47 age two. This is sample timing sensitivity under disclosed assumptions, not forecast/model evidence.

**Attribution:** World Bank, Commodity Price Data (The Pink Sheet), 2 December 2026 edition, [source workbook](https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx). Catalog metadata says CC BY 4.0, with [World Bank licensing terms and third-party limitations](https://datacatalog.worldbank.org/public-licenses). Source Description names non-World-Bank sources in 17 of 19 selected references. Country/market-specific commercial redistribution rights have not been cleared. Raw workbook and market records remain private/local. This audit only exports derived coverage, range and availability counts. No registered holdout has been reopened, no market forecast or trading activity performed.
