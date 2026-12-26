# Official CFTC 2019–24 futures positioning: longitudinal admission and completed-week baseline (M1473–1480)

This expands the existing 2024 sample with five genuinely new free official Traders in Financial Futures (TFF) futures-only annual archives. Focused on globally traded US-regulated CME financial futures: EUR FX, Bitcoin, micro Bitcoin, and E-mini S&P 500. These are market-level futures positioning reports, not spot crypto or equity-index holdings, not individual accounts or all global exchanges. Research only; no financial advice, investment signal, live activity, forecast performance or commercial clearance.

## Data acquisition and exact manifest

Official [annual historical archive links](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), [web policy and disclaimers](https://www.cftc.gov/WebPolicy/index.htm), [public-domain and third-party content caveat](https://www.cftc.gov/sites/default/files/cftc/cftcprivacy.htm), [release schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm), and [December 2026 release change](https://www.cftc.gov/PressRoom/PressReleases/9336-26). Acknowledge CFTC. Review possible third-party and commercial rights; raw distribution not authorized. All five exact official annual links were fetched once, without authentication, for 2,353,563 bytes total (under 8 MB), no charges. Reuse original 2024 financial ZIP (563,591 bytes), no second download. Private local copies outside Git checkout.

| Year | ZIP filename (official link base https://www.cftc.gov/files/dea/history/) | Bytes | SHA-256 |
|---|---|---:|---|
| 2019 | fut_fin_txt_2019.zip | 454803 | 631b31880d513072aa50d63117c896184dd35db3cc8fcdd6debd80197ee7a661 |
| 2020 | fut_fin_txt_2020.zip | 430721 | c90d98d94db708772d669f263fb8061c75f8a7f681ba231fb21247e5c9798e6b |
| 2021 | fut_fin_txt_2021.zip | 466549 | 5c929991038c70ae2501661b6d442b9e784d3c29d3166ceac2e21b45ac93d56a |
| 2022 | fut_fin_txt_2022.zip | 494559 | 94c9c1fdee9dfbe377a09923ddfe26b88d3460605dd076081f221ad367d88601 |
| 2023 | fut_fin_txt_2023.zip | 506931 | 43c3dbdd4d01fceefad5e457003751cdc0974c7cf46097b322e26e9e2fe44d7a |
| 2024 | fut_fin_txt_2024.zip | 563591 | 3f00585741a7cf76c207df640951d644dd91ff22a1106b38ca37a2469c765637 |

New cftc-fin-2019-2023-receipt.json SHA-256 d0313db77752b315d10647889eb3372e5d78d898cfa11de6dc8cf0ac6abfbfc4. Original 2024 cftc-source-receipt.json SHA-256 2202df30aa10f5be64b80bf5da2d6f19c61b50e65c2e0379a8e755a2f48df5d0. The new receipt records request start and response-completion clocks on 2026-12-26. The prior 2024 receipt logs request start only. Neither establishes historical as-issued data. Expanded contents and full headers separately pinned by code; exact one bounded member, duplicate-free contract/date rows and futures-only scope. These eight files required in a private source folder (2024 disaggregated ZIP not required).

## Reproduce offline

```powershell
python scripts/audit_cftc_position_panel.py --source-dir "C:\private\cftc-multiyear-private" --receipt "C:\private-output\cftc-panel.json"
python scripts/audit_cftc_position_panel.py --source-dir "C:\private\cftc-multiyear-private" --receipt "C:\private-output\cftc-panel.json" --verify-sha256 <printed-digest>
```

Stdlib-only (also works with Python -I -S -B). Exact source byte/schema/coverage check and receipt recomputation; new file only, no network. No source position rows copied to output.

## Fixed descriptive and retrospective baseline protocol

Keep exact as-of dates including the two observed Monday labels 2020-12-21 and 2023-07-03; don't treat them as Tuesday reports or bridge seven-day gaps. 2019 Jan 1 is missing from official archive. Chronological six calendar years, four fixed known contract codes (EUR FX 099741, Bitcoin 133741, micro Bitcoin 133742, E-mini S&P 13874A). Preserve code, market-region-commodity identity and provider unit/name labels; name difference alone does not establish economic change. First observed label not listing date. Nonzero exact integer position identities (aggregate category, reportable/nonreportable and open interest) quarantined; no repair. Compare three-core and four-market common observation dates; no pooled unit conversions.

For the optional baseline, the retrospective issue time is target report date d at 00:00 UTC, with target percentage change in open-interest contract count from d-7 to d. Exact arithmetic rational rounded ties-even to 1e-8 percentage-point ticks. Require a complete chain d, d-7, d-14, d-21, d-28, all valid/reconciled same contract, literal unit label, market-region-commodity identity. No forward fill. Known-after hypothetical clock is report date + 4/8/14 calendar days at 00 UTC, strictly earlier than issue. Therefore persistence forecasts use exact prior weekly interval ending d-7, d-14, d-21 respectively. All three lag proxies and zero-change comparator evaluated on the identical complete chain; no lag selection or model training. Target denominator and endpoint are retrospective labels; only prior completed intervals used for a prediction number. Separately compute same-target-label metric intersections for three core and all four markets, never pool raw contract counts/errors across markets. Compare fixed zero-change against previous completed weekly change using MAE and exact paired total absolute-error difference, suppressed if fewer than 20 targets. No price return prediction, tradeable signal or model/edge claim. This is a retrospective emulation, not genuine prospective evaluation; actual processing clocks, delays, revisions and release vintages unknown.

## Actual private aggregate findings

Two independent executions and source recomputation matched 33,509-byte receipt SHA-256 d74b9fb2752acca5d6e57bc37fcbd7ec1847dfc15a5cb7ff83d626a3e9674087; inner digest e02abbcc384cd3c7df6028d3515130399cba8e5551ca5450fdf3afa26ff8094c.

- Across 2019–24: 16,157 source rows, 313 report labels, 755 unreconciled rows across three consolidated codes. No selected individual code reconciliation failure, no missing data repaired or unit conversion.
- Three core codes have 313 common reconciled observation labels. Micro Bitcoin first observed 2021-05-04 (192 observed labels, 35 in 2021 then 52,52,53); absent in 2019/20. All selected literal unit and market-region-commodity identities stable across their observed periods; E-mini S&P provider-name label changed once. This does not prove continuous economic equivalence or listing dates.
- Exact common retrospective weekly targets for core: 48,50,49,52,47,53 (299); all-four: 0,0,31,52,47,53 (183). Holiday-shifted and missing chains excluded explicitly.
- Zero-change baseline outperformed previous completed weekly change in every 66 unsuppressed per-code/year/lag comparison, in all 54 core-common comparisons, and all 48 four-market common comparisons. Thus even the simpler OI persistence idea fails this specified test; no model, predictive edge or trade recommendation should be inferred. This is a useful negative baseline benchmark, not a definitive statement about markets, genuine historical prospective skill, or future performance.

A prospective institutional reviewer can reproduce exact provenance, compare observed coverage and suppressed cells, inspect strict lag boundaries and retain the negative finding. Future research would need timestamped as-issued releases, validated market data rights, a new predeclared untouched evaluation, and separately modeled execution and portfolio risk before operational assertions. No customers, fees, source redistribution, savings, valuation, credentials, order or live trade.
