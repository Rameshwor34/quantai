# Final QuantAI merge gate (owner direction, January 2, 2027)

The owner requested continuing development until the planned work, including
live trading, is properly finished, and **only then** merging the review work
into main. No intermediate merge into main is authorized by that condition.
Keep independently merged main changes intact. A prior green development run
is evidence for its exact head/checkout only, not a release approval.

## Separate the three product levels

1. Research product: reproducible empirical results, clearly identified
   synthetic exercises, local/private data analysis, exact data lineage.
2. Market product: verified authorized streaming/refresh from named feeds;
   scope, delay, cancellations, corrections, stale events, gaps, reconciliation,
   rate and retention limits, and rights-controlled presentation. Never replace
   absent NEPSE or S&P 500 index data with a simulated or unrelated series.
3. Execution product: isolated paper sandbox first, provider-verified order
   lifecycle and recovery. Real-money securities orders require the user to
   submit them personally in an authorized brokerage environment, eligibility
   and jurisdictional review, and a separate activation decision. No automated
   real-money execution, funds, wallet, or crypto transaction is authorized by
   the development request.

## Release acceptance gates (currently open)

| Gate | Required evidence before final merge |
|--|--|
| Git review and CI | Review latest main, preserve every separately merged feature; reconcile conflicts, exact merged candidate on freshly verified base, all mandatory checks and artifact identities, no unresolved regression or unintended deploy. |
| Financial audit | Reconcile 320-item findings against the original scope; scoped verified, external blockers, preserved negatives and inherent boundaries must remain distinguishable. Independent investable-data and chronological validation for empirical claims. |
| Live markets | Stated venue/index provenance; permitted access and customer display/retention/derived use; observed live session with coverage, timing, backfill, correction, outage and recovery proof. US single-venue IEX is not consolidated; SPY is not the official S&P 500 index; NRB FX is not NEPSE. |
| Paper lifecycle | Real paper-only account and authorized IEX quote read, separate mock and provider-observed rehearsal, immutable order identities, reconciled cancel/partial-fill/timeout/restart, no automatic retry. No claim of actual fills or settlement. |
| Production infrastructure | Host suitable for commercial SaaS, server auth and tenant isolation, secrets, rights-aware storage/revocation, ingestion operations, measurable service/recovery, backup and restore, incident/security tests with independent review. |
| Platform releases | Web and desktop (supported OS matrix), Android and iOS; signed artifacts, physical-device navigation/import/export/accessibility, compatibility, privacy and release rollback. CI debug previews are not signed release artifacts. |
| Commerce | Provider terms, eligibility, app-store policies, lawful merchant route, purchase/restore/expire/revoke/refund, authenticated billing entitlements, data and infrastructure costs and real pilot evidence. |
| Legal | Qualified review of applicable asset-class, financial service, foreign exchange and data rights rules; no real trade authorization inferred from source access or simulated account. |
| Competitive and research claims | Comparable peer tasks with matched measures and held-out empirical evidence; no unmeasured five-times-superior, guaranteed return, research acceptance or commercial readiness claim. |

## Source entitlement checks

- Official [Alpaca paper-only](https://docs.alpaca.markets/us/docs/paper-trading)
  and [market data plan](https://docs.alpaca.markets/us/docs/about-market-data-api)
  docs distinguish a free personal paper account and limited IEX data from
  commercial broker integration. Account/key activation, actual provider
  testing and commercial entitlement remain external gates. Paper is simulation,
  not a real exchange order.
- [S&P index licensing](https://www.spglobal.com/spdji/en/about-us/data-index-licensing/)
  and NEPSE access/terms need separately verified written data permission.
  Candidate NEPSE supplier outreach is not sent without explicit approval.
- [NRB FX API](https://www.nrb.org.np/api-docs-v1/) is a useful dated private
  reference; ECB FX, Treasury curve and demo provider trials are similarly
  limited. Do not label them continuous live trading data.
- Nepal's crypto transaction restrictions and store/merchant eligibility remain
  external legal/commercial prerequisites, independent of code quality.

At start of Jan 2 work, direct remote Git reported main
`3ccef3b86bc529c4fbf431f53981616674b21346`, separate PR 22 connected-paper work,
and review head `d7d711c86872ee74aaf6b38f2505a1699f6c8b82`. A clean non-writing
merge-tree rehearsal between those two heads was possible, not a merge, release
or full test of the combined code. Prior 53128338352 all-platform development
CI and its private evidence archive remain pinned to the earlier exact review
head. Never treat its green status as a green combined candidate. Recheck both
remote heads and actual CI checkout before acting.
