# BTC regional-factor prior residual-scale comparison (M2601–2608)

Private noncommercial actual-data **ex-post residual scale diagnostic**, not a calibrated risk forecast or investment interval. Distinct from earlier same-month residual point comparisons and factor displacement: this tests whether historical conditional residual scale actually improves a paired interval score when training and radius calibration are disjoint and strictly prior in observation labels. The earlier dataset has already been examined, so no independent holdout or prospective performance claimed.

## Eight gates

| Milestone | Evidence/value |
|---|---|
| M2601 | Re-admit original exact local BTC and regional French source pins; rederive original actual attribution receipt digest before new study; no network. |
| M2602 | Fixed 24 contiguous prior training months followed by 12 exact disjoint calibration months ending t−2, exclude t/t−1, no compressing gaps or tuning. |
| M2603 | Three frozen centers: prior mean, prior-fit OLS + realized same-month market factor (ex-post only), same coefficients with 12-month older factor negative control. No re-fit after calibration. |
| M2604 | Separate symmetric radius per method based on fixed rank11 of12 absolute calibration residuals, exact rational arithmetic, no conformal/exchangeability or coverage guarantee. |
| M2605 | Same target actual coverage and tails, width, absolute residual, central90 nominal interval score width+20×outside distance, exact paired score difference and wins/ties/losses relative prior mean-only baseline. |
| M2606 | Fixed historical windows 2015–19, 2020–22, 2023–Apr26; all four regional models on complete common support, no independent pooling or best-model selection. |
| M2607 | Delete fixed calendar-year block once, min24 retained; honest ranges/sign and negative results, no statistical inference/p value. |
| M2608 | Two actual byte-identical private receipts and existing-file verification, 22 generated tests and Ruff. No raw or actual metric publication, new source access, trade or commercial clearance. |

## Design details and limits

[Coin Metrics archive](https://github.com/coinmetrics/data) [CC BY-NC 4.0](https://github.com/coinmetrics/data/blob/master/LICENSE) attribution Coin Metrics Inc.; [French data library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html), [developed factors](https://mba.tuck.dartmouth.edu/pages/faculty/ken.French/Data_Library/f-f_5developed.html), [emerging factors](https://mba.tuck.dartmouth.edu/pages/faculty/ken.French/Data_Library/f-f_5emerging.html) copyright and downstream commercial rights unverified. Actual raw and derived metrics remain private/noncommercial. BTC original SHA 0e6115134e51847509f0bd108eda180ccda6f9cd66632fc9bef4d54f7bfa20c3, FF receipt aef99b4eda9b8d924f7d082e4a3008b1bb006b879e98a30be1ea30847319340b. Original native attribution exact receipt 17a825edb2606c02dd829c4d45beccf2180b4a364c2c2668da3c877a82d6f5e5 rederived unchanged. That is reproducibility, not external replication.

Native month pairing as original: complete calendar-month BTC price-only return less matched source RF integer bp, and regional market excess via complete provider daily total market/RF compounding separately for developed, Europe and Japan, emerging native monthly. Shared RF/overlapping regions, not independent portfolios; equity dividend return differs from crypto price-only; same labels not matching close clocks. Earlier archive captures revised; no historical original publication proof.

For target month t, train exactly 24 calendar rows t−37 through t−14, then calibrate 12 exact disjoint prior rows t−13 through t−2. Intercept+one market factor exact ordinary least squares on train only (variance of x positive). No target/t−1 in fit or calibration; no missing label compression. Fixed centers: unconditional prior mean y, aligned ex-post a+b×realized same-month factor, older12 control a+b×factor from month 12 earlier. Calibrate each independently by absolute residual radius = 11th smallest of exactly12 calibration residuals (fixed empirical rank ceil(0.9×12), no conformal promise). Calibration does not change fit. Target conditional center uses **same-month realized factor**, unavailable at the start of target; this is a retrospective attribution interval and not a prediction. Older12 control is a deliberately stale explanatory comparison and is still not a historical forecast under a source-vintage proof. Inputs current archives; only observation-label chronology.

For target y, center c, empirical radius r >=0, interval [c−r,c+r], covered if inclusive, width=2r. Score width+20×distance outside, corresponding to central nominal90 interval score arithmetic, lower better on this retrospective diagnostic only. No probability guarantee, iid/exchangeability, resampling p-value, conformal claim, actual calibrated coverage or market risk interval. Count below/above; report exact paired score and win/tie/loss vs unconditional. All three mode comparisons and all four regions share complete row eligibility. Fixed year delete with min24 retained, finite-support dependence sensitivity not confidence interval. No optimal region, center or radius selection.

## Actual evidence (proprietary financial values private)

Complete common support all 60/36/40 fixed target months, each region own support equal. Same source vintage and previous windows examined. Aligned ex-post interval score is worse than unconditional in **all four regions in 2015–19**, better in all four in 2020–22, then worse again in three of four in 2023–April 2026. Thus point-attribution comparisons showing residual reduction do not justify calibrated conditional risk intervals. Aligned coverage never exceeds the unconditional baseline in any of these region/window comparisons, even where interval score is better. Coverage and interval width/penalty trade off; neither is individually sufficient for forecast calibration. Some older-factor control scores beat aligned center, including older Europe and later several regions. Calendar-year delete ranges are robustly unfavorable in many older/latest region-windows, while only some intermediate region improvements survive every deletion. All this is descriptive about this retrospective protocol, no stable forecasting or execution conclusion. Exact private receipts retain coverage counts, widths, interval scores and both favorable/unfavorable controls; no actual source-derived financial metrics made public. No method promoted.

## Offline reproduction

Use the installed project environment, existing private BTC source directory with btc.csv and French source ZIP/receipt folder:

    python -I -B scripts/audit_btc_factor_residual_scale.py --btc-source-dir PRIVATE_BTC --ff-source-dir PRIVATE_FF --receipt NEW_RECEIPT.json

Repeat in separate fresh local receipt and verify existing file using --verify-sha256 7292a17183589ac5cd1466715b9f845a9ca9d2e28dc25cfedc8f22ed889962d0. Two actual private byte-identical receipts with that SHA; canonical interior b28e74cd37f67bd9dfede2c4ed1088292a2beee18575357193bdaebdd4c59dda. 22 generated tests passed and Ruff clean. No new datasets, actual financial value export, live prediction, recommendations or commercial clearance.
