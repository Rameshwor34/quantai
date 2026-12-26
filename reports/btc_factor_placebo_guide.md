# Frozen BTC regional-factor placebo and block sensitivity (M2481–2488)

A distinct private noncommercial retrospective audit of the existing regional BTC attribution study. It asks whether the contemporaneous realized-factor accounting residual improvement survives fixed factor displacement controls and omission of contiguous calendar blocks. **Not a return forecast, not as-issued data, not a preregistered untouched holdout, not evidence of future exposure or strategy performance.**

## Eight checks

| Milestone | Evidence/value |
|---|---|
| M2481 | Re-admit exact original BTC and French official-provider archive pins and rederive original native attribution receipt; refuse quiet change if digest differs. No downloads. |
| M2482 | Freeze exactly native 36 contiguous prior months ending t−2, exact original rational fit; check per-target baseline and aligned arithmetic parity with native implementation. |
| M2483 | Fixed original windows and all four region common complete month axis; if any missing factor/current/prior fit/shifted label, withhold entire window—not compress gaps then rotate. |
| M2484 | Compare realized aligned market factor with fixed t−1 and t−12 observed factor replacements using same coefficients and target, descriptive negative controls only. |
| M2485 | Additional fixed cyclic within-window 12/24 month displacement preserving ordering except wrap, may use future labels intentionally for offline placebo; never use as prediction/availability or choose favorable offset. |
| M2486 | Exact rational same-row relative mean absolute accounting residual versus prior mean-only baseline and versus aligned realized factor, paired improvement/equality/worsening counts; no model tuning. |
| M2487 | Delete each fixed non-overlapping contiguous 12-month calendar block once, include final partial block, minimum24 retained; exact range and sign of paired difference, not p value/CI/independence. Explicit negative and unstable findings. |
| M2488 | Two private actual data replays same SHA, explicit verify, 20 generated tests/Ruff. No new raw data, commercial rights or forecast claims. |

## Sources and guardrails

[Coin Metrics community archive](https://github.com/coinmetrics/data) [CC BY-NC 4.0](https://github.com/coinmetrics/data/blob/master/LICENSE), attribution Coin Metrics, Inc.; [Fama-French data library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html), regional [developed](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5developed.html) and [emerging](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_5emerging.html) equity return sources; commercial rights unverified, original source construction/rounding and historical revisions. Existing BTC CSV SHA 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3, French source receipt aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b. Actual private receipts and source-derived financial metrics stay private/noncommercial; no raw distribution.

Original actual receipt digest 17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5 is reproduced exactly before proceeding; this is the same earlier examined dataset, no independent external replication. Original benchmark is monthly BTC price return less matched regional RF, rounded integer bp; regional market excess factor USD derived from complete daily factor/RF compound versus emerging native monthly; shared equity source/overlapping regions not independent samples. Retain original fit coefficients and target y_t. Model a_t,b_t and prior mean mu_t fitted on exact 36 contiguous months ending t−2; no refit, no change to coefficients, no tuning. For given target month and frozen fit, baseline absolute |y_t−mu_t|, aligned |y_t−a_t−b_t*x_t|; controls replace only x with x_(t−1), x_(t−12), and cyclic within-window positions (i+12) mod N or (i+24) mod N. Different controls are not independent hypotheses or candidate trading models.

Cyclic displacement **may deliberately use a future realized factor and circular wrap** to destroy alignment in an offline placebo, not an attempt to generate any historical/live prediction. Circular shift preserves most ordering but wrap changes boundary behavior and 40-month window does not preserve calendar season exactly. Lagged factors could have been included in original fit; they are explanatory controls rather than ex-ante models. No assumed exchangeability, Gaussianity, independent samples or inferential probability. Same monthly labels do not imply matched market-closing time, as-issued data or first release. Fixed prior fit is observation label only.

All complete actual region/window grid required before any circular comparison, no missing-date compression. Paired exact mean absolute residual changes versus baseline and aligned; negative means smaller accounting residual in hindsight, not alpha. For temporally dependent observations, delete each deterministic 12-month non-overlapping calendar block (anchored at window start, final partial block included) and recompute paired mean only. Minimum 24 remaining. Fit and alignment are not reoptimized. The resulting min/max/sign counts show finite-sample sensitivity only; they are not confidence intervals, hypothesis tests or an estimate of future risk.

## Actual evidence and limitations (financial values private)

All original windows complete for every region/condition: 60 calendar targets in 2015–19, 36 in 2020–22, 40 in 2023–Apr26. Same full support for all five modes; 5/3/4 fixed leave-one-block checks per region respectively. All 12 region/window cells retain their original aligned residuals exactly.

Aligned accounting residual reduction relative to prior mean persists across every omitted calendar block for Developed and Europe in each window; Japan only in intermediate window. Emerging remains block-sensitive in all three, and Japan older/latest block sensitivity spans both directions. Importantly, selected displaced control can also produce superficially favorable residual signs even though it is not economically aligned: one cyclic control in older emerging case, and lagged control in older Europe case. Most fixed displaced/past controls do worse than the aligned or unconditional baseline, but there are genuine counterexamples. Latest Japan's cyclic-24 control has smaller residual than aligned in that cohort. These examples demonstrate why neither a visually convincing aligned residual nor a placebo difference alone proves a predictive factor link. No choice of lag/region/weight, no claim of causation, no follow-on execution. Actual coefficient/MAE/block values retained only in private receipt. No actual data publication.

## Replay

Use local project environment and original private BTC folder containing btc.csv and original French ZIP/receipt folder. No fetch. Run:

    python -I -B scripts/audit_btc_factor_placebo.py --btc-source-dir PRIVATE_BTC --ff-source-dir PRIVATE_FF --receipt NEW_RECEIPT.json

Repeat to separate fresh file and verify existing receipt with --verify-sha256 eebfab3862bfdc9d39a88d9211a6f42c9213554eceb62ccdbb91b691e11bb976.
Two actual exact private receipts share that SHA, interior canonical digest 7da7dd6cb7f4013424ba3b1a52713b9e18c919f650161ab8ebbff2d69f97c0ea. 20 generated tests passed, Ruff clean. This is noncommercial research tooling and negative/control evidence, not a trained forecasting model, financial recommendation, independent as-issued witness or commercial clearance.
