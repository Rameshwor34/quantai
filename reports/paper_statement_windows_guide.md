# Paper statement window reconciliation (M1873–1880)

This is a generated-only local evidence review, not a connection to Alpaca or another broker. It does not produce a fill, order, actual settlement, cash, margin, or trading readiness assertion. M1768 reports status snapshots and M1840 reports explicit account activities. This separate module reviews both at different declared observation cutoffs and separates reported status, independently matched activity delta, and fee completeness. Date/fee due is an invented test contract, not a provider settlement SLA.

| Milestone | Acceptance and industry/research value |
|---|---|
| M1873 | Strict bounded, canonical plan with independently supplied SHA-256 pins for both prior fixtures. Reconciliation input identity is reviewable. |
| M1874 | Independent review/status/activity clocks; refuse future observation and any cut beyond declared source horizon. Preserve observation prefixes and report their hashes. Useful for audit cutoffs. |
| M1875 | Exact cumulative quantity and rational average compared only with explicit activities through each order status update. A stale snapshot facing later visible activity stays pending; a newer snapshot with missing partial activity stays pending/unknown. No inferred deltas. |
| M1876 | Preserve source conflicts, unknown order status, unsupported corrections, and exact duplicate treatment from existing adapters; prior window diagnostic stays unchanged after future append. Prevents hindsight from contaminating incident reconstruction. |
| M1877 | Separate fee horizon, declaration, observed debit, and explicit reference availability; no absent-as-zero conversion, no actual settlement or per-fill fee inferred. Useful for late-fee audit. |
| M1878 | Complete scope only with both explicit source scope and capture horizons, all terminal known order identities, exact quantities/average, reconciled fees and explicit opening cash/order count. Otherwise ledger null; conditional long-only integer-cent arithmetic only. |
| M1879 | Bounded aggregate-only receipt, independent file pin, exact deterministic verify and exclusive new output. No source identities in receipt, no order action. |
| M1880 | Hand oracle and adversarial tests: two capture directions, future append, missing activity, late correction, duplicate fee conflict, false coverage, wrong pin, fee mismatch, future reference, receipt tamper. |

Generated exact observations: early newer-status capture has two pending/unknown activity comparisons; early newer-activity capture has two pending status comparisons. Historical unknown status is explicit. The end-of-session cut knows 9 matched explicit shares and principals buy 5,000¢/sell 2,485¢, but observes no fees and reports no ledger. Next-day 10¢ is partial/pending, remains 10¢ when the unchanged capture is reviewed after the declared due clock (fee unknown), and only the final captured 18¢ plus a separately declared, causally available 18¢ reference supports the fictional ledger: 6,000−5,000+2,485−18=3,467¢; ALPHA 2, BETA 1. Corrections, fee conflict, omitted fill, wrong fee reference, and unsupported scope withhold that ledger. Source fixture whole shares, USD integer cents only; source snapshots' reported average uses exact rational arithmetic. No actual broker, API, account, credentials, execution or network, no paid dependency.

From repository root using the existing local Python environment:

    python -I -B scripts/audit_paper_statement_windows.py run --plan scripts/fixtures/paper_statement_windows.json --expected-plan-sha256 58fcdab6de5d64f4e12b316e96d05859d58a758655f21ac37b7e28731725bb71 --status scripts/fixtures/paper_provider_readonly.json --expected-status-sha256 632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c --activity scripts/fixtures/paper_activity_readonly.json --expected-activity-sha256 216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e --out statement.windows.receipt.json

For verify use the same inputs and pins, with verify instead of run, and replace --out with --receipt and --expected-receipt-sha256. Generated fixture is a test witness, not an external source, account statement, financial assertion or commercial redistribution license.
