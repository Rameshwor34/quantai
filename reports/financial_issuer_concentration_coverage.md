# Financial audit B20 — linked issuer concentration and mark coverage

Q194 asks for economic issuer and sector aggregation rather than
treating different securities of one borrower as independent exposure.
Q195 asks to withhold partial NAV/risk and disclose stale/unpriced
mass. This private local read-only lane builds on the independent
main's dated security-master implementation (DOT-F08) and the native
exact multicurrency fixed-basket valuation, rather than inventing
issuer identities from ticker spelling or duplicating the valuation
engine.

## Date and identity admission

The mapping file pins the exact private fixed-basket intake bytes,
the exact equity security-master bytes and the valuation instant.
Each binding of the portfolio instrument to declared venue, native
symbol and stable security ID has explicit half-open validity,
publication/observation clocks, source claim ID, revision key and
receipt identifier. Each sector claim is separately dated by declared
issuer. Both publication and observation must precede valuation;
a later revision cannot change an earlier as-of identity. Reuse the
native security-master revision and ambiguity resolver, and verify
that the admitted native security's symbol and currency match the
declared portfolio binding. Overlapping conflicting identities,
missing bindings, stale validity, unknown issuer placeholders and
native currency/symbol disagreement do not result in inferred groups.
ADRs require their currently known home ordinary security and
matching declared issuer/home currency; a symbol reused by another
security does not inherit the old position's economic issuer.
Conflicting or missing sector claims withhold sector classification
without losing a supported declared issuer identity. The original
master schema, valuation engine, FX routing and prior receipts remain
unchanged. The scope is declared listed ordinary/ADR identities;
real issuer/parent/group or borrower identity, sector classification,
and mappings for other security classes must be independently
established.

## Coverage and concentration

Recompute current per-position marked value and admitted current FX
from the same native valuation state and reconcile their sum, plus
converted cash, exactly to native complete NAV when available.
Report fresh mark support, stale last-observed reference, unobserved
mark and fresh-but-unconverted (missing FX) positions separately.
Show local amounts per currency and the exact known current base
subtotal. That subtotal is not a complete NAV. An obsolete mark
reference can be shown at its last local amount and, only when current
FX is supported, as an obsolete reference subtotal at that FX.
Neither is the position's current value, current weight, or a
valuation of the unknown mass. A completely absent mark has no
invented notional. Counts, quantities and known subtotals preserve
the missing support rather than dropping it. If either a required mark
or FX is unsupported, full NAV, full position weights and all
portfolio concentration/cap conclusions are withheld.

When full NAV is known, sum positions with the same admitted issuer
ID and independently with the same admitted sector ID, retaining
cash in the full NAV denominator. If a mapping is unresolved,
its known marked mass is reported as unmapped, never renormalized
to the known portion. A known group's exact lower bound is its
mapped current value / complete NAV; conservative upper bound adds
the entire currently unmapped mass. Also show the potential maximum
weight of an unseen issuer/sector from that unmapped mass. Exact
group shares are withheld while mapping is incomplete. For a caller-
stipulated cap, a known lower bound already greater than the cap is
a modeled definite breach; an ambiguous interval must not be called
a pass. A portfolio-wide cap status is withheld if mapping is
incomplete and no definite breach is known. The mapped plus unmapped
known values exactly partition the independently marked positions.

## Reproducible generated examples

```sh
PYTHONPATH=src python scripts/audit_issuer_concentration.py --intake scripts/fixtures/issuer_portfolio_synthetic.json --security-master scripts/fixtures/equity_security_master.json --mapping scripts/fixtures/issuer_mapping_synthetic.json --format markdown
PYTHONPATH=src python scripts/audit_issuer_concentration.py --intake scripts/fixtures/issuer_portfolio_incomplete_synthetic.json --security-master scripts/fixtures/equity_security_master.json --mapping scripts/fixtures/issuer_mapping_incomplete_synthetic.json
```

The examples reuse the main's generated security master. At the same
fictional decision, two declared share classes belong to ISSUER1
and a home ordinary and its ADR to ISSUER3. Fully valued example:
USD900.00 base NAV; same-issuer share classes total USD600.00
(2/3 of NAV), home + ADR USD200.00 (2/9 of NAV), and cash
USD100.00. The stipulated 50% issuer cap is breached by the group even
though the two class positions individually are each below the cap.
This is an illustration of concentration aggregation, not an actual
portfolio or suitability recommendation.

Removing the second class's mapping but retaining all values leaves
USD900.00 complete NAV and USD200.00 unmapped. The first issuer's known
lower weight is 4/9, upper 2/3; a 50% cap is unresolved, never a pass
based on the available-only weights. In the incomplete-mark example,
one class has an obsolete USD200.00 reference, the home security has
no observed mark, and USD600.00 is merely the known current subtotal.
Full NAV, concentration and cap status are withheld, with the stale
reference and absent mark disclosed separately. No unpriced position
is assumed worth zero and no stale price is carried into current NAV.

Final generated local receipts:
- complete synthetic: `7bf62e89a52523171096132f016dcfaff4d16facf9874f92c3df2018ce25399e`
- incomplete synthetic: `da26f9567708f158cf8d0f7cb77bfeb926043557a3c27a2e23b341f8ae116f8b`

These are exact input/source-linked local reports, not independently
verified real issuer or mark sources. No private portfolio rows were
published; only fictional fixtures and model code, tests and aggregate
witnesses are committed. Actual rights-cleared identity/parent links,
as-of marks and executable liquidity, cross-asset economic borrower
mapping, real liabilities and genuine market validation remain
external.

212 distinct focused checks passed (199 combined and 13 native
multicurrency valuation checks); all 11 new issuer/coverage checks
were rerun on the final partition/bounds guard. Both generated
complete and incomplete JSON receipts reproduced exact bytes. Tests
include conflicting native aliases, later observed revisions, reused
ticker, inconsistent ADR home issuer, ambiguous sector claims,
unknown issuer placeholder, incomplete mapping, stale and absent
marks, unavailable FX, exact source pins, local CLI and existing
private stress/snapshot/lot/FX contracts plus all six leakage files.
Ruff passed. The four new pinned fictional intake/mapping files have
explicit LF checkout policy; the existing native master and its
prior byte receipt were not modified.
