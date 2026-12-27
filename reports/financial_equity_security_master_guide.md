# Local financial security master and aggregate symbol-archive evidence

Audit Q009/Q010/Q015/Q016/Q017/Q020/Q110 and strict clock support in Q113. This
adds a distinct **research-only**, caller-declared security identity lane; it
does not rewrite historical ticker membership, old model results, or B13's
listing and 252-return seasoning support. No real order, fill, quote execution,
security identity verification, or commercial authorization is claimed.

## Security master input and decision logic

The fixed JSON contract is demonstrated by
[scripts/fixtures/equity_security_master.json](../scripts/fixtures/equity_security_master.json).
The security record has a stable *declared* issuer ID and separate security ID,
share class, MIC-style venue label, unchanged native symbol spelling, currency,
explicit half-open effective validity interval and a declared logical revision
key. Publication and observation are separate UTC instants; both must be
strictly earlier than the decision. A validity interval is not a listing or IPO
date. Known later revisions do not change earlier decisions; ties with conflicting
terms, overlapping symbol or same-security venue mappings, and conflicting
issuer/class/type for one security across venues withhold the identity. No
punctuation folding, ticker-based issuer inheritance, or current-symbol lookup.

The index lane selects the latest known effective membership event at the
decision, preserving future announced events separately. Conflicting claims at
one effective instant are withheld because this lane has no explicit membership
revision semantics. A reused ticker does not inherit the old security's
eligibility; the caller must provide a complete and rights-reviewed index
history. An unobserved effective membership event remains unknown. The market
state lane requires exactly one known explicit current interval labeled open;
a halt, suspension, closure, overlapping claims or absence withholds sizing.
Indicative bid/ask quotes require matching security, venue, currency, exact
prior event/publication/observation clocks and age (supplied seconds), without
bridging identity start. Neither market-state claims nor indicative prices are
proved executable. Exact symbol and UTC precision prevent arbitrary
same-clock ordering, not exchange clock calibration.

For a fully admitted illustrative long-only candidate, budget and ask must
already share the listed currency. No inferred FX, price, commissions,
liquidity, margin or fill. Let `L` be declared units per lot, `P` the indicative ask,
`F` the explicit fixed cash fee, `u` the per-unit cash fee, and `B` the quote-currency
budget. Exact rational arithmetic gives
`n = max(0, floor((B-F)/(L*(P+u))))`, `q = n*L`,
cash notional `q*P`, cash fees `F+q*u` only if n>0, and unallocated cash equal
to budget less both. Fractional lot units are permitted only as explicitly
declared; no invented market permission or execution. For an ADR, a separate
active home ordinary security must match the issuer and declared home
currency; an independently supplied exact ratio gives underlying-equivalent
shares and an explicit annual per-receipt depositary fee scenario. The latter is
separate from immediate cash fees, not an actual cash debit, dividend
adjustment, tax or holding cost prediction. No ADR parity price is inferred.
Actual corporate-action conversion between classes remains dependent on issuer
terms and explicit entitlements (see B10–B12); identity mapping alone cannot
establish a class conversion. No broker, quote feed, source download or network
path exists here.

## Narrow executed CLI witness

All 11 decisions are invented. Example command (checkout root, original
project Python environment; fresh output path):

    python -B scripts/audit_equity_security_master.py --input scripts/fixtures/equity_security_master.json --expected-input-sha256 4f5ae92ae199c34185df478a9a41c286c8d5e9d1b987d565e786c4fbd044039d --out NEW_PRIVATE_RECEIPT.json

This explicit fixture pin is the staged Windows file byte digest; use the
actual input bytes if local checkout line-ending policy differs. Two exact
same-file replays of the final implementation were 7,020 bytes SHA-256
`e144afc4e944f89ec4dfcc51ba0fb5df539c034e800824f04cbbb61ecdf25e50`.
The no-overwrite output stores potentially private security/issuer claim IDs
and exact amounts; keep authorized input and output local. Report has no live
provider or issuer authentication.

- The pre-revision decision excludes an equal-clock later lot revision:
  9 fictional units, cash fees USD1.90 and unallocated USD8.10. After the
  declared two-unit lot revision becomes known, 8 units, cash fees USD1.80,
  unallocated USD18.20, under the same budget/ask and stipulated fee schedule.
- A separate issuer/security later reuses the symbol. Before its known
  future membership takes effect, no sizing; after the effective time,
  20 fictional units and zero residual at the specified ask. A different
  class of the first issuer is separately identified and not an index member.
- The fractional fictional ADR example admits 2.5 receipts -> 6.25 units of
  the distinct home ordinary security; immediate notional USD50 and cash fees
  USD0.525 leave USD0.475, independently stipulated annual depositary fee
  scenario USD0.25. A different budget currency withholds rather than invent FX.
- Simultaneous same-symbol conflict, known halt with a quote, stale quote,
  and equal-clock identity observation all withhold. Overall four indicative
  quantities and seven omissions, not fills. Independent hand arithmetic,
  deletion of the future identity revision for prefix invariance, conflicting
  subsequently observed membership at one effective instant, and conflicting
  latest quote were checked locally. Repository-configured Ruff passed.
  No full suite or new market-model campaign was run.

## Actual local index snapshot source profile (aggregate only)

The existing source captures were read without modification from their private
local folder. The separate CLI
`scripts/audit_equity_symbol_archive.py --input LOCAL_ARCHIVE.csv --expected-input-sha256 PIN --out NEW_PRIVATE_AGGREGATE.json`
reads the exact pinned native header `date,tickers`. It counts native labels,
observed membership spells and lossiness of a hypothetical uppercase ASCII
alphanumeric-only folding rule; it never constructs security identities or
maps aliases. No individual symbols, actual market prices or source rows
were published. Both archives are attributed to one index-history source, not
independent provider truth. Whole archive spans differ, so counts are not a
vintage agreement statistic. Neither has issuer/security/class IDs, venue,
listing time, or source publication/observation time per snapshot.

| Already-held local archive | Current | Older capture |
|---|---:|---:|
| Native snapshots | 765 | 2,720 |
| First/last native labels | 1996-01-02 / 2026-12-21 | 1996-01-02 / 2026-08-18 |
| Unique symbol spellings | 1,340 | 1,209 |
| Native symbol membership spells | 1,421 | 1,262 |
| Symbol spellings with multiple membership spells | 80 | 52 |
| Ambiguous hypothetical folded alias groups | 2 (4 spellings) | 0 |
| Folded alias group co-occurring on same native snapshot | 0 | 0 |

Zero simultaneous alias collisions is a retained negative observation:
sequential punctuation variants may be corrections, different tickers or
related instruments. Neither this nor repeated membership spells identifies
ticker reuse, actual delistings or relistings. These observations must not
authorize historical issuer identity, old index availability or source rights.

Current source SHA-256:
`dad1297ea2e84debcc069486f97503399bd7f4c6a8c3eeb49374cbee840c6320`
(registered acquisition manifest);
older local source:
`36326709d46d6cd25834de5df457b16f5f96fad3a06b9beac28f7b88aa0b0d54`.
Two exact aggregate-only repeated outputs each:
1,442-byte `461dba14fd03346a52a122367758358e7bea81a4eaeeac568a22150cd3df9261`
and 1,444-byte `23dfda094e229e0f3614c5c77b56e28cbf7fca66e403815a9f8926d9c104d6f2`.
No raw output redistribution or independently verified rights.

## Remaining gates

Obtain an authorized historical issuer/security/venue and action source with
separate publication/observation timestamps, index announcements and effective
events. Establish source-specific usable rights, review actual ADR ratio/fee
terms, observed venue rules, tradability and quotation support, and join the
new identity lane with the as-of feature/replay and portfolio-target workflow.
Actual SEC source download is still blocked by the prior access refusal
and documented identifying-contact condition; no bypass, contact or new
download was attempted. See the existing
[SEC admission guide](sec_fundamentals_admission_guide.md). Multiple narrow
generated/aggregate evidence lanes are not a commercial or corrected real
market campaign.
