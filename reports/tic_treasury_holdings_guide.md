# Treasury TIC cross-border holdings: M2177–2184

This is a genuinely different research source from Treasury yield curves, CFTC positioning, BIS policy rates, ECB exchange rates and Fed H.10. It measures securities **positions**, selected net US sales and price valuation changes; it does not measure total foreign USD assets or country-level beneficial ownership.

## Eight acceptance gates

| Milestone | Evidence and value |
|---|---|
| M2177 | Official Treasury Table 3 captured once, HTTP 200, text/plain, 462,208 bytes, no fee/key/account; independently pinned capture receipt. |
| M2178 | Strict 10-column tabular signature and headers distinguish total, long and short positions/net sales; 91 code panels ×82 complete native monthly labels (7,462 rows). |
| M2179 | Exact displayed integer USD millions; native negatives allowed only in sales/valuation, explicit n.a. retained, no forward-fill, inferred zero or country-name joins. |
| M2180 | Scope/date/identity gates distinguish 37 pre-break months (Jan2020–Jan2023) from 45 expanded-SLT months; price valuation backfilled to Feb2023 only after first published Apr2024. |
| M2181 | Fixed holdings decomposition and flow identity counts with complete support and ±1 display-million tolerance; short flow delta identity is construction, not independent verification. |
| M2182 | Adjacent same-window long and total stock delta less net and price valuation exposes unallocated other changes; never imputed as purchases/sales; fixed Japan, mainland China, UK, Canada, grand total, official and nonofficial native codes. |
| M2183 | Exact same-month context with previously admitted Treasury 2y/10y, ECB USD/EUR and H10 broad USD; separates independently last native day equality and existence of shared market date; no lookahead assertion or predictive study. |
| M2184 | Offline deterministic aggregate-only receipts, two byte-identical actual replays plus verification; generated tests and lint, fresh receipt write. No raw rows, order path, commercial clearance, or model ranking. |

## Official source and interpretation

- [Treasury TIC system](https://home.treasury.gov/data/treasury-international-capital-tic-system), [Table 3 definitions and reporting history](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/tic-forms-instructions/securities-b-portfolio-holdings-of-us-and-foreign-securities), [direct official TSV](https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt).
- [October 2026 release](https://home.treasury.gov/news/press-releases/sb0712), [calendar](https://home.treasury.gov/data/treasury-international-capital-tic-system/release-dates-of-tic-data/). The October label was released December 15 at 4pm Washington DC time, with November scheduled January 19 2027; publication schedules shift with closures. Capture on December 26 proves byte retrieval only, never the historical first publication or that the earlier versions were identical.
- [April 2024 valuation release](https://home.treasury.gov/news/press-releases/jy2267) and [FAQ](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/frequently-asked-questions-regarding/ticfaq2): expanded SLT changed the transaction reporting basis in February 2023; valuation represents price changes and other changes can include changes of custodian location, reporter population and foreign-to-foreign transfers. Previous June benchmark revisions also occur.
- [Treasury site policies](https://home.treasury.gov/subfooter/site-policies-and-notices) and [Treasury privacy/disclaimer](https://home.treasury.gov/footer/privacy-act/privacy-policy): free public access is verified; no explicit dataset-specific commercial licence established, no warranty against privately held rights. Source attribution to US Treasury TIC. Research local only, no commercial permission inferred or raw redistribution. ECB and H10 source rights remain governed by their own policies.

The source includes overlapping geography/memorandum aggregates, international/resional organisations, official/nonofficial slices and grand total; these cannot be summed as independent country assets. Fixed selected identities use codes 42609 Japan, 41408 mainland China, 13005 UK, 29998 Canada, 99996 grand total, 99990 official, 99991 nonofficial. Geography is mostly custodial reporting, not necessarily ultimate owner nationality. Total position = long position + short position at display precision where both available. Total net US sales = long net + estimated short net where available; positive denotes increase in foreign position from net sales, not necessarily total stock increase. Short flows are estimated from monthly position differences with zero estimated price valuation. Residual = delta_long_position - long_net_US_sales - reported_long_price_valuation (or analogous total). Never call residual an error or assume it is independently observed flow. The source reports integer USD millions, not executable prices or returns. Windows fixed at Jan2020–Jan2023, Feb2023–Dec2024, Jan2025–Oct2026; no boundary crossing in adjacent changes.

## Actual aggregate findings

7,462 native rows and 82 labels per code, but 1,312 total stock and short stock cells explicitly unavailable; all long position cells numeric. Total net sales missing 4,087; long net and valuation each missing 3,367 (=91×37); short estimated net missing 1,386. These are missing—not zero. Grand total reports complete stocks, and the long+short position identity is exact on all 82 labels. Complete total net sales split exactly over 45 post-break months. Adjacent estimated short flow identity exact for 36+22+21=79 within-window transitions. No independent validation claim for this tautological comparison.

Grand total long-position residual beyond net sales and price valuation is nonzero on every one of the 43 eligible post-break adjacent months, all outside ±1 displayed million. This is an important reason not to label monthly changes in holdings as foreign purchases. Absolute residual totals were USD 493,202 million across 22 Feb2023–Dec2024 within-window transitions and USD 371,662 million across 21 Jan2025–Oct2026 transitions. These sums are not economic loss, nor cumulative signed flows. Actual use of a source excluding all the caveats would mislead. Four source families share monthly support 37/37, 23/23, 22/22 respectively; last independently valid market dates equal 35,22,22; shared exact date exists each month. TIC stock is end-month, daily rates and indexes have distinct observation calendars/times, currently latest revised source; historical as-issued admissibility is zero.

## Replay (local private source folders only)

Source pin SHA-256: 1da91a86315d09d9624b88c33c415d963d3b005b1b7bf9f0d202f1f307aa50f9.
Capture receipt pin: 75223cb93ff98c81987fbf0b31dce48a755fbbc37b4c6e17c7cf6559898bf3a8.
Official GET started 2026-12-26T09:59:30.558058+00:00, completed 09:59:41.186296+00:00.
Native payload and receipt remain ignored/private. No new automatic download is present.

Use project Python environment and original/private paths:
```powershell
python -I -B scripts/audit_tic_treasury_holdings.py --tic-source-dir PRIVATE_TIC --archival-source-dir PRIVATE_TREASURY_ARCHIVE --current-source-dir PRIVATE_TREASURY_CURRENT --ecb-source-dir PRIVATE_ECB --h10-source-dir PRIVATE_H10 --receipt NEW_RECEIPT.json
```
Repeat into a different fresh file, then use the same command with `--verify-sha256 db91473b3e2df9a3ad924a09c743c9017bbb686d99a92c09086d8de6ad30f8ca` against existing receipt. Exact actual output digest db91473b3e2df9a3ad924a09c743c9017bbb686d99a92c09086d8de6ad30f8ca; canonical interior digest 003ca9fb736108705c5068679db5c07598f5a058419ef466c8e7e4ffc6cd1bfa. Focused generated tests 25 passed, Ruff passed. This is an offline reproducibility check, not a dated independent witness, commercial data feed, or evidence of forecast alpha.
