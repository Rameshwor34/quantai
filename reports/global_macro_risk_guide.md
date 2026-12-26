# Local three-source macro risk description (M1313–1320)

This fixed descriptive research protocol compares adjacent monthly mean levels across three FX references and three USD commodity series under lagged four-area BIS policy-rate sign consensus. It is neither a trading strategy nor a forecast, held-out evaluation, proof of edge, causal effect, a portfolio risk calculation, valuation or commercial rights clearance. No market data is distributed with the implementation.

## Reproduce privately

From the repository root using the project's Python environment:

```powershell
$source = "C:\path\to\private-pinned-source-folder"
python scripts/audit_global_macro_risk.py --source-dir $source --receipt "C:\private-output\macro-risk.json"
python scripts/audit_global_macro_risk.py --source-dir $source --receipt "C:\private-output\macro-risk.json" --verify-sha256 <printed-digest>
```

The six required source and source-receipt files are fixed to the local pilot capture admitted by existing native BIS, ECB and World Bank parsers. Their exact identities, source metadata and terms are embedded in the aggregate receipt. A fresh location is required for creation; the verifier independently recomputes bytes against the explicit pin. No network use, no overwrites, no source data copied. Keep reports and inputs private until applicable data rights have been reviewed. The native ECB module's zoneinfo requirement may require already-installed timezone data.

## Fixed study design

Three non-overlapping windows (2000–07, 2008–15, 2016–24), determined before running computation in this implementation, not a historical preregistration. USD per foreign-currency unit (EUR, JPY, GBP) averaged over common valid ECB reported dates; fewer than 15 days, missing selected currency, or an edge gap over 4 calendar days excludes the entire FX month. No exchange-calendar proof. World Bank crude oil average, copper and gold monthly average nominal USD commodity levels. Adjacent month percent change of these averages is not a holding-period, total, or executable return. No skipped months or forward filling. Units normalize by dividing same-series levels; source clocks remain asynchronous.

US, euro area, Japan and UK BIS monthly policy rates; compare two adjacent months ending 2, 3 or 4 months before target month. Sign-consensus regimes distinguish unanimous nonfalling (some rising), unanimous nonrising (some falling), all unchanged, and mixed. No source-area substitution, weighting, or lag selection. These offsets do not establish actual historical availability or causal ordering of revised releases. Capturing these bytes now cannot reproduce historical information sets. One joint outcome cohort across all six series and all three lag variants, with overlapping missingness reasons and area-level coverage. Compare separately against the full six-series outcome-only cohort to expose possible selection effects.

Every cell reports counts; below 12 months, metrics suppressed. Negative-month count, at/below -5% count, mean absolute monthly level change, and both-negative and both-at/below -5% pair counts. Leave-one-calendar-year-out range for mean absolute change only if every omission preserves at least 12 observations and two distinct years exist in original cell. Not a confidence interval, independent test, calibrated risk limit or evidence of investability. Exact rational level change rounded ties-to-even at 1e-8 percentage-point ticks; aggregate mean uses integer ticks and same rounding. No time series, raw rows, dates of observations, positions or model signals exported.

## Observed local pilot findings (captured historical data, not evidence of alpha)

The actual private aggregate receipt was produced twice byte-identically (55,632 bytes; SHA-256 1425ac710ca6c3e3c3d4f6ea2d49792a51b235ba8ce8cab6f6cb65815038b91e; inner aggregate digest 1bf39ac6ac24f96d0bd6f3330c6ff0f0ac688f5a5136a216cc4eb4fb91162d7d). Local source re-verification produced exactly the same digest. No raw records are provided here.

- All 300 scheduled target months had six complete target series. Only 183 were eligible on the fixed common policy-regime cohort; 22/96, 66/96 and 95/108 in chronological windows. All 117 excluded months are attributable to the Japan policy series. BIS metadata explicitly indicates no policy rate from April 2013 to September 2016; no-rate history must not be coded as unchanged. The earlier window has especially limited policy coverage.
- Regime labels matched for lags 2 and 4 in only 10/22, 44/66 and 53/95 months. Rare mixed-regime cells are suppressed, not interpreted as absence of risk. Results depend on lag and coverage.
- Comparing complete outcome-only and policy-conditioned cohorts (descriptive only) demonstrates why an institutional pilot needs explicit sample-coverage controls. Commodity monthly change magnitudes in these samples exceed the selected FX magnitudes, but the two sources' averages do not share an exact clock; this is not a recommendation or risk ranking of assets to trade.
- The full and restricted cohorts differ, so do not treat regime-conditioned statistics as representative of all market months. No data repair, model tuning or extra source acquisition was performed.

## Institutional pilot acceptance criteria

A prospective reviewer can independently confirm source pins, reproduce receipt bytes, inspect coverage and sample suppression, audit direction and units, and examine lag sensitivity without sharing proprietary data. They would need actual issue-time archived vintages, instrument histories, execution-grade quotations, licences, a predeclared independently evaluating holdout and portfolio mandate before any operational or performance claim. This report does not identify a buyer, estimated revenue, savings, value, or approval.
