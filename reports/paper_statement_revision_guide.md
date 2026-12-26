# Generated statement revision evidence (M1913–1920)

M1880 showed as-of captures, incomplete fee reporting, and late observations. This module compares two independently captured versions of the same declared statement period. It never replaces the earlier receipt, emits a provider event, claims a cash adjustment, or asserts anything about a real account.

The existing M1840 generated legacy activity profile was shaped from official public Alpaca documentation: [Account activities](https://docs.alpaca.markets/us/docs/account-activities), [Account activity reference](https://docs.alpaca.markets/us/reference/getaccountactivities), and [Activity SSE](https://docs.alpaca.markets/us/docs/activity-sse). That profile exposes only the strict old synthetic subset. A correction/bust notice is deliberately unsupported as an accounting action; no complete correction lineage or reversal protocol is represented, and the newer SSE semantics are not inferred from the older record shape. These citations are context from the prior adapter, not fresh provider access.

| Milestone | Acceptance and value for industry/research |
|---|---|
| M1913 | Bounded canonical revision plan and separate immutable captures pinned by exact file hashes; source identity shared and checked. Review provenance. |
| M1914 | Explicit period and later observed capture clocks; no source-date leakage or backdated revised observation; only correction notices may be captured outside period. Statement-boundary clarity. |
| M1915 | Independently recompute previous M1880 review from its source inputs and require expected digest; retain prior final window/conditional ledger commitments without historical mutation. Evidence integrity. |
| M1916 | Idempotent exact duplicate counting; conflicting versions of same identity remain unknown, never silently select a version. Source reconciliation. |
| M1917 | Exact categories for added, changed, unchanged, absent complete, missing partial, and conflicted identities; report changed field counts only, never infer reversals. Operational review precision. |
| M1918 | Distinguish complete declaration from actual consistency; coverage downgrade, unsupported correction/bust, unknown identities and changed claims require re-review, even if old ledger once reconciled. No automatic repair. |
| M1919 | Privacy-preserving aggregate receipt with comparison commitment, bounded read, exclusive output and independent exact recomputation; no source IDs or new ledger. |
| M1920 | Hand oracle, duplicate/conflict, missing/partial, correction, wrong pin, chronological backdating, historical immutability, receipt-tamper and unchanged re-capture tests. |

Generated witness: old 8 distinct identities and 2 duplicates; revision 10 distinct identities and 2 identical redeliveries. Across the 11 union identities, 5 unchanged, 1 same-identity changed fee field, 1 absent from complete revision (not evidence of reversal), 1 contradictory identity, 3 new claims including one CORR, one BUST and one fee. The two late notices outside the original period remain unsupported and unlinked. Old exact conditional 3,467-cent fictional balance remains committed as historical review only; no revised balance or reversal amount is emitted, even on a matching re-capture. Declared completeness does not prove actual account state. Partial re-export makes missing identity strictly unknown, and unchanged partial evidence still requires review. Neither source is real, and no access to venue, account, credentials, trading, or network occurs.

Run from repo root:

    python -I -B scripts/audit_paper_statement_revision.py run --plan scripts/fixtures/paper_statement_revision_plan.json --expected-plan-sha256 c03cae157b2e311c452d3ba52d570fc8666472d20f5642c82488d1fb79bf35d8 --revision scripts/fixtures/paper_statement_revision_capture.json --expected-revision-sha256 3fe9122db5090a996e17f261d651fc90e4fbf3f3255f68cf464ba89947e9b945 --prior-plan scripts/fixtures/paper_statement_windows.json --expected-prior-plan-sha256 58fcdab6de5d64f4e12b316e96d05859d58a758655f21ac37b7e28731725bb71 --status scripts/fixtures/paper_provider_readonly.json --expected-status-sha256 632347a8b4a1c6267b867ef53316260f7ff6c5892a5331057837c2ed3758dc3c --prior scripts/fixtures/paper_activity_readonly.json --expected-prior-sha256 216a3f64254e3fde7bcc05778b186c254c1bb7d08fd38cd46d3a8a99828b814e --out revision.receipt.json

Use verify with the same pinned inputs and replace --out with --receipt and --expected-receipt-sha256. No proprietary data or licensed service.
