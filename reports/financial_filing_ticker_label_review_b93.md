# B93 — Q009: actual ticker reuse and EDGAR filing-label chronology

The exact audit item Q009 (PDF page 8) calls for dated CIK/ISIN/FIGI identity mappings
where rights permit and preserving ambiguity instead of using a ticker string as identity.
Existing security master uses caller-declared stable IDs, venue and strict intervals; the
local old archive did not establish independently verified issuer identities. This new
retrospective documentary preflight is distinct from its pricing and allocation lane.
No historical active-interval, quote, class-conversion, source rights or trading
authorization is implied.

## Actual public documentary verification

Two unrelated instruments used the exact string META at different times:

- Listed Funds Trust, SEC registrant CIK **0001683471**, Roundhill Ball Metaverse ETF,
  EDGAR series **S000072321** and class/contract **C000228445**, principal US listing venue
  NYSE Arca. Both series and contract are unchanged in the four referenced EDGAR filing
  index headers. The [June 2021 statement](https://www.sec.gov/Archives/edgar/data/1683471/000089418921004119/ck0001683471-20201231.htm)
  documents the original symbol/venue; the [January 14, 2022 supplement](https://www.sec.gov/Archives/edgar/data/1683471/000089418922000256/meta497etickerchange.htm)
  describes META→METV effective at January 31 opening. The later
  [shareholder report subsequent-events note](https://www.sec.gov/Archives/edgar/data/1683471/000139834422012374/fp0076191_ncsra.htm)
  and [current sponsor page](https://www.roundhillinvestments.com/etf/metv/) corroborate
  that effective date; the sponsor page is a retrospective capture, not an as-issued 2022 receipt.
- Meta Platforms, SEC registrant CIK **0001326801**, listed Class A common stock,
  Nasdaq. The [October 28, 2021 8-K](https://www.sec.gov/Archives/edgar/data/1326801/000132680121000071/fb-20211028.htm)
  announced its new company name and contemplated FB→MVRS on December 1; the
  [2021 10-K](https://www.sec.gov/Archives/edgar/data/1326801/000132680122000018/fb-20211231.htm)
  filed in February 2022 still reported FB and a different plan (META in the first
  half of 2022). No actual MVRS listing is admitted. The
  [May 31 8-K and exhibit](https://www.sec.gov/Archives/edgar/data/1326801/000132680122000070/may312022-exhibit991.htm)
  explicitly scheduled the Class A symbol change for June 9, and the
  [NASDAQ June 3 market notice](https://www.nasdaqtrader.com/TraderNews.aspx?id=ECA2022-125)
  corroborates the scheduled effective date. The issuer indicated that the existing
  identifier and Class A listing were unchanged; no actual licensed identifier is
  reproduced. The later [2022 10-K](https://www.sec.gov/Archives/edgar/data/1326801/000132680123000013/meta-20221231.htm)
  confirms FB→META actually occurred on June 9 and distinguishes unlisted Class B
  common stock. This supports a symbol change, not a share-class exchange or
  assumption that all securities of a registrant are identical.

The exact seven public documentary filing-label witnesses (source acceptance times
shown as displayed by EDGAR, no timezone or reception conversion):

| Identity | Report period end | Filed | Accepted label | Symbol label | Filing |
|---|---|---|---|---|---|
| Fund class | 2021-06-30 | 2021-08-26 | 2021-08-26 15:59:26 | META | [NPORT-P](https://www.sec.gov/Archives/edgar/data/1683471/000114554921050847/0001145549-21-050847-index.htm) |
| Fund class | 2021-09-30 | 2021-11-29 | 2021-11-29 15:15:07 | META | [NPORT-P](https://www.sec.gov/Archives/edgar/data/1683471/000114554921072703/0001145549-21-072703-index.html) |
| Fund class | 2021-12-31 | 2022-02-28 | 2022-02-28 15:48:55 | METV | [NPORT-P](https://www.sec.gov/Archives/edgar/data/1683471/000114554922013117/0001145549-22-013117-index.htm) |
| Fund class | 2022-03-31 | 2022-05-27 | 2022-05-27 13:02:23 | METV | [NPORT-P](https://www.sec.gov/Archives/edgar/data/1683471/000114554922034306/0001145549-22-034306-index.htm) |
| Meta Class A | 2021-12-31 | 2022-02-03 | 2022-02-02 21:11:04 | FB | [10-K index](https://www.sec.gov/Archives/edgar/data/1326801/000132680122000018/0001326801-22-000018-index.htm) and issuer cover |
| Meta Class A | 2022-05-31 | 2022-05-31 | 2022-05-31 16:18:52 | FB | [8-K index](https://www.sec.gov/Archives/edgar/data/1326801/000132680122000070/0001326801-22-000070-index.htm) and [issuer cover](https://www.sec.gov/Archives/edgar/data/1326801/000132680122000070/fb-20220531.htm) |
| Meta Class A | 2022-12-31 | 2023-02-02 | 2023-02-01 20:26:31 | META | [10-K index](https://www.sec.gov/Archives/edgar/data/1326801/000132680123000013/0001326801-23-000013-index.htm) and issuer cover |

The fund's 2021-12-31 report period is **31 calendar days before** its documented
ticker change and **59 days before** the filing; the filing (now labeled METV)
is 28 days after the change. Joining the filing-index ticker to the report period
would therefore label the older observation with a later symbol. This is a concrete
documentary example of retrospective label leakage, not a hypothetical claim about
the accuracy of every SEC record. Also the two Meta annual reports have a filing
date one calendar day after the source's acceptance-date label. Neither filing date
nor acceptance date alone certifies historical observation by a market participant.

We read the specific public SEC document and filing index pages via web research,
not the API or a native licensed security history. Some ancillary index pages did
not open; no bypass; only the actual supporting pages are relied on. All facts are
isolated documentary fields, not uploaded source datasets or third-party text.
No ISIN/FIGI/CUSIP data feed or broad source-rights approval. No actual contemporaneous
lookup receipt; the current review is recorded 2026-12-28.

## Narrow documentary pre-admission utility and verification

New `filing_ticker_label_review` separates CIK and EDGAR series/contract from explicitly
declared equity share class and principal listing context. It refuses a duplicate
documentary identity, malformed identifiers, inappropriate label basis, duplicate
accession-and-identity records, impossible dates, ambiguous confirmed date transitions
and unrecognized scopes. Exact ticker spelling is preserved, including punctuation.
Same ticker across documentary identities is flagged (not proof of overlapping trading
intervals); a fund's trust CIK is not its share-class identity. Filing period, filing
date, raw acceptance clock and current source recording time remain separate. Exclude
later-recorded evidence. Announcements are listed separately, exact match to retrospective
confirmed transition noted, never promoted to actual effective membership. Same-day
transition boundaries with date-only evidence are withheld, not assigned an intraday order.
The utility emits warnings on an explicitly documented changed label across a report-to-filing
gap and does not fill any absent listing history or produce admissible point-in-time mappings.

Seven transcribed isolated filing labels and five announcement/confirmation source facts
in a bounded local private record were pinned, 5,615 bytes SHA-256
`29590f9d9b7ed77d9bb9f29240be163d93f23689aefaa8fbbd978e06c99528d6` (not a raw provider file).
Actual execution returns two documented confirmed transitions, three plans of which only
two have a matching confirmation, the one META reused label across the two identities,
the one concrete post-period label warning and two filing/acceptance calendar-day
differences. Independently reconciled label groups and date differences. Actual documentary
diagnostic stdout SHA-256 `ccf659c3b020160cb0e139d42d7054e3967e53b4d3ee5f6a167d2807529cfb1f`.
Public sample is anonymous fictional data only.

```sh
python scripts/audit_filing_ticker_labels.py --input <bounded-local-fact-file> --expected-input-sha256 <sha256>
```

**27/27 distinct focused local cases passed**, elapsed 1.539s, no failures/errors/skips,
JUnit SHA-256 `2220e5e61419d99b5814e93e06bf188901ac834932243a05684364b77173344e`.
Tests include exact matching plans, unconfirmed plan, late-recorded evidence, same-day
boundaries, reuse and class distinction, acceptance-date differences, malformed identifiers,
claimed future confirmation, ordering invariance and isolated source CLI pin. Full Ruff clean.

Q009 remains partial: independent date-complete security mapping, rights-reviewed identifier
coverage and historical source reception are still required. This is meaningful documented
identity evidence, not a commercial security master. No prior public data artifacts changed.
