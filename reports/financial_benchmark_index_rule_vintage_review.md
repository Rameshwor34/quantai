# B67 — Dated benchmark eligibility methodology break, not a reconstructed index

**Q037, Q005, Q101, Q103, Q164.** B67 records a documented real methodology
change and separates its rule-only effect from portfolio or benchmark
returns. It does not reproduce an index, infer membership or weights from
rules, fetch a market-data feed, or claim a license for commercial
benchmark use. All numerical cohort weights below are fictional.

## Actual methodological evidence

The index provider's [July 31, 2017 decision](https://press.spglobal.com/2017-07-31-S-P-Dow-Jones-Indices-Announces-Decision-on-Multi-Class-Shares-and-Voting-Rules)
and [parallel methodology release](https://press.spglobal.com/2017-07-31-S-P-Dow-Jones-Indices-Announces-Changes-to-the-S-P-U-S-Indices-Methodology-and-to-the-Pricing-of-Bankrupt-U-S-Listed-Securities)
document a same-date restriction on admitting multi-class companies as
ordinary new candidates to the Composite 1500 family (500, 400 and 600).
Pre-existing constituents were preserved under that particular change.
The provider explicitly distinguished other index families, including
its total-market and global BMI families. The parallel release
distinguished internal component migrations, spin-off cases and
certain mandated new share-class distributions from ordinary new
candidates. No blanket automatic removal, new admission or exceptions
are inferred from these dates.

The [April 17, 2023 decision](https://press.spglobal.com/2023-04-17-S-P-Dow-Jones-Indices-Announces-Results-of-S-P-Composite-1500-Index-Consultation-on-Share-Class-Eligibility-Rules)
reopened ordinary multi-class candidacy on that date subject to all
remaining eligibility tests, with tracking stocks still excluded.
The provider stated that the amendment by itself did not immediately
change its constituents. The [provider-produced 2023 decision PDF](https://www.spglobal.com/spdji/en/documents/indexnews/announcements/20230417-1463543/1463543_prapril20231500shareclassconsultresults.pdf)
corroborates the stated date and scope. These are summaries of factual
rule decisions, not a copy of the underlying methodology text or
licensed data.

| Reviewed date labels | Ordinary nontracking multi-class candidate, share-structure dimension only |
|---|---|
| Before 2017-07-31 | Not established by these documents |
| 2017-07-31 through 2023-04-16 | Excluded on this dimension |
| 2023-04-17 through bounded 2023-09-18 review endpoint | Not excluded on this dimension |
| After bounded review endpoint | Not evaluated |

This bounded review neither asserts every intervening rule was otherwise
unchanged nor retroactively applies a current methodology. The provider
described both amendments as effective on their announcement dates; exact
intraday publication and actual receipt timestamps are unavailable.
The boundary-day documentary classification must not be used as an
as-known trading decision. The model does not reconstruct or supply
point-in-time daily constituent records.

### A dated example with independent issuer identity evidence

Airbnb's own [2023 Q2 10-Q hosted in its investor-relations archive](https://s26.q4cdn.com/656283129/files/doc_financials/2023/q2/3aec2916-f24a-4a9e-8a59-bdbcabe8c4bb.pdf)
identifies the Nasdaq-listed Class A common equity ABNB, and reports
multiple classes outstanding at its July 21 date; the filing is signed
August 3. The identity evidence predates the provider's [September 1, 2023
index announcement](https://press.spglobal.com/2023-09-01-Blackstone-and-Airbnb-Set-to-Join-S-P-500-Others-to-Join-S-P-100%2C-S-P-MidCap-400-and-S-P-SmallCap-600),
which scheduled addition of Airbnb to the S&P 500 before the open on
September 18. The provider's later [August 2024 commentary archive,
Japanese edition](https://www.spglobal.com/spdji/jp/documents/commentary/market-attributes-sp500-202408.pdf#page=15)
records the ABNB addition under a September 15 date label.

The September 15 (later commentary change-date label) and September 18
(announced before-open effective date) labels are retained separately;
the apparent Friday-close/Monday-open convention is a plausible
interpretation, not evidence of an exact execution or receipt clock.
The provider's historical addition reference is documentary
corroboration, not a licensed daily constituent/weight history. The
company's limited disclosed share-class identity is not a complete
methodology eligibility audit, and the earlier dated announcement does
not establish an actual membership snapshot, inclusion weight or fill
on a specific day. There is no claimed causal attribution of the
company's admission to the rule change; other tests and committee
discretion remain material. No share counts, corporate filings,
index tables or provider raw documents are embedded in the repo.

## Fixed-cohort counterfactual for the rule break

The new pure reader labels calendar intervals, refuses to treat a span
crossing April 17 as one unchanged share-rule vintage, and leaves all
actual benchmark comparison fields null. Outside-candidate rules are
not reapplied to incumbent, migration, spin-off, or new-class special
cases. Tracking and unknown identities are retained explicitly;
an ordinary dimension pass is not candidate selection.

On an entirely fictional fixed cohort of five candidates, each identity
and hypothetical opening mass held invariant across both rules:

| Fictional category | Weight |
|---|---:|
| Known single nontracking | 30% |
| Known multi nontracking | 35% |
| Known tracking | 10% |
| Unknown single vs multi, known nontracking | 15% |
| Known multi, unknown tracking status | 10% |

The share-dimension-passing mass is 30–45% before the amendment and
80–90% after. Pairing the same unknown identity across both policies
gives a rule-only change bound of **+35 to +60 percentage points**.
A separate direct exhaustive four-state oracle reconciles all six
bound endpoints. An unknown tracking single-class candidate can have
any eligibility mass in either snapshot, yet identical unknown
tracking in both versions gives exactly zero rule effect; subtracting
unpaired marginal ranges would incorrectly allow a change.

No actual constituent weight, inclusion probability, trade, price or
return has been estimated. A real structural-break attribution requires
licensed matched member weights and outcomes and dated rule identities.
This isolated conditional mass calculation is not a performance or
causal financial claim.

## Verification and evidence limits

`python scripts/audit_index_rule_vintage.py` runs without network data,
with byte-identical outputs twice (SHA-256
`ded42a8c8d80080dc5823911cdc718f1de4bb9f688eb49a56f02bab109d8464a`).
Full Ruff and 117 tests across new rule-vintage (50), benchmark mandate
(41) and asset-class benchmark planning (26) passed. Source documents
were reviewed manually via the provider/issuer public sites; no
proprietary dataset retrieval, redistribution, a license grant, or
claim of broad point-in-time completeness.

Q037 gains actual dated rule evidence and a scoped rule-only bound.
Q005 remains blocked for the exact historical membership roster (one
documented outside addition is not the missing dataset). Q101 and Q103
remain partial: different documented date labels and independent issuer
identity evidence, not an authenticated historical observation clock.
Q164 remains partial: no actual point-in-time benchmark weights,
investable costs, source permission or full outcome attribution.
