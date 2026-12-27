# Financial audit B23 — dated mandate revisions and exact predecessor decisions

Q200 asks for dated constraints and maintenance of predecessor
decisions when an investor mandate changes. B14 supports a single
dated benchmark/classification snapshot and independent main DOT-F19
a single known-and-effective mandate in its discrete frontier.
B19 supports exact modeled closing holdings, marks and settlement
across decisions. This additive fictional lane binds the native B19
opening-state and decision receipts to an append-only mandate
revision history, with an optional directly stipulated withdrawal
from prior free cash. It is not a real investor mandate, actual
account, trade or withdrawal.

## Explicit revision history and causal admission

Each complete fictional revision has a distinct stable ID, declared
effective and observation UTC clocks, source receipt identifier,
predecessor revision SHA-256 and canonical revision digest. Both
effective and observation order must increase strictly across the
forward revision chain. A late observation after effective date is
allowed; a later notice is not applied to an earlier decision.
An announced future-effective revision can be the known head but
cannot yet replace the active revision. Retroactive changes to the
effective ordering, ambiguous predecessor identities, altered
digests and silently changed instrument axes are rejected in this
bounded forward-history contract. Actual revision authentication
and more complex overlapping/corrective mandates remain external.

The policy consists of exact declared B19 minimum free cash,
gross turnover cap, objective, target cash and asset weights,
tracking penalty, and per-instrument eligibility and weight
box. Each fictional decision case must match the active dated
policy exactly. Only revisions observed strictly before decision
are known; of those, select the newest effective by decision.
The case explicitly pins both the known-head and active revision
digest, plus predecessor decision receipt; if a later tape is
inserted into an earlier known prefix the claimed head no longer
matches and the review refuses that substitution. Missing known
active mandate, prior-decision receipt or inconsistent policy is
not replaced by a default or latest current policy.

## Native model and predecessor-state preservation

The shared B19 replay transition reconstructs prior closing state
to new opening, with explicit partial settlement and a separate
optional fictional withdrawal. The first decision may not draw
from an unspecified predecessor; every later case names previous
closing-state hash, preserves previous units, currency and minor
unit scale, consumes no more than pending receivables and uses
exact explicit opening marks and prior forecast support. A
stipulated withdrawal must have positive minor units, separately
declared event and observation clocks strictly after the previous
decision and by the next one, and a source receipt. Require it
be covered by prior **free cash**, not by new sale proceeds or
an intervening settlement with unknown ordering. Opening free
cash = prior free + stated settlement − stated withdrawal;
unsettled = prior unsettled − settlement; opening modeled NAV =
prior post-cost NAV + same-unit mark drift − withdrawal.
Settlement is a reclassification, not new equity; withdrawal
reduces equity without being an assumed return or fee. No actual
funds move. Existing B19 zero-withdrawal replay uses this shared
bridge and its original report schema.

Run the native exact B19 optimizer under the admitted policy and
its prior-only marks/forecast inputs. Record the active policy,
source/effective/observation times, known-head identity and time,
changed policy keys, native exact report, withdrawal and mark
drift, and prior decision receipt. Canonical per-decision digest
does not include later unobserved revisions or the full input
file digest, so later valid revision append leaves already
computed prior decision records unchanged. If the new admitted
policy has no certified native allocation, stop, retain preceding
verified decision records, report the unresolved step and never
create later holdings on a missing closing state. No relaxation or
promise of universal feasibility.

## Generated two-decision witness

```sh
PYTHONPATH=src python scripts/audit_dated_mandate_replay.py --input scripts/fixtures/financial_dated_mandate_synthetic.json --format markdown
```

Use the existing B19 fictional model inputs. First decision sees
ORIGINAL effective and observed earlier, starts with equity
1,900 minor units, closes at 1,891. REVISED is observed only after
that decision, effective by the second decision, and tightens
free-cash floor from 1,000 to 2,500 basis points and gross turnover
cap from 9,000 to 3,000 bp. Second opening uses explicit partial
settlement of 300, separately stipulated withdrawal of 100,
and the same-unit mark drift +75. Opening equity 1,866 =
1,891+75−100. The native revised optimizer holds feasible
positions in this fixture, closing equity 1,866. No actual
cash or securities moved.

Generated decision receipts:
- first `3280faefb7c3464bb2f375b8f44571fc90c5947915e2f7580fbbe83c224b9f70`
- second `e3af6f0b6cf965f6c7fae8ecab01e3ac142dd52e565c45609d10c28ae97e60e3`
- full local report `6bacbea923eac9c30a50715e02b2923bb2159aba629530668804c339c31c9f0c`

175 distinct focused regression checks passed across the new dated
mandate replay, B19 integer-lot ledger, B22 tax scenarios, B20 issuer
concentration, B21 financing and the six leakage files. Local JSON
reports repeated exact bytes and both CLI formats passed. The original
B19 zero-withdrawal replay reproduced its exact canonical receipt
`4436c4c369d45b4e2c064a7f4b3a254aaa1519c1f44c4a4ce754da4e5c7dc5e9`.
Scoped Ruff passed.

The independently advanced main also includes [dated hypothetical
mandate target transitions](financial_dated_mandate_guide.md). That
retrospective schedule-support review withholds an effective but not
available version and compares contiguous hypothetical target weights.
B23 instead reconstructs the explicitly declared **known-at-decision**
prefix and checks exact opening holdings/cash against the previous
modeled decision. A later arriving revision does not change that earlier
receipt or establish actual legal compliance. Both perspectives are
separate, complementary research contracts.

Actual investor risk preferences, governed and authenticated
mandate revisions, real cash withdrawals and settlement,
independent marks and actual decisions, confidence limits and
market validation are outside this fictional replay. No real
execution, account or financial advice.
