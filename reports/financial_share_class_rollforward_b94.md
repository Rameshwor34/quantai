# B94 — Q010: actual share-class conversion, treasury and economic/voting equivalence

Q010 in the original financial-validity audit (PDF page 8) asks for separate security
identities and conversion ratios because share classes have distinct voting and economic
rights. Existing local security master demonstrates distinct classes in generated data;
this addendum independently reconciles actual documented aggregate issuer class balances
and conversion events, without modifying any prior return studies or inferring market prices.

## Actual issuer disclosures and basis changes

Berkshire Hathaway, public SEC registrant CIK 0001067983, lists separate BRK.A and BRK.B
common share classes on the NYSE. The [2024 annual filing, Note 22 rendered XBRL disclosure](https://www.sec.gov/Archives/edgar/data/1067983/000095017025025210/R32.htm)
([filing index](https://www.sec.gov/Archives/edgar/data/1067983/000095017025025210/0000950170-25-025210-index.htm))
and [2025 annual filing, Note 22 rendered XBRL disclosure](https://www.sec.gov/Archives/edgar/data/1067983/000119312526083899/R32.htm)
([filing index](https://www.sec.gov/Archives/edgar/data/1067983/000119312526083899/0001193125-26-083899-index.htm))
contain issued, treasury and outstanding class balances and actual aggregate annual conversions.
Their source filing dates are 2025-02-24 and 2026-03-02 respectively. The exact native
acceptance labels are 06:03:00 and 06:02:28 on those respective dates, not verified
participant receipt times. This is a current documentary read of public SEC disclosures,
not retrieval of the data as received on a historical trading day, nor a full XBRL instance
ingestion or data feed.

The issuer's [1998 annual accounts](https://www.berkshirehathaway.com/1998ar/statements.html)
documented the old Class A→30 Class B conversion and one-two-hundredth B voting ratio.
Its [January 20, 2010 split notice](https://berkshirehathaway.com/news/jan2010.pdf)
and [2009 financial statements filed in 2010](https://www.sec.gov/Archives/edgar/data/1067983/000119312510044776/dex991.htm)
document the subsequent 50-for-1 Class B split effective January 21, 2010. The issuer
explicitly presents older B data on a split-adjusted basis in the later disclosure;
do not apply the post-split conversion to pre-split raw counts or double-adjust
already restated amounts. The 2024/2025 disclosures now specify one Class A share
can convert to 1,500 Class B shares, not the reverse. B economic distribution rights
are 1/1,500 of A, but B voting entitlement is 1/10,000 of A for the general combined-class
voting basis described by the issuer. Accordingly one A converted into the corresponding
B quantity preserves its economic unit and changes the modeled combined-class vote
from 1 to 0.15. Before the split the conversion-generated votes 30/200 were likewise
0.15; the split itself preserved the relationship. This is a documentary description
and exact entitlement arithmetic, not a conclusion about every special class vote,
meeting, shareholder, current legal right or market-price relationship.

## Exact retrospective reconciliation — two overlapping disclosure vintages

The local private documentary input consists of normalized exact share counts from the
two official note tables, not the source's raw documents. 5,628 bytes, SHA-256
`108a0ba629be335c824f079141d92172db56fafff351a83620e6c155bda24998`.
FY2024 source covers calendar-year 2022–24 movements; FY2025 source covers 2023–25.
Both share class identities and explicit post-2010 unit basis are bound. No raw table,
licensed security identifiers, company prices or private holder records are published.

For both classes check issued less treasury = outstanding at every snapshot. A converted
share removes one issued/outstanding A, creates the exact stipulated quantity of B,
leaves treasury unchanged and changes no normalized economic rights. Independently
model treasury shares acquired and reissued (which change outstanding, not issued).
Require all six reported closing cells exactly; no unexplained balancing plugs,
inferred cash/P&L or intrayear sequencing. Require contiguous ended calendar years,
matching unit basis and source record dates, one-way ratio and exact split-rights
conservation. Distinguish each source vintage. Disagreement among overlapping
individually reconciled vintages is reported, never silently resolved or substituted.
Report whole-share display checks against exact rational A-equivalents (within half a
unit); a rounded display is not the exact fractional denominator.

Actual result: all six vintage-year rows, spanning four distinct calendar years
2022–25, reconcile exactly. All 18 overlapping snapshot cells and 12 overlapping
movement cells agree across the FY2024 and FY2025 statements; 3 shared snapshots and
2 shared periods, no conflicts. The independently executed integer-basis arithmetic
checks every actual vintage-year flow, balance, economic and voting output. Derived
four-year total: **73,726 A shares converted into 110,589,000 B**, economic A-equivalent
change from conversion alone **zero**, combined-class vote-equivalent change from
conversion alone **−62,667.1**. This is not total voting change because treasury
movements separately affect outstanding shares and votes.

The 2025 disclosure reports 31,727 A conversions yielding 47,590,500 B and no treasury
movement in that year's table. Exact economic A-equivalents at both 2024 and 2025
year ends are 1,438,223.426, consistent with the rounded 1,438,223 disclosed at both dates.
The corresponding combined-class vote-equivalents decline from 681,161.2139 to
654,193.2639, a drop of 26,967.95 due to conversions. Hence a company-level total
raw share count would give the wrong economic interpretation; economic equivalents
and voting power are separately denominated. These numbers are derived historical
issuer-wide rights counts, not votes actually cast, prices, position returns or holder
entitlements. Actual documentary result SHA-256
`f1d2c5301bccb36720cbad1e4096b5c4e70c42f92610106c6eeecf8266bca448`.

## Reproduce private or anonymous fictional audit

```sh
python scripts/audit_share_class_rollforward.py --input <local-fact-json> --expected-input-sha256 <sha256>
```

The included synthetic fixture has ephemeral class identities, a 2-for-1 conversion
and different economic/voting rights. No actual data are embedded. New CLI uses
bounded local nonsymlink strict JSON and input digest check.
**22/22 distinct focused tests passed**, zero errors/failures/skips, 1.600 seconds.
Covers exact economic/vote decomposition, treasury acquisition/reissue, incorrect ratios,
unreconciled closing or rounding, pre-effective unit basis, invalid or duplicate identities,
conflicting individually valid vintage snapshots or movement cells, and isolated pinned CLI.
JUnit SHA-256 `78051e7aae6c59fd45ed4d1e28fd9ff5e766a6eab5e70017c970164320a71450`.
Full repository Ruff clean. Q010 retains its scoped verification status; actual holder-level
conversion record, historical source reception, all global share classes and authorized
market/campaign integration remain open. No public historical artifact changes.
