# B63 — Specific Danaher conflict and three actual spin-off reference allocations

Q003/Q011/Q013/Q101/Q103/Q199: real issuer documentary action evidence
and illustrative cost-basis arithmetic, not an actual portfolio or tax
calculation. In particular `src/quantai/data/equities.py` names the
conflicting DHR observation **2016-07-05**. The issuer's independently
published spin-off records identify precisely that event and its
first regular-way post-distribution trading label. This resolves
the documentary action identity for a named candidate, not the
vendor price interval or either contradictory return. Do not
silently overwrite the historical panel or treat either quote jump
or an assumed zero as a realized return. Existing strict
`equity_missingness_bounds` excludes intervals touching a vendor
conflict; this run does not read or rerun the actual laptop panel.

## Source documentation and clocks

**Danaher / Fortive (DHR / FTV)**: [issuer June 1 declaration](https://investors.danaher.com/2016-06-01-Danaher-Declares-Pro-Rata-Dividend-Of-Fortive-Common-Stock-And-Announces-Expected-When-Issued-Trading-Of-Fortive-Common-Stock),
[July 2 completion](https://investors.danaher.com/2016-07-02-Danaher-Corporation-Completes-Separation-of-Fortive-Corporation),
[Fortive July 7 issuer filing](https://investors.fortive.com/sec-filings/all-sec-filings/content/0001193125-16-643459/d208926d8k.htm),
[Danaher official tax document index](https://investors.danaher.com/FTV-cost-basis-allocation) and
[Form 8937 and explanatory memo](https://filecache.investorroom.com/mr5ir_danaher/330/download/Tax%20Basis%20Memo%20and%20Form%208937.pdf#page=1).
Record June 15, 2016, distribution Saturday July 2; one FTV share
for two DHR shares with DHR shares retained, first regular-way FTV
trading and expected brokerage credit July 5. June 1 announcement
describes expected FTV WI and ex-distribution DHR WI from June 13:
DHR regular-way cum-rights and DHR WI ex-rights were different
instruments/entitlement bases. July 2 completion confirms the
distribution, not actual settlement of any particular holding.
The memo's signature date is July 6, after the July 5 market
reference label; neither that signature nor a current document
retrieval proves exact historical publication or observation time.

**GE / GE HealthCare (GE / GEHC)**: [parent November 30 2022 declaration](https://www.ge.com/news/press-releases/ge-board-of-directors-approves-separation-of-ge-healthcare),
[parent January 4 2023 completion](https://www.ge.com/news/press-releases/ge-completes-separation-of-ge-healthcare),
[independent child completion announcement](https://www.gehealthcare.com/en/about/newsroom/press-releases/ge-healthcare-completes-spin-off-and-begins-trading-on-nasdaq),
[Form 8937 attachment](https://www.ge.com/sites/default/files/general-electric-form-8937-attachment.pdf)
lines 14–16. Record Dec 16 2022; effective after market close Jan
3 2023; regular GEHC Jan 4. One GEHC for three GE; retained GE
share count unchanged. GE distributed ~80.1% of GEHC outstanding,
not 100%. The issuer's [shareholder FAQ](https://www.geaerospace.com/investor-relations/shareholder-services)
describes separate fractional cash treatment.

**GE / GE Vernova (GE / GEV)**: [Feb 29 2024 declaration](https://www.ge.com/news/press-releases/ge-board-of-directors-approves-spin-off-of-ge-vernova-ge-vernova-and-ge-aerospace-to),
[GE parent confirmation](https://www.geaerospace.com/news/press-releases/ge-aerospace-launches-independent-investment-grade-public-company-following),
[GEV confirmation](https://www.gevernova.com/news/press-releases/ge-vernova-completes-spin-off-begins-trading-new-york-stock-exchange)
and [GE Form 8937 attachment](https://www.geaerospace.com/sites/default/files/ge-form-8937-attachment.pdf)
lines 14–16. March 19 record, before market open April 2 2024
distribution and regular GEV trading label. One GEV for four GE,
retained GE unchanged, all GEV distributed. The anticipated
March 27–April 1 GE WI ex-rights market is documented independently
of regular GE cum-rights; account eligibility cannot be inferred
from label alone. [Child FAQ](https://www.gevernova.com/investors/faq)
confirms that record-date shares sold before distribution could
lose entitlement and fractional shares were pooled for cash sale.

Reviewed dated documentary facts from publicly available issuer
sources Dec 27, 2026 UTC. No raw documents, third-party quotes,
CUSIP database, licensed history or source body copied into the
repo; no automated exchange/OCC access or SEC blocker bypass.
This is a limited manually checked factual illustration, not a
commercial data reuse or investor tax license. Issuer references
are not independent price-feed receipts. The two GE examples are
additional source-supported witnesses, not proven members of
the eleven contradicted historical events.

## Reconcile published illustrative examples

Parent share count unchanged. Child entitlement equals old eligible
whole units times the announced ratio, then whole/fractional
entitlement tracked separately. No implied allocation credit,
cash-in-lieu, taxes or realized return. Every amount below refers
to the issuer's published **illustrative input**, not actual investor
holding or trading data.

Compute exact post-event per-old-share reference basket:
parent reference mark plus child reference mark times stock ratio.
This omits no child economic value and does not falsely turn a
stock distribution into cash income.

| Case | Parent mark | Child mark | Child per old share | Combined per old share |
|---|---:|---:|---:|---:|
| DHR/FTV July 5 2016 high-low averages | $78.94 | $49.11 | $24.555 | $103.495 |
| GE/GEHC Jan 4 2023 opens | $68.41 | $54.13 | $18.043333… | $86.453333… |
| GE/GEV April 2 2024 opens | $140.53 | $142.85 | $35.7125 | $176.2425 |

DHR's actual vendor conflict is now independently identified as
a date coincident with the distributed FTV trading commencement;
the $103.495 indicative combined reference value is **not** a
July 5 closing total return because the comparable pre-distribution
price, mark basis and vendor exact native predecessor/receipt are
unavailable. GE open prices cannot be used as closing marks or
as proof of what was observed at decision time either. All real
return cells remain quarantined or missing; no fabricated zero.

The issuer's illustration allocates an explicitly supplied old
basis by relative value. DHR first rounds per-parent child value
$24.555 to $24.56 for its basis worksheet; it does **not** change
the raw economic entitlement value. Exact-weight alternative differs
by approximately 0.003685 percentage points of parent allocation.
Use full precision in GE examples (display percent is rounded
only for presentation). Exact Fraction arithmetic and separate
Decimal oracle match 6 reported display amounts per case (18/18).

| Published illustration | Old units / stated basis | Whole child / fraction | Parent basis | Child full basis | Child fraction basis | Whole child basis |
|---|---:|---:|---:|---:|---:|---:|
| Danaher | 105 / $3,150 | 52 / 0.5 | $2,402.52 | $747.48 | $7.12 | $740.36 |
| GE HealthCare | 1,200 / $12,000 | 400 / 0 | $9,495.53 | $2,504.47 | $0 | $2,504.47 |
| GE Vernova | 1,200 / $12,000 | 300 / 0 | $9,568.41 | $2,431.59 | $0 | $2,431.59 |

All exact bases reconcile to original stated basis. Cash-in-lieu
amount for DHR 0.5 share not independently observed; not calculated
as 0.5 × $49.11 or from fraction basis, which is a separate item.
A caller-declared observed cash receipt can enable a purely
arithmetic cash-minus-stated-basis result; no tax liability computed.

A distinct **fictional sequential GE lot** keeps same 1,200 GE
shares from 2023 through 2024 with no intervening disposition or
adjustments, retains 400 GEHC and gets 300 GEV. The second allocation
consumes only remaining GE basis after the first allocation, not
original $12,000 again. Exact total $12,000; independently rounded
display GE $7,571.42, GEHC $2,504.47, GEV $1,924.10 sums to $11,999.99,
a one-cent display residual explicitly preserved. No personal tax
law, taxable event determination, account eligibility or actual
ledger is inferred.

## Reproduction

```bash
python -I -B scripts/audit_documented_spinoff_allocations.py
python -m pytest -q tests/test_spinoff_allocation_review.py tests/test_election_merger_review.py tests/test_paper_action_entitlement.py tests/test_financial_missing_held_bounds.py
ruff check .
```

Actual public-document scalar inputs manually checked and repeated
offline arithmetic, stdout SHA-256
`51fa514477d37325dbd3a333b297f330da1004c7c9c94fccd26ee819447b2994`.
56 tests pass (15 new); full Ruff passes. Current cloud venv already
had B62 needed dependencies. Actual 11 flagged outcomes remain
unreconstructed until local authorized lineage, identity,
comparable price marks, and actual account evidence are verified.

Traceability: Q003 changes from external-evidence-only to partial
evidence because the named DHR date now has actual documented event
identity and terms. This is not closure or proof of any repaired return.
