# Trading Desk: a reproducible five-minute review

This walkthrough uses only the local fictional presets. It works without a broker,
market-data account or wallet. It is an arithmetic and workflow demonstration,
not investment research on these fictitious instruments or a trading recommendation.

Start the web app according to its README and open `/trading-desk/`. The new
section navigation links directly to the relevant forms. If a quote becomes
stale during a demonstration, reload the fictional ticket and review again.
The timestamp is a device-clock witness for the fictional case, not market time.

## 1. USD whole-unit ticket and depth

1. Load fictional demo, then **Review hypothetical ticket**.
2. Under **Declared depth ladder**, select **Load fictional USD ladder
   (replaces levels)**. The 12-unit intent has limit USD 10.05, 8 units visible
   at USD 10.05 and 4 at USD 10.06.
3. Expect 8 modeled matched units, 4 unmatched, principal USD 80.40.
   The higher level is outside the limit. Neither the absence of other levels nor
   the modeled fill proves actual liquidity.
4. Stage the paper rehearsal, then model one snapshot match. The unmatched
   remainder closes; model reserves release. Alternatively stage and cancel.
   These are separate in-memory rehearsals, never a live order.
5. Download the current review JSON or depth comparison JSON if needed.
   A receipt binds declared inputs and arithmetic, not venue authenticity.
   Replay the depth JSON in **Verify a depth comparison**. No upload needed.

## 2. Fractional and cross-venue economics

1. In **Fractional spot precision review**, load the fictional fractional example,
   then review it. The XCOIN/EUR buy limit requests 0.025 base units.
2. Select **Load fictional A ladder (replaces levels)**.
3. In **Matched two-venue comparison**, select **Load fictional B scenario
   (replaces comparison inputs)**. The two hypothetical venues differ in the
   declared price and fee assumptions, with the same full quantity and clock.

| Input or result | A-DEMO | B-DEMO |
| --- | ---: | ---: |
| Ask (EUR/base) | 1234.5678 | 1234.5677 |
| Base matched | 0.025 | 0.025 |
| Variable fee (bps) | 10 | 20 |
| Fixed fee (EUR) | 0.01 | 0.01 |
| Buy gross rounded up (EUR) | 30.87 | 30.87 |
| Fee rounded up incl. fixed (EUR) | 0.05 | 0.08 |
| Modeled all-in cost (EUR) | 30.92 | 30.95 |

The signed A minus B amount is EUR -0.03. The lower quoted ask alone does not
mean a lower all-in modeled cost. This comparison is fictional, not routing
advice. Untick the identity convention, change the B visible quantity to 0.02,
or let either observation expire: the cross-venue cost comparison is withheld.
Reload the fictional scenario to restore the inputs.

## 3. What a reviewer can measure next

Use independently adjudicated, rights-cleared or customer-owned observations
to compare identical review tasks against existing analyst workflows. Measure
validity checks, replay success, time-to-reconcile, unresolved exceptions and
price/fee attribution differences. Preserve failed or incomplete cases.

Before real account or execution integration, the outstanding requirements
include verified instrument identities and venue terms, source rights, secure
isolated identity and account handling, broker sandbox reconciliation, durable
atomic order state, emergency controls, and an independent security review.
User-operated real execution requires separate eligibility and explicit
confirmation. See [product direction](trading_product_direction.md).
