# B89 — Q051: dated credit migration and fictional mandate-transition costs

Original audit item Q051 (PDF page 13) requests dated credit-change evidence where authorized
and simulated eligibility transitions. This addendum builds on the existing
[dated classification guide](financial_dated_classification_guide.md) and keeps documentary
facts separate from the generated scenario. It does not change a production mandate or rating.

## Documentary events — isolated factual citations, not a rating history feed

| Source-labeled date | Documented action | Scope distinction |
|---|---|---|
| 2011-04-18 | S&P kept AAA and moved outlook negative | US long-term sovereign; negative outlook alone is not negative watch |
| 2011-07-14 | S&P placed AAA/A-1+ on negative CreditWatch | rating not yet downgraded |
| 2011-08-05 | S&P lowered AAA to AA+; negative outlook | long-term sovereign; the federal banking agencies independently confirmed the event |
| 2023-05-24 | Fitch put the US AAA rating on negative watch | long-term foreign-currency issuer default rating; no downgrade yet |
| 2023-08-01 | Fitch lowered AAA to AA+, stable outlook | long-term foreign-currency issuer default rating; US Treasury independently confirmed the downgrade |
| 2025-05-16 | Moody's lowered Aaa to Aa1, outlook became stable | long-term issuer and senior unsecured ratings; agency's own public announcement |

Source citations (checked 2026-12-28):
- [S&P April action](https://spcom-disclosure-next.use1.prod.ratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/6601648),
  [July action](https://spcom-disclosure-next.use1.prod.ratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/6761817),
  [August action](https://spcom-disclosure-next.use1.prod.ratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/6802837).
  The indexed agency disclosure excerpts were visible; full text did not render through the search tool.
  [Joint US banking-agency statement dated August 5](https://www.federalreserve.gov/newsevents/pressreleases/bcreg20110805a.htm)
  independently substantiates the downgrade and regulatory treatment.
- [Fitch's later dated notice cites the May 24 watch](https://www.fitchratings.com/research/us-public-finance/fitch-places-muni-ratings-tied-to-us-sovereign-on-rating-watch-negative-26-05-2023).
  [August action](https://www.fitchratings.com/research/sovereigns/fitch-downgrades-united-states-long-term-ratings-to-aa-from-aaa-outlook-stable-01-08-2023/)
  corroborated by the [Treasury borrowing advisory report](https://home.treasury.gov/news/press-releases/jy1865/).
- [Moody's May 16 sovereign action](https://www.moodys.com/web/en/us/about-us/usrating.html).
  No separate government corroboration was established for this action in this review.

These are narrow documentary facts, not a licensed issuer/security-level series. No agency text
corpus, full rating table, proprietary identifiers, or rating-provider data files are copied into
the product or used as program inputs. No authenticated historical feed reception timestamp,
complete vintage, security-specific mapping or commercial rights are established. Outlook, watch,
issuer default rating, obligation rating and short-term rating are not interchangeable. A source's
date label is not proof of availability at a decision instant, so no intraday decision or backtest
is inferred. Do not infer probability of default from an ordinal rating or use these isolated
actions to fill missing agency history or determine current multi-agency eligibility.

The distinction matters: in the 2011 actual joint banking-agency announcement, risk weights for
covered US Treasury, government and agency securities, including GSE securities, remained unchanged
as a result of the downgrade; other federal banking-agency treatment was also unaffected. This is
the specific historical announcement, not an interpretation of current law or of every investor,
collateral contract, institution or regulation. A fictional single-agency policy requiring only the
top long-term grade would instead reject the represented lower grade, if the scope and evidence were
established; an otherwise identical threshold allowing the next grade would not. Neither represents
an actual regulatory mandate, nor does a rating action demonstrate forced selling or a price effect.

## Same-mark generated transition scenario

New program `quantai.data.credit_migration_transition.credit_migration_transition` uses the existing
dated classifier (strict prior availability and explicit withdrawal). It requires adjacent decisions
under one anonymous rating mandate with identical opening security values and identifiers. This is
an isolated comparison, not a multi-period replay. Unknown rating or policy-withheld watch is not
recoded as below-threshold and is not automatically liquidated. A below-threshold exposure is subject
to a stipulated immediate fictional disposition requirement; explicit per-security sale capacity
and cost constraints limit the modeled sale. Missing capacity/cost is withheld, not assumed zero or
unlimited. The post-cost security value and modeled unsettled proceeds reconcile to opening value
less rounded-up transaction costs; no free cash proceeds or reinvestment are assumed. The full
opening position value is the turnover denominator, and reported gross turnover here is one-sided
disposition only. No default loss, price drift, liquidity estimate, actual trade or real investor
outcome is claimed.

Reproduce the anonymous demonstration from a source checkout:

```sh
python scripts/audit_credit_migration_transition.py \
  --classification scripts/fixtures/dated_classification.synthetic.json \
  --before 200 --after 300 \
  --sale-inputs scripts/fixtures/credit_migration_sale_inputs.synthetic.json
```

In the frozen generated example, at issue 200 the 600-minor-unit holding's negative watch
withholds eligibility, without a downgrade or sale. At 300, that holding has a known below-minimum
rating and the other 400-minor-unit holding's rating has been withdrawn. Capacity 450 and fee 25 bp
give a modeled sale 450, rounded fee 2 and unsettled proceeds 448. The remaining securities are worth
550 (150 known-ineligible and 400 unknown), total modeled post-cost value 998, gross disposal
turnover 45%, and mandate resolution remains withheld/unresolved. Capacity 600 would remove the
known-ineligible holding but would still not cure the 400 unknown. Missing sale inputs leave the
full 600 unresolved. This is anonymous generated arithmetic, not any actual sovereign's liquidity.

Two existing adjacent workflows exposed source-checkout import failures for the dated classification
and dated mandate replay commands without an installed package/PYTHONPATH. The initial related
test integration had one actual failing subprocess; both imports were corrected with explicit
source-checkout paths and their prior supported outputs separately preserved.

The new CLI accepts bounded local nonsymlink JSON inputs, rejects duplicate keys and nonfinite
numeric constants, and never silently supplies missing liquidity. Earlier supported stdout receipts:
classification `3702dc14cfc9df7c73706c1fa1499f6bed7419ccb05ff12881dc5af13f7a21d0`;
mandate `cca984b8d00743f94c68a39ae2abf17b24bbcf69b970a6202ed508135083a006`.
Portable tests normalize only platform stdout line endings. Anonymous new scenario stdout SHA-256
`036699da796eed9730fe68a945a2fa0bf85a24fb3129eda0a3a6d24a3d5a257b`.

Q051 remains partial pending licensed point-in-time histories, actual security mapping, independent
reception records and real liquidity/mandate evidence. Q293 also retains its prior state. No public
historical data artifacts or main changes.

**65/65 distinct focused local cases passed** (45 new, 20 existing related mandate-replay tests),
zero errors/failures/skips, elapsed 47.990 seconds. The eight-capacity by seven-fee grid independently
checks rounding and wealth conservation and verifies cost monotonicity. Earlier failed import-only
execution is retained in this account; corrected outputs match. JUnit SHA-256
`99bd3d4ef7631f6ab4160f0b8a0871ca4b33c07fba869983321fc1d95b84f60b`.
Repository Ruff clean.
