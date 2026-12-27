# Financial audit B10 — mixed-consideration equity actions and untradeable exits

Q011 and Q002. Extends the existing local generated
[corporate-action entitlement review](paper_action_entitlement_guide.md)
rather than replacing its legacy split/dividend/fraction machinery.
The original fixture/receipt v1 remains unchanged. New opt-in v2 is
a fictional post-trade accounting witness only, not market action
reconstruction, proof of entitlement or settled broker positions.

## As-of entitlement and settlement logic

The exact v2 fixture declares any previously absent generated successor
symbols with zero opening units separately from the existing independently
rederived fixed-fill opening witness. All events keep the original
observation and economic clocks. The new conversion notice supplies:

- explicit source symbol and exchanged whole units, reason merger/tender/
  delisting final distribution, announcement, effective and scheduled
  settlement dates;
- exact rational successor-share ratio, distinct declared successor
  symbol (or zero ratio and no successor for all-cash consideration),
  and explicit cash cents per exchanged unit.

At effective time after observation, exchanged source units leave the
conditional holding, with remaining partial tender units preserved.
Exact whole/fractional successor rights and cash consideration are
separate pending entitlements. No successor units or proceeds become
settled cash/units before a separately supplied settlement event is
observed. That event must match whole units, cash consideration and
fractional entitlement, with explicit cash-in-lieu amount (never an
inferred price). One complete settlement per conversion is supported;
partial, mismatched, early, conflicting or duplicate payment claims
are blocked or idempotent as appropriate. Simultaneous operations
touching either source or successor are withheld, not sorted into
a fictitious ownership history. Other actions touching an unresolved
reorganization are withheld.

An unknown delisting exit explicitly records the previously held units
as untradeable with **unknown recovery**, not a last-price sale or
zero return. The conditional full ledger is withheld until a distinct
later observed effective final-distribution notice resolves the
unknown and separate settlement matches. A stated zero final
distribution may be observed, but it is not inferred from missing
data. Successful final distribution leaves the old security
untradeable with zero remaining units. No automatic liquidation,
valuation, market fill or successor exchange inferred.

## Generated example and verification

Opening 49,031 cents and five ALPHA / ten BETA units from the
existing generated fee-source witness; SUCCESSOR is explicitly zero
at opening. ALPHA's fictional 1:2 mixed merger exchanges five units,
retaining a pending 2 whole + 1/2 successor entitlement and 50 cents
cash consideration. Later matching complete settlement delivers two
successor units, 50 cents cash and explicit 7 cents cash-in-lieu.
Conditional final cash 49,088 cents, no ALPHA, ten BETA and two
SUCCESSOR units. Before settlement the full conditional ledger is
withheld. NAV remains unknown, because no post-action marks are
supplied. Separate tests cover partial tender, previously untradeable
unknown exit later explicitly settled at zero, conflicts and
same-time source/successor ambiguity; no actual sale.

Run the existing local action CLI with the synthetic v2 fixture:

    python scripts/audit_paper_action_entitlement.py run --fixture scripts/fixtures/paper_action_conversion.json --expected-fixture-sha256 f3a5e8c1547860f0aafb2a0fd59ac36f25165b178398d9a0f25ffac9577fb70e --fee-source scripts/fixtures/paper_tiered_fee_parity.json --expected-fee-source-sha256 54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51 --out NEW_PRIVATE_RECEIPT.json

Two fresh independent equal receipts, 5,294 bytes, SHA-256
7b778114e2cf3e06d6095e2aecfceffb7e3537471ab895450f6b938b4779e2eb.
Prior v1 independently reconstructed at the original Git baseline and
current code: identical file SHA-256
61645eff91a957dc63e7de7dc6d468d74443d6d9ea15175fe8a5d40da0f38323.
Fifty-five focused tests passed including action entitlement, dividend
distribution, paper settlement and downstream valuation.

## Remaining real evidence and scope

The earlier actual laptop discrepancy and coverage investigations
did not provide independent issuer action notices, successor/security
IDs, consideration, tradability, and settlement receipts. All actual
flagged events and historical delisting outcomes remain unresolved.
This generated profile is one currency (integer USD cents and whole
shares plus fractional consideration), excludes actual tax/cost basis
calculation, multi-leg/partial settlements, venue liquidity, rights
subscriptions and separately valued warrants. No real data or
historical returns are changed, and no orders or actual market
actions are supported. Q002 now has conditional generated accounting,
not reconstructed real delisting returns. Q011 has tested bounded
mixed consideration and settlement logic, not independently
verified actual corporate actions.
