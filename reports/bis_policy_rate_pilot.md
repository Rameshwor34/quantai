# BIS global central-bank policy rate archive pilot (M1161–M1168)

**Research and education only, aggregate-only diagnostics.** The BIS latest historical bulk archive is not a first-publication vintage, a continuous single-instrument series, an exchange calendar or forecast/trading evidence.

| Milestone | Deliverable and practical/research value |
|---|---|
| M1161 | Pinned source and capture receipt hashes, exact single CSV ZIP member with bounded decompression and no extraction; protects input identity. |
| M1162 | Strict wide date axes, daily vs monthly interleaved column membership, 49 area identifiers × 2 frequencies, title/series metadata; preserved as 98 distinct series. Prevents mixed frequencies and accidental duplicate/jurisdiction joins. |
| M1163 | Four-decimal annual percentage quotation admission and exact integer units (one tick 0.0001 percentage points), explicit NaN vs blank vs zero, negative and legitimately extreme historical rates preserved. Enables transparent no-clipping, basis-point arithmetic and missingness coverage. |
| M1164 | Provider definition/metadata case checks, including historic national vs euro-area IDs, US corridor midpoint, euro steering instrument switch, Japan and Argentina no-rate intervals. Avoids presenting heterogeneous or spliced references as equivalent policy settings. |
| M1165 | Per-area direct monthly vs last observed same-month daily mechanical comparison, source-month coverage, stale last-day witness and daily-only months. Finds source discrepancies without asserting an independently verified last business day. |
| M1166 | Same-day and same-month seven exact matched-country differential pairs, basis-point ranges and adjacent-calendar-period increase/decrease/equal counts; gap pairs excluded. Supports historical monetary divergence analysis without inferring trades or policy committee decisions. |
| M1167 | Exact capture-only clock and separate hypothetical period-end+7/14/28 calendar-day release proxies, age gating and no same-period observation. Gives timing-sensitivity evidence without historical as-issued or forecast claims. |
| M1168 | Reproducible aggregate-only CLI, 16 focused tests and lint, twice byte-identical full actual dataset audit. Documents provenance, terms and limitations for independent review. |

## Reproduce

```powershell
python -I -B scripts/audit_bis_policy_rates.py --source-dir <explicit-local-pilot-folder>
```

Only the exact local ZIP and capture receipt are read; no raw data writes, downloads, evaluation labels, or changes to the registered financial holdout. The CLI prints aggregate JSON. Source capture is 2026-12-26T04:59:06.651088Z.

- ZIP `WS_CBPOL_csv_col.zip`, 284,869 bytes, SHA-256 `3b6083d6c3ff64e603890ded24f69aa1895fea1039667b73468f7c9adadbb54d`.
- Uncompressed exact CSV member 5,550,505 bytes.
- Capture receipt SHA-256 `9506b2c8da636a256ffdf44345e40a314c45c1937f4ada2124b8e70c060da427`.
- Two final aggregate outputs of 126,889 bytes (including stdout newline) identical SHA-256 `96c28faf2bbe2c9838228ed5718846a8f5f6c0484ac517f5541776ed4a53dd2b`; embedded canonical pre-digest SHA-256 `d557bdac741dc7b2923fd797c858acd90de363152f5a4f96f71a91966ae874dc`.

## Measured actual evidence

98 rows: 49 distinct reference area IDs and both D/M frequencies. Strict interleaved axis of 29,940 daily calendar labels from 1945-01-01 through 2026-12-21 and 983 monthly period labels Jan1945 through Nov2026. 640,881 nonmissing daily and 25,156 monthly rates, 70,269 explicit NaN states across frequency-specific columns. Wrong-frequency observation cells all empty. Annual percentages are end-of-period policy/reference rates, not holding-period returns. Daily source maximum historic Brazil 790,799.14% annual quotation preserved rather than silently clipped; negative values occur in DK, JP, CH, SE, HR. Blank is not zero; missing cells not imputed.

The direct monthly and last valid daily same-month mechanical comparison has 25,156 jointly observed area-months and 25,144 exact equalities; 12 differences across DK, HK, IN, MY, PT, RS, SA and SE; largest absolute difference 428 bp for RS. No monthly value lacks a same-month observed daily row; two daily-only months inside monthly axis (Argentina and India), 35 daily months outside monthly axis (December 2026). There are 26 exact matches even though last valid daily row is more than seven calendar days before month end. For Japan April2013, source month retains a value from April3 (27 days before month end), notwithstanding subsequent no-rate period. The BIS says monthly corresponds to last business day; our mechanical check does not establish actual business dates, timestamp semantics or source errors.

Provider compilation notes identify policy instrument definitions, switches, corridor midpoint and other substitutes. For US the earlier effective rate is distinct from post-1985 target midpoint. Euro area steering instrument changes on 18 Sep2024, producing a September monthly level difference −75bp (not pure committee action). Japan declared no-rate interval Apr4 2013–Sep20 2016 has zero daily observations across 1,266 calendar labels and zero monthly observations across 40 complete intervening months. Argentina metadata says no policy rate from July10 2025 but one daily record exists at/on boundary after start; monthly last June2025. No boundary correction guessed. Ten historical national series have no post-discontinuation observed monthly or daily levels; Greece (24) and Croatia (236) share pre-discontinuation month labels with distinct euro-area series. No national-to-euro splice is performed by QuantAI. Known case notes are not an exhaustive taxonomy of historical instruments.

Seven pairs use exact same labels at each frequency (US minus XM, JP, GB, IN, CN, CH, BR). For monthly US–XM 335 joint months, mean +42.7313 bp, range −275..+275bp and adjacent changes 55 up, 43 down, 236 equal. Daily US–JP has 21,850 joint dates and 500 skipped gap transitions instead of claiming adjacent changes across missing dates. These are differences between published rates and changes thereof, not tradable carry, real-rate differentials or observed committee votes.

## Publication clocks, source rights, and evidence limits

[Official BIS data page](https://data.bis.org/topics/CBPOL) defines nonseasonally adjusted annual percentage policy rates at daily/monthly end-of-period, generally released around mid-week with month-end quotation conventions. Exact historical first-release timestamps and revisions, local timestamp/holiday calendars are absent. Capture-only has zero historical supported decisions on 216 hypothetical UTC day-1/day-15 labels in 2016–24. The alternative proxy waits until UTC reference period completion then 7, 14 or 28 calendar days; age caps 35 daily days and two monthly calendar months. For US–JP daily proxy 7,14,28 supports 198,197,196 labels and rejects 18,19,20 as stale. For US–XM monthly all 216 supported under each assumed proxy, maximum age two months. Strict observed capture exact support is separately measured, and immediately before capture blocked. These are assumption-sensitivity counts, not proof of data availability in a past live system.

**Attribution:** Bank for International Settlements (2026), Central bank policy rates, BIS WS_CBPOL 1.0 (dataset), [source](https://data.bis.org/static/bulk/WS_CBPOL_csv_col.zip), accessed 26 December 2026. [BIS permitted use terms](https://data.bis.org/help/legal) include source attribution, no misleading affiliation, marking unofficial translations, and no additional charge to subscribers/users attributable to inclusion of BIS statistics in commercial products. No commercial clearance is claimed. Raw source remains local; no additional charge or source redistribution is authorized or performed. No market labels were joined, no locked holdout reopened, no forecasts or live trading performed.
