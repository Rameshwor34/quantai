# Q200: Dated hypothetical portfolio mandate transitions

    python scripts/audit_dated_mandate.py

This review reuses the existing benchmark optimization, prior-only training and independent numerical constraint recomputation rather than constructing another optimizer. The generated version ledger has unique ordered IDs, explicit predecessors, increasing effective clocks and separate availability. Each decision requires its own benchmark/classification snapshot and exact return calendar. The effective version's parameters are admitted only if strictly prior-available. A declared schedule change effective but unavailable by issue is withheld, not silently relaxed or filled from the previous mandate.

The schedule support check is a retrospective audit using the complete supplied version ledger. It cannot establish that a real decision-maker knew about an unannounced change; no future parameters are used to build any target. The change between consecutive admitted hypothetical target weights uses half L1 distance when both contiguous decisions support targets. A gap resets this comparison. This is not executed turnover, actual opening holdings, market impact or funding.

Example: first M1 target has TE approximately .035 and zero maximum observed violation. A stricter M2 version reduces the target TE to .01185, with preceding target distance approximately .06886 and independently checked constraints. M3 is effective at its same-clock availability, so the next issue is withheld. Later M3 is supported but predecessor distance remains withheld due to the gap. This is conditional generated math, not evidence that mandate tightening improves returns.

Actual signed mandate/version records, independent ownership/effective/availability evidence, real starting holdings, corporate actions, transaction costs, liquidity and execution remain required for actual compliance assessment.
