# B71 — Dated crude option contract distinction and conditional signed dispositions

**Q073/Q061/Q062/Q068/Q101/Q103/Q117/Q118.** Documentary facts and
generated offline conditional accounting only. No real option position,
assignment notice, exercise instruction, clearing activity, physical
delivery, premium, fee, trading access or historical account ledger.

## Actual exchange terms and documented dates

[NYMEX submission 21-201](https://www.cmegroup.com/market-regulation/rule-filings/2021/6/21-201.pdf),
filed June 18, 2021, identifies both Light Sweet Crude Oil Option
(LO, chapter 310) and European Financial Option (LC, chapter 550;
LCE Globex/LC ClearPort in the dated filing). The harmonization
amendments were certified for July 11, 2021, effective July 12 trade
date, principally covering special price fluctuation rules and
format. The chapters' option-type and trading-unit terms distinguish
the products. This dated filing provides documentary evidence of
the reviewed rule text then; it is not a daily historical product
calendar or proof of each client's receipt.

The separately published current official
[chapter 310](https://www.cmegroup.com/content/dam/cmegroup/rulebook/NYMEX/3/310.pdf)
and [chapter 550](https://www.cmegroup.com/rulebook/NYMEX/5/550.pdf)
confirm the relevant factual distinctions:

| Reviewed product | Exercise style | Conditional disposition on exercise/assignment |
|---|---|---|
| LC | European, at expiry | Cash intrinsic payoff from referenced CL settlement; 1,000-barrel multiplier |
| LO | American, eligible business days through expiry | Position in the named CL future, not immediate physical delivery of oil |

Both published chapters set the option's expiration three business
days before termination of the underlying CL future and provide for
an announced option expiry. The announcement, holiday/business-day
schedule, any exchange special closure, exact execution/exercise
clock, customer restriction, exercise threshold, automatic exercise,
contrary instruction and actual account allocation are not supplied by
the generic rule text. They cannot be reconstructed from weekdays alone.

CME's 2021 filing and current rulebook are not retroactive proof of
the operative terms for the May 2020 option. A contemporaneous
official option-expiration listing for that specific contract was not
verified; this review therefore supplies no actual April 2020 option
expiry, exercise or cash settlement. B70's clearing-methodology
switch remains entirely separate from exercise and assignment rules.

### Different meaning of the active contract versus first nearby

The [CFTC WTI report](https://www.cftc.gov/media/5296/InterimStaffReportNYMEX_WTICrudeOil/download)
section III.C footnote 38 specifies the May 2020 future lost its
*active-month* status at 18:00 Eastern on April 16, beginning the
April 17 trade date. Exact local civil conversion for that reported
event is 22:00 UTC. The May future remained the nearest expiring
future until its April 21 last trade; June was active after that
transition. As already independently checked in B68, the
[EIA first contract series](https://www.eia.gov/dnav/pet/hist/RCLC1D.htm)
continues to represent May on April 17, 20 and 21. The provider
[alias definitions](https://www.eia.gov/dnav/pet/TblDefs/pet_pri_fut_tbldef2.asp)
refer to earliest delivery date, not the active month's settlement
procedure. These are distinct reference semantics, not contemporaneous
substitutes. The CFTC reported transition time is retrospective
documentary event evidence, not actual historical receipt or data
availability. Full licensed named contract history remains external.

No rulebook documents, market-data series or underlying raw tables
were downloaded to the public repository. Only necessary isolated facts
and linkable source references are retained. Public visibility does
not confer rights to redistribute exchange source data or authenticate
historical exercise records.

## New bounded exact accounting lane

The existing generated option-expiry fixture is for equity-like
positive strike and underlying cash/physical delivery. It is not
changed, broadened implicitly to futures, or relabeled. The new
`crude_option_disposition_review.py` requires explicit LC/LO type,
signed whole option position, allocated count, signed cent-tick
strike, named underlying futures identity, and a complete declared
daily business-session calendar. It independently verifies the
third-prior-declared-business-day result matches the supplied
announced expiry; missing daily flags, duplicate days, wrong expiry
or absent future last trade are refused. The calendar is fictional
in all tests, not an actual exchange calendar.

LC requires an explicit expiry-day exercise or assignment and, for
cash exercise, an explicit signed settlement reference. For allocated option count a, sign of fixed position s (±1), payoff direction d
(call +1, put -1), strike K and settlement F in USD cents/barrel,
conditional exercise cash in USD cents is
s × a × 1000 × max(0, d × (F-K)).
A missing reference leaves cash unknown, not zero.

LO can only apply an explicit sign-compatible exercise/assignment
on a supplied business day by expiry. It conditionally yields
s × d × a named futures contracts at the given strike. No immediate
intrinsic cash, physical barrels or variation margin is inferred.
Option premium, clearing entries and any actual subsequent futures
settlement are separate evidence. An explicit unexercised expiry at
the supplied expiry may have zero exercise obligation; absence of
a disposition is not zero. Partial allocation leaves full-contract
totals unknown rather than assuming the remainder expired.
Independently supplied fictional claims must match the proper cash
or exact named futures identity, count and entry strike; no actual
cash movement or position is asserted.

In three illustrative fictional events, a long LC call on two
contracts with strike -5 and reference -2 USD/barrel yields expected
exercise cash $6,000 and zero future contracts. A long LO call
exercise on two, before declared expiry, conditionally creates
+2 named futures contracts at -5 USD/barrel; the cash exercise field
is withheld. A short LO put assignment on two likewise conditionally
creates +2 named futures; no physical barrels or automatic profit.
Matching independent fictional claims pass and a claim substituting
LC-like cash for LO future exposure fails.

## Tests and gates

`python scripts/audit_crude_option_disposition.py` runs offline with
the reviewed documentary dates and fictional witness. Two outputs
byte-identical, SHA-256
`0824f7e62de524d117ff2586dea5fa40736bb61eb652f97833315d9c8a9afdf2`.
Full Ruff and 155 focused tests passed (34 new product/calendar/
disposition tests, 12 existing paper-option-expiry, 55 signed-normal
options and 54 signed crude reference tests). No errors, failures
or skips. JUnit SHA-256
`52721887e36015662db6136634031f3675860e71553817847629df8164e40b35`.
The historical generated expiry fixture and earlier campaign are
untouched.

Q073 is still partial: documented exercise styles, conditional
cash-versus-futures direction, signed-price and independently
matched generated claim logic, no real notice, actual settlement
or genuine calendar. Q061/Q062 scoped: active versus nearest actual
reference distinction only, no trade or roll. Q068 scoped and Q118
partial retain separate valuation and disposition. Q101/Q103 remain
partial: dated rule filing and retrospective event-clock source,
not authentic historical receipt or independent full market feed.
Q117 gains bounded actual active/nearest semantic distinction but
not a generally validated provider transformation catalogue.
