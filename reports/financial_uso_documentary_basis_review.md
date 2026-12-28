# B82 — Commodity pool NAV, displayed market basis and actual capacity constraints (Q032, Q033, Q054, Q061, Q065, Q101, Q103)

**Scope:** retrospective isolated sponsor facts, arithmetic of one current displayed observation, and the separate
November 2021 regulatory account of 2020 operational constraints. No actual order, investor portfolio,
fund return, price feed, execution, strategy profit or recommendation. The 2026 displayed observation is
not added to the original campaign/holdout and is not a model training datum.

## Sources and dated evidence

The CFTC [November 8, 2021 press release](https://www.cftc.gov/PressRoom/PressReleases/8457-21)
and [settled order](https://www.cftc.gov/media/6716/enfunitedstatescommodityorder110821/download)
(pp. 3–6) document actual USO benchmark, registration, clearing constraints and disclosure events.
The sponsor's [USO product facts](https://www.uscfinvestments.com/uso), [holdings display](https://www.uscfinvestments.com/holdings/uso),
and [disclosures](https://www.uscfinvestments.com/disclosures) provide limited December 24, 2026 facts and
explain the distinction between NAV, traded prices, fund exposure, and creation/redemption.
Historical NAV download is explicitly unavailable in the observed sponsor page; do not infer the missing
monthly/daily rows, bypass unavailable data, or assert data rights. Only limited factual values and derived
arithmetic are recorded; no data file, full holdings table, distribution series, protected exchange quotes
or third-party dataset is committed. Commercial source rights and independent observations are still unknown.

The [official NYSE holiday schedule](https://www.nyse.com/trade/hours-calendars) specifies a 1pm ET core close
on December 24, 2026; USO's sponsor page labels the comparison midpoint as 4pm, explaining it is generally
measured at NAV calculation. The scheduled core close is not a verified observation of that midpoint or NAV.
After-hours activity and the actual NAV timestamp are not independently resolved.
The CME CL multiplier is already documented in [B68](financial_wti_signed_settlement_review.md).

## One actual displayed observation: net assets, market price and exposure

As of sponsor label December 24, 2026, the reported net assets/share-count quotient rounded to the
displayed NAV. The separate midpoint premium calculation reproduced the sponsor's rounded −0.48%;
using the last-trade display instead produces approximately −0.49%. These two price objects are not
interchangeable. The nominal midpoint label is 180 minutes after the scheduled core close; even equal
nominal labels would not prove synchronized receipt. Actual same-clock NAV/price pairing and execution
are unverified; the computed difference is not a fund return, realized discount capture or arbitrage.

The same-dated sponsor holdings display includes one February 2027 WTI futures line. Its displayed
quantity × standard contract multiplier × displayed price exactly reproduced the row amount. Its conditional
notional / reported fund net-assets ratio was approximately 90.90%, not a fair-value carrying asset,
the fund's entire risk, leverage, cash exposure or P&L. Adding exposure notional to cash and collateral
cannot establish accounting NAV.

**Source-rights forward restriction (B85):** the sponsor's exact market-like display input is private,
not a repository fixture or public feed. The reproducibility script requires the exact private
354-byte normalized factual snapshot SHA-256
`9d5492b35145c6c09f65e6ac96fcca0e0765926c95e20326927f737ae7f648d8` supplied locally.
The existing B82 historical commit and exact derived receipt remain audit provenance; this forward
change removes the source-valued point fixture from the current public tree without rewriting history.
[USCF website terms](https://www.uscfinvestments.com/terms-of-use) restrict copying/distribution and
commercial onward use; no permission is inferred from the displayed facts or derived arithmetic.
Do not publish the private snapshot or aggregate receipt with recoverable point-level data.

The sponsor also records a 1-for-8 reverse share split dated April 28, 2020, with retrospective
historical per-share NAV/shares adjustment. Such adjusted historical share displays are not
contemporaneous raw holdings. No missing pre/post split marks or fractional settlements are reconstructed.
The historical sponsor risk materials describe later-month contract holdings in 2020 and an eventual
transition toward primary benchmark holdings over 2023–24. This is not a constant-maturity futures
or spot-price fund assumption. No 2020 fund NAV or daily traded return is claimed from this source.

## Actual regulatory chronology: distinct registration, clearing and secondary-market states

The 2021 CFTC order states that:

- April 1, 2020 benchmark was the May WTI contract; on April 20 it was June WTI, with significant
  June holdings and no May position. Generic nearest-month negative settlement cannot be assigned
  to USO as a fund P&L. The actual fund inventory and realized roll P&L are not established.
- Around April 21 share registration capacity was exhausted and new basket creation suspended.
  Existing share secondary trading and basket redemption continued; creation suspension is not a
  market halt or a blanket ban on selling.
- April 22 the existing FCM conveyed a limitation on additional futures exposure from new creations;
  written confirmation followed April 23. April 24 clarification preserved existing-position
  rebalancing (and the order reports continued rolling/clearing of existing positions).
  Earlier public notices did not adequately specify the restriction, according to the CFTC.
- Around May 21 a pre-effective amendment described the restriction. The order reports further
  agreements with a second and third FCM around May 28 and June 9. These are agreements, not
  verified new trade capacity.
- Around June 12 the amended registration became effective and the new disclosure document
  was accepted, authorizing new shares. On June 20 the issuer announced renewed offers for
  creation baskets. Registration authorization does not prove the timing/size of actual creations,
  successful futures purchases, secondary-market liquidity or arbitrage.

All event labels here are retrospective descriptions by the **2021** order. That order is not an
available 2020 decision input. We withhold its reconstructed state when the conservative observer date
is before or equal to the order's document date. This does not establish when an original investor
learned any individual fact. No undocumented dates are assigned exact benchmark holdings or actual
creation/clearing capacity.

## Verification

`src/quantai/research/commodity_pool_documentary_review.py` separates net asset/share basis, signed displayed
premium, last trade, nominal close versus actual quote clock, notional exposure versus carrying value,
and retrospective order date from economic event labels. The dated restriction state never asserts
actual creation or hedging capacity, orders, fund return or historical receipt.

`scripts/audit_uso_documentary_basis.py` uses isolated sponsor facts and 12 order-event labels, three
independent exact Decimal or rational checks for NAV rounding, displayed premium and notional amount.
Repeated aggregate receipt SHA-256 `48c4e864514182db2232e52334a853396dcddbfef475dbb8a21a31bb4459cd10`.
Original B82 run: 36 new tests + 13 prior cross-venue exposure + 18 endpoint-clock + 27 futures margin = **94 passing**,
zero failures/errors/skips. JUnit `e2bfebcd653899f019a0c50e09f61bc3c92c321e77dc11315ff9b7e88f2949f5`.
First command named a nonexistent adjacent test path and collected no tests; reran the four exact paths
above. Full Ruff clean. No new model, backtest, full market quote download, full account inventory or execution.

Q032/Q033/Q054/Q061/Q065/Q101/Q103 remain partial. Actual historical fund NAV and executable market returns,
daily margin/exposure, source rights, actual trade receipts, original source publication clocks and
independent market evidence are still needed. No state promoted.
