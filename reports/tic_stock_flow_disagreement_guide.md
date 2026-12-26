# TIC stock-as-flow proxy disagreement (M2249–2256)

A new empirical accounting-data integrity benchmark, not a forecast. Prior studies established the native cross-border holdings archive, decomposition and prior macro context. This study asks whether the **direction** of a monthly position change is even a reliable description of the direction of reported net US sales. It is not equivalent. Adding price valuation improves many—but not all—same-support sign matches and still does not prove causes.

## Milestones and tests
| Milestone | Evidence/value |
|---|---|
| M2249 | Replay exact official TIC Table 3 capture with fixed payload/receipt hashes; no new downloads or cost, local only. |
| M2250 | Restrict fixed native post-expanded-SLT windows Feb2023–Dec2024 and Jan2025–Oct2026 and fixed seven code panels; no nonadjacent or boundary pairs, leave missing incomplete. |
| M2251 | Exact displayed integer million USD stock difference, net US sales, long price valuation, other residual. Validate additive accounting identity; no inferred flow or return. |
| M2252 | Full 3×3 direction confusion matrices include zero/tie as separate categories, report complete same-support denominator and exact rational agreement fractions. |
| M2253 | Compare displayed net sales versus net+price valuation on the exact same rows; count improved/worsened and unchanged agreement, not a predicted value or score selected after the fact. |
| M2254 | Illustrative ±0.5 display-million perturbation per field, robust common sign subset; conservative no sign claim when close to zero, no assertion of statistical source error. |
| M2255 | Leave-one-calendar-quarter-out paired agreement difference range with minimum six retained rows; reconcile grand total with official + nonofficial, count opposing subgroup residual signs; no independence or inferential CI. |
| M2256 | Independent exact offline repeat receipt and verification, 23 generated tests and lint pass; no raw data, no trading capability, no permissions claim. |

## Method
The latest revised official [TIC Table 3](https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table3.txt) reports positions, net US sales and long-term price valuation in USD millions. See [Treasury metadata](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/tic-forms-instructions/securities-b-portfolio-holdings-of-us-and-foreign-securities), [FAQ](https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/frequently-asked-questions-regarding/ticfaq2), [October 2026 release](https://home.treasury.gov/news/press-releases/sb0712). Expanded SLT from Feb2023 changed transactions reporting; valuation appeared April2024 with retrospective Feb2023 onward data. All observations known from latest Dec26 2026 capture, no earlier as-issued evidence. Mainly geographic custody rather than beneficial ownership. Source free direct access; [Treasury disclaimer](https://home.treasury.gov/footer/privacy-act/privacy-policy), downstream rights not certified. No raw distribution.

For each selected native code, within the fixed windows, D = current minus previous total position, N = reported total net US sales, V = reported long-term price valuation change, R = D−N−V = unexplained other changes. Positive N is an increase in foreign position through net US sales. Short-term net transactions are already estimated by the source through short stock differences with zero estimated price valuation. R can reflect a mix of other changes—e.g., custody geography/reporting panel changes/foreign-to-foreign trade—and is not a separate measured flow or model error. Test sign(D)==sign(N) and sign(D)==sign(N+V), with negative/zero/positive separate. These are contemporaneous accounting comparisons; never an ex-ante predictor or inferred direction of investors' trading. Both representations compared on identical eligible data. Paired count difference is exact, not a significance statistic. For rounding stress only, assume displayed fields independently perturb ±0.5 million, so |D|>1 and |N+V|>1 plus nonzero N guarantee direction under that hypothetical bound; no vendor uncertainty calibration. Calendar-quarter blocks omit all affected eligible rows, not isolated points; no independence, no bootstrap/p-value or confidence interval. Official/nonofficial overlap with grand total: their exact displayed reconciliation is accounting arithmetic, not independent evidence; country slices not pooled across one another.

## Actual findings (fixed selected codes, no threshold or sample selection)

22 eligible adjacent pairs in 2023–24 and 21 in 2025–26 for every panel; first native month in each window withheld, no missing within-window pair. All actual paired sign comparisons survive the illustrative rounding stress. Agreement counts net-only → net+valuation:

| Code/native label | 2023–24 (n=22) | 2025–26 (n=21) |
|---|---:|---:|
| 99996 Grand total |16 →22|16 →18|
| 99990 Foreign official |11 →22|14 →18|
| 99991 Foreign nonofficial |16 →19|15 →19|
| 42609 Japan |19 →21|17 →21|
| 41408 China mainland |16 →21|19 →18|
| 13005 United Kingdom |16 →17|19 →18|
| 29998 Canada |17 →19|19 →21|

Grand total sign disagreement net-only 6/22 + 5/21 = 11/43; price-adjusted 0/22 + 3/21 = 3/43. For earlier context official net-only agreement only 11/22. Negative finding: mainland China and UK in later period have worse sign agreement after adding valuation (both 19→18), so never automatically substitute adjusted flow for position delta. Grand-total leave-quarter range of paired agreement improvement +3/19 to +6/19 early, +1/20 to +1/6 later; mainland China and UK later range −1/9 to zero, never positive. Not a CI. All seven native fields in all 45 monthly grand total rows equal official+nonofficial exactly. All four decomposed components also reconcile exactly on all 43 adjacent pairs. Yet official and nonofficial other-change residual signs oppose in 11/22 and 13/21, showing grand-total residual may hide subgroup changes, not authorizing a causal explanation. Practical value: a dashboard or research dataset should explicitly expose stock, transaction and valuation as distinct fields, not label movement in position as buying/selling. These counts are from already examined source vintages; no external replication or model-performance claim.

## Replay and source pins

Use original local private capture only, no raw source exported. Existing source exact payload SHA 1da91a86315d09d9624b88c33c415d963d3b005b1b7bf9f0d202f1f307aa50f9 and capture receipt SHA 75223cb93ff98c81987fbf0b31dce48a755fbbc37b4c6e17c7cf6559898bf3a8. Project Python environment:

    python -I -B scripts/audit_tic_stock_flow_disagreement.py --tic-source-dir PRIVATE_TIC --receipt NEW_RECEIPT.json

Repeat with distinct fresh filename, then use same command with --verify-sha256 4152ac973be61da5c36f1e88163e027ad4230319f0de4444c378b042e51b6294 against existing receipt. Two exact actual byte-identical replays with that digest; canonical interior e22593469536e8c168b9e8f7b1f638add7b3890d463ffb0612a6ab0d867e4d85. Generated tests 23 passed; lint clean. No orders, signals, commercial clearance, or as-issued claim.
