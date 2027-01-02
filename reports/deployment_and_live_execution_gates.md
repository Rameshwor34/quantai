# Deployment and live execution release gates

Current scope: public educational demo plus a private, opt-in paper workspace.
The intended product is global. Availability of a real-money service depends
on each operator, brokerage relationship, jurisdiction, and source entitlement.

## Free deployment

- [Project guide](https://rameshwor34.github.io/quantai/)
- [Interactive research app](https://rameshwor34.github.io/quantai/app/)
- [Trading Desk](https://rameshwor34.github.io/quantai/app/trading-desk/)

The existing GitHub Pages publication branch is `codex/project-site`, separate
from application source on `main`. This educational deployment contains
no brokerage login, real order submission, or account API. The public data
receipt covers committed demo bytes, not market authorization or investment
results. A deployment receipt pins the source revision and exported route
HTML; it is not a security certification. The publication checks compare the
guide, app home, Trading Desk and release receipt to served bytes.

For a CI-green clean main checkout:

```powershell
python scripts/publish_site.py
python scripts/publish_site.py --push
```

The first command checks a build without publishing. The second requires the
exact current remote main and green CI; a non-fast-forward push must not be
forced. No AWS opt-in, paid service, or production credentials are required.
GitHub Pages is appropriate for this educational demo, not a hosted real-money
brokerage service. See [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
and [HTTPS guidance](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https).
Do not transfer passwords, brokerage keys, account identifiers, or private
financial data through the public site.

## Separate production evidence gates

| Gate | Current evidence | Required before enabling real-money functionality |
| --- | --- | --- |
| Authorized market data | Free IEX reference adapter, unverified against a personally authorized account | Confirm current venue/data entitlements, price semantics, freshness, coverage and permitted display and execution use. No assumption that one venue is the national best quote. |
| Broker connectivity | Paper-only host allowlist and mock verification | Eligible operator personally completes onboarding and rights review, verifies separate paper/live account identity, scoped credentials, permissions, trading hours, broker status, and rate limits. |
| Durable orders | Local paper journal and ambiguous-ack fencing | Independent restart and recovery witness; no resubmit on uncertain acknowledgement; idempotency and cancel/replace races verified with broker events. |
| Reconciliation | Bounded paper account, position, order and fill observations | Independently reconcile cash, settlement, fees, corporate actions, open orders, reservations, positions and broker statements; suspend if mismatched. |
| Security and deployment | Static HTTPS release; local private console controls | Independent threat review, tenant isolation, secrets management, authentication and authorization, audit retention, disaster recovery, monitored kill switch and incident procedures. |
| Jurisdiction and customer rights | Not verified for real accounts | Written eligibility and data rights for each supported market; product/legal review of brokerage, execution, financial promotion, privacy and custody obligations. |
| Human decision | No real order transport | An eligible operator reviews the actual order at their authorized broker and personally submits it. No agent or model submits a real securities order. |

The pilot is intentionally no-cost. Free data access does not establish
commercial licensing or entitlement to executable live prices. A real
deployment capable of routing customer transactions may involve regulated
partners and recurring cost; neither is represented as already secured.

For a Nepal-based operator, [Nepal Rastra Bank's investment FAQ](https://www.nrb.org.np/2023/08/%E0%A4%A8%E0%A5%87%E0%A4%AA%E0%A4%BE%E0%A4%B2%E0%A5%80%E0%A4%B9%E0%A4%B0%E0%A5%81%E0%A4%B2%E0%A4%BE%E0%A4%88-%E0%A4%86%E0%A4%95%E0%A4%B0%E0%A5%8D%E0%A4%B7%E0%A4%95-%E0%A4%B2%E0%A4%97%E0%A4%BE%E0%A4%A8%E0%A5%80/)
describes restrictions on overseas investment. Applicable lawful exceptions,
broker eligibility and local professional advice must be established before
activation. Global product ambition is not a substitute for authorization.
No claim is made that the present operator or any prospective user qualifies.

The next measurable milestone is a private authorized, free paper data session
with actual quote and account observations, followed by a personally approved
paper lifecycle and an independent reconciliation report. See the
[connected-paper setup](connected_paper_frontier.md).
