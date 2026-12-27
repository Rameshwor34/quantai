# Q131 — prior-only held-era reference stability (B39)

The audit asks that financial relationships not be assumed stationary and calls for fixed preregistered regime definitions and leave-era-out evidence. This is a separate **exploratory retrospective** test of a fixed date-era definition on the already captured latest-vintage Treasury and Fed H.10 reference series used in B32/B33. It is not a historically preregistered study, authentic decision-time data, actual FX execution, market-factor causality, portfolio profitability or the original QuantAI holdout. No source downloaded, no real order, no account, no holdout reopening. Public evidence below is restricted to source support counts and commitments; source-derived numeric estimates and the full private receipt stay local.

## Fixed before this specific analysis

Design SHA-256 `434eac303a114e1295e7d52bd92095f511d0f7850b7a49006dadf4e001869528` computed before the first actual B39 fit/source evaluation. Existing source captures and other studies were already examined; this is not an independently timestamped historical preregistration or a genuinely unexamined data set.

Use the exact existing pinned native [Treasury nominal 2Y/10Y](https://home.treasury.gov/interest-rates-data-csv-archive/) and [H.10 broad dollar index](https://www.federalreserve.gov/releases/h10/summary/jrxwtfb_nb.htm) parsers and current-method rebase check. The five chronological eras (2006–2010, 2011–2015, 2016–2019, 2020–2021, 2022–2024) are calendar-defined descriptive slices, not learned macro states, official recession dates, a crisis classification, or chosen for a desired observed score. The first supplies prior fit only. During each later held era, train strictly on earlier eras, using either all prior rows or only the immediately previous era. No future-era fit, target label crossing the issue, update or tuning inside the held era. First tested era has identical expanding/previous fit support, so those are not independent models.

For candidate issue date t, require t-2,t-1,t,t+1 to be four consecutive calendar days, all weekday labels wholly within the chosen era. Features use ONLY the three matched native changes from t-2 to t-1: 2Y and 10Y nominal annual yield change in bp, broad dollar simple index change in bp. Target is the later broad-dollar index change t to t+1. All four labels must have complete numeric common source support; no skipped holiday/ND or bridging missing weekdays. The two pairs are separated by a nominal day, not a verified availability lag. Exact date labels do not establish matching publication instants, especially because H.10 is current-method/latest capture. No executable quotes or verified as-issued times. The result intentionally excludes Friday-Monday changes; no inference to all session returns.

Round exact native changes half-even to 1/10000bp ticks as in B33. Apply fixed feature scale (10,10,100 bp), unpenalized fitted intercept and exact rational ridge with penalty 10 on scaled slopes (no sample-selected alpha). Solve the centered three-variable normal equations in rational arithmetic and independently verify equation residuals. Output score estimands on identical held rows: mean squared reference-index prediction error (bp²), mean absolute error (bp), and signed prediction-minus-target mean (bp). Baseline zero reference change and separate prior-fit mean for expanding and previous-era fits; two ridge arms. No selection of a favored era, model or metric. Require at least 60 prior fit observations and 30 held observations; all unsupported comparisons retained as withheld. Dependent neighboring date observations and differing regime support imply no independent-day, significance, nominal confidence or causal stability claim.

## Actual private replay on existing local data

Pinned native source/receipt checks and H.10 rebase passed. Two exact read-only in-memory evaluations on the owner's existing Windows captures, using the cloud-reviewed source module and exact relevant native loader function definitions without installing or modifying the laptop project, produced identical canonical private body commitment `1c5e905274ff68bc8fd1bc57bac8349740eb7d49e7826dd6a7af4eac25d8c269`. Treasury receipt `39ca936b8d770d1bdefed7210dd300e523f09d72c69f9ca3a7b1234cb82a2cd3`; H.10 data and receipt check use existing module pins. Separate centered NumPy float normal-equation implementation on the matched sample independently rederived all 60 metrics (4 held eras × 5 comparators × 3 measures), agreement within 1e-9 absolute/1e-10 relative tolerance; no raw source rows, predictions, fitted coefficients or numeric outcome values copied to the checkout or published. Source parsing itself has been independently checked in B33. The laptop's tracked checkout remained unchanged at `d00c98f009d53234dd242ff9f04850fa7a5c0752`.

| Fixed era | Candidate issue labels | Complete | Withheld missing | Expanding prior | Previous-era prior |
|---|---:|---:|---:|---:|---:|
| 2006–2010 (fit only) | 522 | 450 | 72 | 0 | 0 |
| 2011–2015 | 521 | 440 | 81 | 450 | 450 |
| 2016–2019 | 416 | 352 | 64 | 890 | 440 |
| 2020–2021 | 208 | 181 | 27 | 1242 | 352 |
| 2022–2024 | 312 | 271 | 41 | 1423 | 181 |
| Total | 1979 | 1694 | 285 | — | — |

All four held-era comparisons were supported on their prespecified common row subsets. All private results, including unfavorable comparisons, are committed to by the same receipt and neither selected out nor claimed to be an improvement. No real strategy return, tradability, proof of market regime transfer or commercial derivative license.

## Local replay

```text
python -I -B scripts/audit_reference_era_stability.py --source-dir <existing-pinned-local-source-directory>
```

The redacted default output contains source support counts and design/receipt commitments, no source-derived numeric score or raw record. The optional `--write-private-receipt` names a new local file to retain full exact fraction metrics, not a public report; no overwrite. Verify compatible-runtime byte identity with `--verify-private-receipt` and a separately retained `--expected-receipt-sha256`. Even counts/digests can disclose source identity; no public raw or derived data publication.

Q131 remains partial: this advances fixed-calendar leave-era-out prior-only development/audit methodology and actual retrospective reference support, not independent preregistered future regime definitions, as-known feature/target clocks, source rights, genuine prospective outcomes, costed economic utility or a calibrated financial forecast. No historical project report was replaced.

Verification at B38 base `ee062b08b0d9ae254ad6d0ffa083562ac7b426d3`: 5 focused generated tests (exact ridge vs NumPy, time gating, complete support, future-era mutation and redacted summary), 51 total passing cases including existing B32/B33 and H.10 input controls; Ruff clean for new Python files. Actual source audit and independent numeric check ran separately as above. Full hosted CI not triggered for this review push.
