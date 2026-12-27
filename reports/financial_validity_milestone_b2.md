# Financial validity audit — Phase B, milestone B2: cash-funded cost economics

This milestone integrates the **existing** cash-funded execution simulator with the strict financial input, reference, risk and source-clock contract. It advances Q171–Q172, Q221–Q225 and related financing/cash constraints while keeping the A1 static-capital research path and old historical results intact. No market capacity, trading, commercial, or new empirical claims.

## What it does

The local finance entry point accepts an additional `execution_policy` containing explicit `participation_limit` (0–1) and `turnover_limit` (0–2). With that policy, `cost_model.capital` is the initial hypothetical cash; the existing execution ledger sizes each requested position from that day's actual simulated opening NAV. It applies ADV participation and gross traded-notional caps, scales buys to available cash after sales and modeled expenses, requires known eligibility, and refuses missing held returns. `sigma`, `adv`, and `eligible` matrices must have the exact declared asset/date axes. Eligible decisions need positive finite ADV and nonnegative finite sigma, even though an unavailable or ineligible instrument may explicitly remain unfilled. A missing input is not a hidden zero-cost fill. All inputs and notional/cost quantities must be in the same declared valuation currency; ADV is a proxy, **not** measured depth. A one-bar decision-to-execution convention remains, and unfilled orders expire at the end of the execution bar. No actual fill/settlement or cash interest is added by this model.

For the cash-funded mode, `sigma`, `adv` and `eligible` are supplied on the **decision row** and only used for next-period fills. In an A3 source contract add a `role-eligible` lineage and receipts for the boolean matrix, with asset-axis hashes like other matrices. These three source roles must be ingested by their same-row decision cutoff. The static A1 path instead represents sigma/ADV on each execution row and requires ingestion by the preceding decision. The differing clocks are intentional; do not shift data twice. All other A3 chronology and rights gates remain. A real source contract must be independently reviewed; a declaration or digest alone does not establish truth.

The report includes modeled fees, spread and impact **separately in common-currency notional**, market P&L, requested/filled/unfilled notional, gross traded notional over opening NAV (not half-L1 target turnover), constraint-binding support, final NAV and net financial metrics. It also runs a separate zero-fee/spread/impact cash-funded counterfactual with the **same** targets, eligibility and capacity caps. That path rebalances from its own opening NAV, so the terminal wealth gap contains changing position exposures as well as modeled costs. The exact additive bridge is `funded NAV - zero-friction NAV = difference in market P&L - difference in modeled costs`. It is not a causal attribution of all unfilled orders or a pure fee estimate. Per-bar and aggregate ledger identities must reconcile before report output.

## Synthetic hand-reconciliation (no real symbols or prices)

For a small complete input, the A1 JSON format can be extended or use the reproducible synthetic fixture `execution_input()` in `tests/test_financial_execution_audit.py`. Add:

```json
"execution_policy": {"participation_limit": 1.0, "turnover_limit": 2.0},
"eligible": [[true], [true], [true]],
"sigma": [[0.02], [0.02], [0.02]],
"adv": [[1000000], [1000000], [1000000]]
```

Here the hypothetical initial cash is 100 units, the asset has a +10% return on its one held bar, target weights are `[1, 0, null]`, and commission is a deliberately large 100 bps (spread and impact zero). Cash-funded entry size is `100/1.01 = 99.0099`, not 100 bought with unaccounted fees. After the +10% return, gross proceeds are 108.9109; liquidation incurs another 1%, so ending wealth is about 107.8218. The independently rerun zero-friction path ends at 110. The bridge reconciles the direct cost difference plus the market P&L difference from funded exposure. These are deterministic synthetic arithmetic witnesses, not returns an investor should expect. The existing A1 and A3 standalone commands are unchanged for inputs without an execution policy.

## Validation and unresolved economics

30 focused checks passed across the strict replay, source contract, existing execution and execution study (four new cash-funded integration cases, then all four rerun after a common benchmark admission refinement). Ruff and staged whitespace checks passed. Tests specifically ensure the dynamic cash/commission formula, cost vs exposure bridge, missing eligibility inputs, missing held returns and decision-clock cutoff. This is not a complete repository CI run. Corporate-action and delisting actuals, cash financing accrual, as-issued FX, venue quotes/fees/settlement, multi-bar order persistence, capital limits based on true executable depth and the rights-cleared prospective study remain separate and unverified.

The current strict arithmetic, source and cash-funded integration suites were then rerun together after the common reference validation change: **18 passed**. The accompanying [320-item progress index](financial_validity_audit_progress.json) records all audit IDs and initial priorities; scoped test-backed work is distinct from partial gates, evidence-dependent work and items not yet reviewed. It is tracking, not verification evidence.
