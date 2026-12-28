# B80 — Macy's original earnings displays and later revisions (Q056, Q101, Q103, Q126)

**Scope:** retrospective, isolated public issuer press-release facts and exact arithmetic of displayed
financial-statement values. This is not SEC company-concept data, an authenticated historical receipt,
a formal restatement determination by QuantAI, market consensus, an equity return or an investment recommendation.
The earlier SEC API access/authorization gate is unchanged; no retry, bypass, external contact, or claim of
access to the blocked tagged-fact data. This documentary lane uses only issuer-hosted releases.

## Original and later public documents

- [November 16, 2023 Q3 2023 results](https://www.macysinc.com/newsroom/news/news-details/2023/Macys-Inc.-Reports-Third-Quarter-2023-Results/default.aspx):
  13-week and 39-week periods ending October 28, 2023.
- [February 27, 2024 Q4 and FY2023 original results](https://www.macysinc.com/newsroom/news/news-details/2024/Macys-Inc.-Reports-Fourth-Quarter-and-Full-Year-2023-Results/):
  14-week Q4 and 53-week annual period ending February 3, 2024.
- [November 25, 2024 preliminary Q3 2024 results](https://investors.macysinc.com/newsroom/news/news-details/2024/Macys-Inc.-Reports-Preliminary-Third-Quarter-2024-Results/default.aspx):
  initially disclosed an investigation and approximate cumulative affected delivery expenses in a
  USD132–154 million range. Preliminary range is not the final finding or a quarterly amount.
- [December 11, 2024 Q3 2024 results](https://www.macysinc.com/newsroom/news/news-details/2024/Macys-Inc.-Reports-Third-Quarter-2024-Results/):
  reported final cumulative amount approximately USD151 million and later revised comparative 2023 Q3/YTD
  values. The issuer states that reported net cash flow, inventories and vendor payments were unaffected
  by the matter. The issuer concluded no material historical impact and described revisions, not a
  restatement of previously filed financial statements.
- [March 6, 2025 Q4 and FY2024 results](https://www.macysinc.com/newsroom/news/news-details/2025/Macys-Inc.-Reports-Fourth-Quarter-and-Fiscal-Year-2024-Results/default.aspx?_sp=444fbca4-5fde-431d-9fc4-64c4abbeb979):
  revised 14-week and 53-week FY2023 comparatives. These are the later documents observed here, not proof
  that no other source disclosed the revised annual data earlier.
- [Issuer archive caveat](https://www.macysinc.com/investors/financials/quarterly-results/default.aspx?year=2023):
  certain historical periods were revised for delivery expense, while the original releases and
  historical 10-Q/K documents were not amended. A selection routine based only on an amended-form suffix
  would not detect all later public corrections.

Date labels describe source documents, not their precise release/dissemination time or an investor's
actual receipt. The issuer's planned December 12 10-Q filing is a plan, not verified actual acceptance.
No SEC-source data were fetched or inferred missing company-concept tags. No complete accounting table
or raw source file is committed.

## Actual displayed values and derived comparisons

All accounting differences below are from later revised comparative display minus original display,
in USD millions, except EPS and derived rates. The same fiscal period and issuer must match exactly.
Gross margin uses net sales; operating/net margins use total revenue. Diluted EPS is a per-share display,
not an additive flow. Do not reverse-engineer exact shares by dividing rounded income by rounded EPS.

| Fiscal 2023 period | Net income original → later | Gross margin difference | Tax contribution difference | Diluted EPS original → later |
|---|---:|---:|---:|---:|
| 13-week Q3 | 43 → 41 | −3 | +1 | 0.15 → 0.15 |
| 39-week YTD | 175 → 173 | −3 | +1 | 0.63 → 0.62 |
| 14-week Q4 | −71 → −128 | −77 | +20 | −0.26 → −0.47 |
| 53-week FY | 105 → 45 | −81 | +21 | 0.38 → 0.16 |

Net sales and total revenue were unchanged in all four compared displays. In the same 13-week Q3
comparison, net sales 4,860 and gross margin 1,958→1,955 imply a derived −500/81bp (~−6.17bp);
the two separately rounded published margin rates are 40.3%→40.2% (−10bp display difference).
These are different rounding objects, not a source inconsistency. The annual gross margin change of
−81 on net sales 23,092 implies approximately −35.08bp; displayed rates 38.8%→38.4% differ by −40bp.
The $60 million annual net-income difference is not the cumulative multi-year $151 million delivery
adjustment: scope, taxes and reporting periods differ.

Fiscal 2023 comprises 39+14=53 weeks (Jan29, 2023–Feb3, 2024). Original 39-week net 175 plus Q4
−71 gives a displayed sum 104 versus printed annual 105. Keep the +1m residual, which is compatible
with three independently rounded million-scale values (±1.5m conservative bound). Revised 173−128
equals the annual 45, while cost-of-sales and gross-margin bridge residuals are +1 and −1 respectively.
All 16 additive amount bridges are compatible with this display-rounding bound. A 53-week fiscal year is
not automatically comparable to a 52-week year, nor can diluted EPS be summed across component periods.

The December 2024 Q3 release reported roughly $13m total gross-margin expense adjustment, including
roughly $9m relating to the first half but recorded in the current quarter. A conditional timing-only
bridge separates $9m from the reported 2,864 cost of sales / 1,878 gross margin: 2,855 / 1,887,
approximately 18.98bp of net sales. The remaining $4m is a conditional same-quarter component of the
reported adjustment. This is not a new GAAP number, not exact revised quarterly net income, and not a
Q1/Q2 allocation. All such unavailable results remain null. The issuer additionally revised guidance
comparisons retrospectively; an adjusted old guidance label must not be treated as the originally released
forecast or independent market consensus.

## Implementation and tests

- `src/quantai/research/issuer_earnings_vintage_review.py`: explicit fiscal start/end and 13/14/26/39/52/53
  week durations, separate original/later-comparative/catchup display categories, signed whole-million source
  amounts, exact margin denominators, non-destructive rounding residuals and cutoff-label status.
  A formal SEC amendment or tagged fact is not inferred from a subsequent revised comparative.
- `scripts/audit_macys_earnings_vintage.py`: nine isolated documented snapshots, four old/later pairs,
  36 independent Decimal comparisons, 16 component-to-annual reconciliation cases, one timing-only
  current-quarter catchup scenario. Actual source values remain labeled retrospective.
  Repeated derived output SHA-256 `d6c8f1f0b5ffb7a3ce4921d92a91775189b509adbd54f75f78562e67acb18a39`.
- 38 new tests + 34 existing SEC admission tests = **72 passed**, no failures, errors or skips,
  JUnit SHA `b8a8039a9aa770a8ba73f960f72d0420dbe6ad26bc766a54cdf1657aa5032679`.
  Full Ruff clean. B79's integrated 1,069-test result remains historical; a new full run is not claimed.

Q056/Q101/Q103/Q126 remain partial: actual authorized isolated company-concept facts, accession-linked
acceptance and source clocks, unrounded account numbers, complete correction and source vintages,
legal/market/security identity and real forecast validity remain unverified. This provides real documentary
evidence of why relying solely on amended-form labels is insufficient, without weakening the SEC admission gate.
