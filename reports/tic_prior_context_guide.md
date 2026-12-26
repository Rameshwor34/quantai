# Prior-month macro context and TIC decomposition (M2209–2216)

This is an exploratory retrospective descriptive benchmark using the existing privately pinned official US Treasury TIC, Federal Reserve H.10 trade-weighted broad USD index and Treasury nominal rates. No new source acquisition, model selection, trading returns, security orders or claims of economic cause. The underlying later outcomes were previously examined; these are not independent holdouts.

## Acceptance milestones

| Milestone | Check/value |
|---|---|
| M2209 | Independently pinned native source admission (existing official files and receipts only); freeze actual revised-source classification and public-source research restrictions. |
| M2210 | Monthly exact rational H10 means using numeric observations >=15 days and >=75% of actual weekday labels, nominal Treasury 10y−2y par slope using >=15 same-date valid tenor pairs; no fills. |
| M2211 | Fixed prior-observation context at two completed-month lag; H10 feature-month mean compared to median of exactly 12 preceding monthly means, excluding feature month; sign of same feature-month average yield slope, ties separate. Gaps withhold classification. |
| M2212 | Fixed post-expansion TIC windows and seven distinct selected code panels; reject February2023 predecessor across window and January2025 predecessor; require positive prior stock, known total/net/valuation; no screening by outcome magnitude. |
| M2213 | Exact rational parts-per-million of prior TIC stock separate delta stock, reported net sales, long-price valuation and remaining other change; additive identity without floating rounding or pretending residual is flow. |
| M2214 | Compare each fixed category with same-support unpartitioned unconditional descriptive benchmark; all nine cells including empty/ties; exact mean, median, absolute means, count; support <6 flagged, no p-values or selection. |
| M2215 | Fixed 1- and 3-month lag sensitivity on intersection support shared with primary lag2; label migration measured, no rank of lag/strategy or revised parameter choice. |
| M2216 | Actual private deterministic aggregate receipts and offline verification, no raw monthly data or forecasts exported; 24 generated tests + lint. |

## Design and interpretation

H10 is a trade-weighted nominal USD index ([Fed](https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm), [methodology](https://www.federalreserve.gov/releases/h10/h10_technical_qa.htm)), not bilateral exchange rates or a tradable investment return. The Treasury 2y/10y nominal par rates use annual percentage conventions, not holding-period return ([definitions](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve)). TIC Table 3 ([native TSV](https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt), [metadata](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/tic-forms-instructions/securities-b-portfolio-holdings-of-us-and-foreign-securities)) includes custody-geography positions, US net sales and long price valuation. Revised SLT sales and price valuation begin February 2023, valuation first published April 2024. See [official FAQ](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/frequently-asked-questions-regarding/ticfaq2) for other changes, which can include custody country shifts, reporting panel changes, foreign-to-foreign sales, and other changes beyond net/valuation. No beneficial-owner inference. Public download verified in preceding source captures; [Treasury disclaimer](https://home.treasury.gov/footer/privacy-act/privacy-policy) and [Federal Reserve terms](https://www.federalreserve.gov/disclaimer.htm) apply; no commercial clearance or raw redistribution.

For target month \(t\), feature month \(f=t-L\) where L=2 fixed primary. Compare mean H10 observed index points in f to median of prior 12 complete admissible monthly mean values, ending f−1; assign below/equal/above. Cross with sign of f's mean daily same-pair Treasury 10y−2y slope to produce nine explicit states. No future observation label can enter classification. L=1 and L=3 are sensitivity, not alternatives selected after inspecting outcomes. These are *observation month* lags and do not establish contemporaneous as-issued availability. All files captured in Dec2026; historical data can be revised. There is no real-time retrospective forecast, or simulated historical availability claim. The previous known results are development context; labels are predeclared for this study, not an externally timestamped preregistration.

For each complete adjacent native TIC row, exact rational ppm (not returns) = 1,000,000 × component / previous displayed total holdings. Components delta total position, reported net US sales, reported long price valuation, and other residual = delta−net−valuation. All share same positive denominator so additive identity holds. Using prior holdings normalizes scale only; does not make these comparable investment performance, especially official/nonofficial and country panels overlapping. Never average across codes as independent evidence. Windows Feb2023–Dec2024 and Jan2025–Oct2026; omit cross-window changes. No confidence or causal claims; serial dependence, calendar regime effects and sparse groups prevent naive inference.

## Actual finding

All seven selected panels have 22 and 21 complete same-support outcomes in the two windows. Primary states counts for 2023–24: above/negative 11, below/negative 9, above/positive 2, other six states empty. 2025–26: above/positive 7, below/positive 14, seven empty. Thus 2023–24 above/positive is sparse and there is no support for inverted-slope states in later period. Changing lag1 changes 4 and 3 labels; lag3 changes 5 and 3 labels. Same sample denominators throughout. Do not interpret differences across periods as holding everything else constant.

Grand total example, arithmetic means approximate ppm of previous displayed stock (actual receipt uses exact fractions):

| Window/state | n | Stock delta | Net sales | Price valuation | Other residual |
|---|---:|---:|---:|---:|---:|
| 2023–24 all |22|7962.4|7666.3|892.3|-596.2|
| above/negative |11|13359.6|8673.3|5543.9|-857.6|
| below/negative |9|4058.5|8427.6|-3894.6|-474.6|
| above/positive (sparse) |2|-4154.3|-1297.6|-3151.0|294.3|
| 2025–26 all |21|3830.4|4566.5|-1245.6|509.5|
| above/positive |7|7692.3|8723.7|-1206.1|174.7|
| below/positive |14|1899.4|2487.9|-1265.4|676.9|

A descriptive contrast in 2023–24 inverted slope groups appears largely in valuation rather than gross net sales. The sparse 2-observation above/positive cell even changes the sign of mean net sales as lag changes: +2789.2 ppm at lag1, −1297.6 at lag2, +442.6 at lag3. In later window, above/positive versus below/positive mean stock difference remains positive across lag1/2/3, but this cannot demonstrate prediction or causation; same historical outcomes and short, nonrandom cohorts. No lag is promoted. The value is transparent decomposition and the ability to identify when an apparent conditional association is dominated by a distinct accounting component or unstable sparse support.

## Local verification

Existing private sources only: TIC capture sha 75223cb93ff98c81987fbf0b31dce48a755fbbc37b4c6e17c7cf6559898bf3a8, H10 capture sha 04f93700f0b2334640ca0e6e2435c83946fe5dbf4bd24133eac62c143335c5ba, Treasury archival/current pins native modules. No raw files are included in source control.

Run with local project Python environment:

    python -I -B scripts/audit_tic_prior_context.py --tic-source-dir PRIVATE_TIC --archival-source-dir PRIVATE_TREASURY_ARCHIVE --current-source-dir PRIVATE_TREASURY_CURRENT --h10-source-dir PRIVATE_H10 --receipt NEW_RECEIPT.json

Repeat into fresh filename and verify existing receipt by adding --verify-sha256 a446d69e1bc7edfecbbf92c501c752b9732e36e891779d6aed876e84938e95fc.
Two actual byte-identical receipts with that exact SHA-256; canonical aggregate interior SHA 82e6eaef3ab2916efe88e024186c3e4c4a2fa523994453193364eb95168ad3bd. 24 generated tests passed; lint clean. This is an internal reproducibility artifact, not independent commercial certification.
