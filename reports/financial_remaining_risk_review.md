# Remaining portfolio-risk evidence review and stipulated lot sensitivity

Review baseline: 106dd906 (root finance branch) and parallel audit B13-B18 culminating in 9c5eba4. This review is a traceability update, not proof of real-market validity. No new market data, transactions, brokerage, taxes, or release.

## Additional bounded tax-lot scenario (Q199 and Q179)

Run locally:

    python scripts/audit_financial_tax_lots.py --input scripts/fixtures/financial_tax_lots_synthetic.json

The earlier paper stock-lot evidence reconciles explicitly allocated lots, rather than deciding allocation. This separate scenario compares oldest first, highest original all-in unit basis first, and minimum stipulated charge among all feasible whole-unit allocations for one fictional security. It is not tax advice or a recommendation; no jurisdiction, legal rules, tax return, actual lot selection or order. Explicit acquisition and observation dates must precede valuation, with strictly prior observations. Fixed gross proceeds are reduced by one explicit disposal fee pro rata across the units; costs and charges are exact rational minor units, not rounded currency. The fictional short and long rates apply separately to positive lot gains and no loss credit, loss netting, wash-sale adjustment, or deferred tax is modeled. Enumeration bounded to eight lots and 50,000 Cartesian allocations; over-limit withheld.

The fixture fixes 5 units sold at 1,000 minor units each, fee 50, net 4,950. OLD basis 600/unit with 5% stipulated charge; RECENT basis 900/unit at 30%; LOSS basis 1,150/unit at 30%. The three remaining quantities are 4,4,2. Positive net gain contributions per unit are 390,90,0. Hence OLD contributes 19.5, RECENT 27, LOSS zero under the deliberately non-netting rule. Among 13 feasible vectors out of 75 enumerated choices, oldest uses 4 OLD and 1 RECENT, charge 105; highest basis uses 2 LOSS and 3 RECENT, charge 81 despite overall negative gain; minimum stipulated charge uses 2 LOSS and 3 OLD, charge 58.5. After-charge proceeds are respectively 4,845, 4,869 and 4,891.5. Original total basis 8,300 equals disposed plus carried basis in all three scenarios. Independent integer enumeration and exact arithmetic agree with actual CLI JSON SHA256 3653073566e3c9e62f970fa601b1180bb898a5575e20a98dc21e98c077b0233d; same-day evidence refused and excessive candidate count withheld. This demonstrates that rate differences can reverse simple basis ranking, not that any method is optimal in a real tax system.

## Remaining previously unreviewed items

States below describe scoped implementation, partial evidence gates or genuine outstanding implementation. Retain already recorded register states except where explicit supplemental evidence is listed.

| ID | Conservative disposition | Evidence and residual |
|---|---|---|
| Q073 | partial | paper_option_expiry_guide.md: stipulated disposition, not complete assignment/early exercise and resulting cash/positions. |
| Q074 | partial | paper_cash_funding_review_guide.md and paper_borrow_evidence_guide.md: separate evidence, not unified funded long-short NAV or forced liquidation. |
| Q075 | partial | paper_borrow_evidence_guide.md: dated declared borrow support, actual locate/availability/recall/fee and execution remain. |
| Q080 | partial | paper_collateral_haircut_guide.md: declared haircuts, real eligible currency, concentration, clearing agreements and joint funding remain. |
| Q174 | scoped B15 | parallel 9594adf gap-aware UI and path suppression; genuine marks remain externally supplied. |
| Q176 | partial | financial_forecast_economic_guide.md: paired forecast and conditional net utility, prospective market execution support remains. |
| Q177 | partial | backtest/attribution.py and financial_factor_stress_audit.md: regression and conditional factor/issuer P&L distinct from complete realized factor, selection, FX, cash and execution bridge. |
| Q180 | partial | validate/bootstrap.py and A2/Horizon diagnostics: uncertainty machinery not complete confidence intervals for all financial report metrics under dependence. |
| Q181 | implementation pending | Risk Studio labels plus separate causal allocation must be verified surfaced together; no out-of-sample claim from selected weights on fit data. |
| Q182 | implementation pending | signed risk-budget B16 and signed factor stress do not produce separately governed causal long/short funded targets with actual positions. |
| Q183 | scoped B14 | benchmark_mandate.py target tracking-error constraints; real point-in-time weights and OOS execution not shown. |
| Q184 | scoped B14 | explicit aggregate dated group constraints; real classification rights/accuracy external. |
| Q185 | scoped B16 | risk_budget.py signed contributions and feasible alternatives under declared risk model; actual covariance/support still needed. |
| Q186 | partial B18 | expected_return_robust.py prior shrinkage/robust objective; prospective OOS realized performance remains. |
| Q187 | partial B17 | covariance_sensitivity.py prior-only regime comparison and PSD stresses; real regime transition and stability external. |
| Q188 | partial B17 | fixed-window sensitivity; no actual stable allocation finding or prospective OOS support. |
| Q193 | partial | financial_factor_stress_audit.md reports signed gross/net exposures; dated financing limits and integrated leverage path remain. |
| Q194 | partial | factor_stress_audit.py aggregates declared issuer/sector/currency; actual economic issuer links and concentration against mandate not verified. |
| Q195 | partial | B15 withholds unsupported NAV and gaps; actual stale marking of held portfolio and data-age/valuation policy remain. |
| Q199 | partial | Bounded lot sensitivity herein for positive-gain-only fictional rates; actual tax basis, fee ladder, jurisdiction, netting, holding periods and multi-period allocation remain. |
| Q200 | implementation pending | B14 fixes mandate per run, does not implement dynamic dated change and predecessor decisions. |
| Q207 | implementation pending | outside-support horizon stress isolates P&L shock; execution-depth and lock constraints exist separately; joint discontinuous shock and liquidation path not yet shown. |
| Q208 | partial B17 | PSD stress and regime sensitivity; no prospective validation of crisis correlation. |
| Q215 | partial | financial_validity_crypto_venue_liquidity.md models trapped custody and claim resolution; actual counterparty/default netting/recovery and legally verified claims not modeled. |
| Q217 | partial | signed factor polytope and B17 regime scenarios; no calibrated joint crisis distribution or actual factor correlations. |
| Q219 | nonengineering boundary | educational mapping to Basel market-risk terms remains documentation work, but no research software metric can establish prudential approval, model approval or regulatory capital compliance. |

Other Q161-Q220 states remain as indexed at baseline; the scope of any generated scenario is not a real data validation or performance result.
