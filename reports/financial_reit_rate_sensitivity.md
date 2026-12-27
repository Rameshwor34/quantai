# Financial audit B28 — generated REIT income and rate-sensitivity review

Q034 calls for REIT-specific total returns, rate sensitivity and a
separate benchmark. The generic fund/NAV and distribution classification
lanes remain unchanged. This generated-only lane uses separate fictional
equity-REIT and mortgage-REIT exposure labels, a separately declared
income-inclusive reference, exact fixed-unit economic arithmetic, and
a frozen prior-block contemporaneous rate association. It does **not**
establish real legal REIT status, verified holdings, real total returns,
real interest-rate exposure, any causal or out-of-sample market forecast,
licensed data, or investment advice.

## Opening identity, matched income and missing coverage

The fixture comprises three fictional securities, all in one stipulated
currency, with explicit classifications and leverage/interest repricing
assumptions known strictly before opening. Each period has a distinct
complete declared opening member roster and independent weight snapshot;
late membership/classification, missing constituent returns, incomplete
weights and unnormalized weights do not become an investable cohort.
Shared adjacent price/rate endpoints must agree. This is a repeated
fixed-opening diagnostic, not a self-financing continuous portfolio or
an actual index.

At exact native endpoints, for one unchanged raw price unit
(P_0,P_1), price return is (P_1/P_0-1). Gross cash paid per
opening unit is explicitly categorized as ordinary income, special
income or return of capital (stated classification only, no tax/basis
inference). Holding return is
((P_1+D_{ordinary}+D_{special}+D_{capital})/P_0-1).
Cash is retained without reinvestment through the endpoint; no adjusted
prices, FX, fees, withholding, corporate-action reconstruction or
reinvestment are assumed. An independently asserted no-split fixed-unit
coverage claim published after period end is required. Unique security
entitlements have ex/payment-due/actual stipulated settlement and
publication/observation clocks. A late, unknown or unpaid entitlement,
incomplete coverage or unsupported unit continuity withholds full return.
Known paid-only arithmetic and known pending amounts remain explicitly
labeled, not substituted for full returns. Due dates alone are not
settlement. The reference composition weights cover the full declared
roster and sum to one; missing positive weight mass is preserved
without renormalization, following the native constituent replay rule.
The P1 reference arithmetic is cross-checked by independently passing
hand-calculated exact component returns into that native replay.

P1 exact witness: E1 raw mark 100→98 and 1 ordinary, 0.5 special,
0.25 return-of-capital cash yields -0.25% (price -2%).
E2 80→82 plus 0.5 yields +3.125%; M1 50→48 plus 1.25 yields -1.5%.
Equal-weight equity cohort return 23/1600, mortgage -3/200; the
separate `FICTION-INCOME-BENCH` with weights 25%, 25%, 50% has
return -1/3200. The category difference against that same-period
reference is not alpha or a cost-adjusted tradable performance claim.

## Rate sensitivity vs annual debt-service assumption

The fictional reference level is in integer basis points at the
same endpoints as the economic returns. The change is closing minus
opening, not a bond total return or a future-issued signal.
For each cohort/reference separately, fit the intercept and slope
of period return in bp on the contemporaneous change in rate in bp:
`y = a + b * rate_change_bp`. Use exact rational arithmetic and independently
check both normal equations. Four fixed seven-day fit intervals end
strictly before the freeze, with all labels observed strictly before
it. Four later seven-day intervals begin after the explicit one-day
purge gap. All period IDs are fixed; no silent dropping, selection or
refitting on the later block. One missing fit label withholds the
fit; constant prior rates withhold slope; one missing later row
withholds all matched loss measures for that series. In the later
block the rate changes themselves are realized, so the score is
conditional on those supplied changes, not an ex ante return
forecast. No inferential confidence intervals or causal
interpretation from four generated pairs.

Separate from that market-price association, the stipulated annual
incremental interest expense in bp of equity is
`rate_change_bp * (debt/equity) * repricing_fraction`.
For P1's +20bp rate change, the model M1 has debt/equity 1.75 and
repricing fraction 0.8, implying +28bp annualized incremental expense
relative to fixed opening equity. This is a mechanical rate-pass-through
scenario, not actual REIT funding cost, period expense or a second
subtraction from already supplied prices. It excludes changing debt,
hedges, spreads, maturity dates, caps, refinancing and credit events.

| Fictional series | Fit slope return bp / rate bp | Later RMSE conditional rate association (bp) | Prior-mean RMSE | Zero RMSE |
|---|---:|---:|---:|---:|
| Equal REIT cohort | -12.5113 | 161.932 | 442.333 | 424.336 |
| Equity REIT exposure | -6.1365 | 185.397 | 202.296 | 218.914 |
| Mortgage REIT exposure | -25.2609 | 264.758 | 1021.008 | 951.536 |
| Separate reference | -15.6987 | 172.246 | 583.260 | 551.149 |

These are deliberately fictional generated relationships, not empirical
skill. Every score and both comparators are preserved, without selection,
and the exact fractions are in the CLI receipt.

## Reproduction and remaining gate

```sh
python -B scripts/audit_reit_rate_sensitivity.py --input scripts/fixtures/financial_reit_rate_generated.json
```

Fixture SHA-256 `41aa32892575a8feb99270ff69e9cfcccc472b7988a1d23f464aa00d91a50b3a`;
canonical receipt `911410f6b42c657d798dcd0c885460bc52c1f4a5d7fec8f492f9fa53e46a39e9`;
two byte-identical JSON CLI outputs SHA-256
`ce1ee233534f7d44a6fc935f07480d003b8b80b140e218eb36d07e4504c1eeaf`.

141 distinct focused and regression checks passed, including 37 focused
REIT tests, native benchmark parity, all six leakage checks, related
benchmark, distribution, entitlement and currency lanes; scoped Ruff passed.

Q034 is **partial evidence gate**, not closed. Real historical membership
and point-in-time classifications (including terminated entities),
raw prices and corporate actions, actual distribution rights/payment
records, licensed total-return benchmark history, validated rate curve
and debt maturity/repricing disclosures are external requirements.
The generic cross-market fund lane is not independently sufficient.
Do not extrapolate generated results to real securities, source rights,
future returns, rate hedges or portfolio performance. The historical
campaign/holdout, audit source admission and real-market claims are unchanged.
