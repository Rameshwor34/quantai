# Financial audit B-statement1 — private broker-neutral statement bridge

This advances the practical account/settlement path for Q243–Q247,
Q252, Q254 and Q258, **without actual account data or access**. It complements
the existing [private executed-fill intake](executed_fill_intake.md), which
replays fills-and-fees assuming immediate cash/unit movement; the native
[generated statement windows](paper_statement_windows_guide.md),
[statement revision](paper_statement_revision_guide.md),
[observed settlement](paper_settlement_boundary_guide.md),
[settlement reversal/rebook](paper_settlement_revisions_guide.md), and
[B1 dated NAV returns](financial_validity_milestone_b1.md) are not modified.
The new path is a private normalized four-document join, not a broker
connector, statement downloader, order simulator, source truth proof,
actual buying power calculator, account valuation, advice or return engine.

## Minimal broker-neutral local input contract

The CLI accepts one local manifest and four separately retained local source
files, each bound by the manifest to its exact SHA-256 and distinct declared
source identity. All share the declared account pseudonym, single currency,
minor-unit precision, instrument/atomic precision, period and review cutoff.
The manifest itself is independently pinned. These checks bind *provided*
normalized bytes and roles; they do not establish source independence,
original broker identity or completeness. In `caller_declared_local_research`
mode the caller must also supply a separate rights-review SHA-256 commitment.
The committed examples use `generated_fixture` exclusively. A rights pin is
not permission; actual underlying records and access/retention/redistribution
terms must be independently approved. All files are local explicit regular
files, bounded strict JSON, with no duplicate keys or unknown fields. No API,
account credentials, network connections, actual payments or trading.

- **Opening snapshot** independently supplies all settled cash, every declared
  instrument balance and reserved cash/units, explicitly including zeros.
  It enumerates pending trade obligations carried into the period with exact
  trade identity, side, quantity, principal, fee, trade/due UTC clocks.
- **Execution export** separately supplies only executed spot fills (not
  orders), exact quantity, price, gross principal, fee and each trade's explicit
  contract due clock. Three prices/quantities are not enough to infer actual
  corporate actions or omitted trades. Integer atomic quantity divided by
  declared instrument power-of-ten scale times integer price in account minor
  units per major instrument unit must equal independently supplied integral
  gross minor units exactly; no silent fractional monetary rounding.
- **Activity/settlement export** supplies independent observed settlement cash
  AND units, nontrade deposits/withdrawals, cash income/interest/other fee,
  reservation changes, exact settlement reversal/rebook and postsettlement
  fee revision claims. Every amount is integer account minor units or
  instrument atomic units, with separate signs and exact cross-reference.
- **Closing snapshot** independently supplies the same complete balance fields
  and the set of outstanding trade obligations. The tool compares the
  reconstructed and declared closing values and each pending trade's terms;
  it does not overwrite the closing source or auto-correct accounting.

Every role declares complete or partial coverage, its capture clock no later
than review, and either exact opening/closing as-of or full period bounds.
Each export has contiguous sequence, source-event chronology and individual
observation clocks (no source event observed after capture). Equal source
clock across the two export streams has no supplied global sequence, so
the bridge withholds ambiguous events and the complete review rather than
choosing a convenient processing order. Snapshots' capture need not be an
original historical publication clock, and neither byte pins nor
complete-declared coverage prove original broker statements or authorized data.
No leverage, borrowed stock, margin, derivatives, multi-currency conversion,
tax lots, corporate-action derivation, or actual settlement calendar is
inferred. Single-denomination scope permits fractional instrument atomic units
when principal is exactly stated in integral account minor units.

## Accounting identities: claims, settled balances, restrictions

For each admitted fill buy (+units) or sell (-units), compute signed economic
cash obligation `-signed_principal - original_fee` and signed atomic units.
The trade establishes a pending contract, not a cash transfer. Gross
cash payables and receivables, pending receive/deliver units and settled
balances therefore remain independently visible. At the declared cutoff:

    economic_cash = settled_cash - pending_payable + pending_receivable
    economic_units_i = settled_units_i + pending_receive_i - pending_deliver_i
    conditional_uncommitted_cash = settled_cash - pending_payable - declared_nonoverlap_reserved_cash
    conditional_uncommitted_units_i = settled_units_i - pending_deliver_i - reserved_units_i

The conditional quantities deliberately exclude unsettled receivables
and pending buys from available balances. They depend on the source
declaration that reserves do not overlap trade obligations. No inferred
release upon fills, no proof of nonoverlap, actual reservation status,
enforceable restriction or actual buying power; negative conditional
amounts are an assigned funding warning and not concealed. Negative
settled cash/inventory or negative long-only economic inventory is
unsupported. Cash cannot fund other assets or external accounts.

Observed settlement must exactly match a known open trade's expected signed
cash AND units with strictly later source event than trade. Only then
change settled balances and remove pending obligation. Explicit due clock
is descriptive; classify early/on/late, warn on outstanding after declared
due. Due does not automatically settle, count as cash, or imply market
rules/T+1. An exact later observed full inverse of the original matched
settlement restores its pending obligation, not its economic trade reversal;
an exact rebook must follow that reversal in both source and observation
clock. Other partial/bust/correction protocols are not inferred.

Postsettlement fee adjustment must be separately provided, reference an
explicitly matched settlement, occur strictly later in both clocks, and
equal prior fee minus revised fee (both nonnegative); update the
original economic fee via that explicit adjustment only, keeping the
original fill amount unchanged. An already fee-adjusted settlement's
reversal is deliberately unsupported rather than silently relabeling
the correction. An unknown correction type withholds complete reconciliation.
External deposit/withdrawal flows and explicit nontrade cash income or
expenses (including stated cash interest) remain separately aggregated;
they are not a NAV return, inferred accrual, tax result, dividend
entitlement or realized trading P&L. The economic cash bridge and instrument
quantity bridge reconcile every admitted known row, including cash effects
of exact corrections:

    ending_economic_cash =
      opening_economic_cash + new_buy/sell_obligations_net_of_original_fee
      + external_cash_net + other_explicit_cash_income_expense_net
      + explicit_fee_adjustment_net

Settlements and their matched reversals simply move amounts between pending
and settled; they do not themselves alter economic cash or units. An
infeasible or mismatched event stays in the private exception queue, not
treated as a valid movement or corrected by assumption. The report includes
an admitted-arithmetic diagnostic but withholds complete reconciliation
when source coverage is partial, cross-source ambiguity exists, an event
cannot be reconciled or closing fields differ. All exception rows have
a stable category, responsible *role* (not an external contact), severity,
hashed reference, and signed differences when known. Hashes are not
anonymization or approval to share. An overdue but correctly disclosed
pending obligation can coexist with matching statement arithmetic; it
is a warning, not a settlement or funding clearance.

## Actual generated end-to-end example

Generated fictional USD cents, unleveraged ALPHA and fractional BETA.
Opening settled 100,000 cents, ALPHA10, BETA10 atomic units (1 major unit),
reserved cash500, reserved ALPHA2, and carried sale ALPHA2 with
gross2,400/fee20 due during window. Opening economic cash102,380.

The independent activity export settles the carried sale +2,380/-2 units,
deposit +5,000, explicitly releases prior cash and ALPHA reserve, settles
new ALPHA buy3 gross3,000/fee30, ALPHA sell1 gross1,100/fee10; later
reverses the matched buy's settlement +3,030/-3 and rebooks -3,030/+3.
A separate sell fee revision from10 to12 debits2. Separately supplied cash
income100, withdrawal1,200 and cash interest10 are explicit movements.
A new buy BETA5 atomic units (0.5 major) at2,000 cents/major has
gross1,000/fee10 due later, so remains payable1,010 and pending receive5;
closing reserve cash700 and ALPHA1 are explicit new claims.

Independent hand arithmetic:

| Closing metric | Exact result |
|---|---:|
| Settled cash | 100000+2380+5000-3030+1090+3030-3030-2+100-1200+10 = 104348 cents |
| Gross outstanding payable | 1010 cents |
| Gross outstanding receivable | 0 |
| Reserved cash | 700 cents |
| Economic cash | 104348-1010 = 103338 cents |
| Conditional uncommitted cash | 104348-1010-700 = 102638 cents |
| ALPHA | settled10, reserved1, no pending; conditional uncommitted9 |
| BETA | settled10 atomic, pending receive5; economic15 atomic, only settled10 conditional uncommitted |

Independent economic cash bridge: 102380 -3030 +1090 -1010 +5000
-1200 +100 +10 -2 = 103338 cents. New execution original gross buys
4,000, sell gross1,100, original fees50; separate later fee delta2.
The exact settlement reversal/rebook cancels in both cash and units.

A separate generated adverse recapture (not the committed matching
fixture) changed closing cash +23 cents, added a BETA reserve of1 atomic
unit, omitted pending BETA obligation, changed the supplied fee revision
debit from -2 to -3, and declared the activity export partial. Actual CLI
returned exit3 with five assigned blocking issues: fee revision mismatch,
closing cash discrepancy -21 cents (wrong adjustment withheld), closing
reserved units discrepancy -1 atomic, missing declared pending obligation,
and partial activity coverage. Complete conditional reconciliation was
null. No invented missing fee or transfer, no snapshot repair and no
actual source used.

## Reproduce private local fixture

From repository root using existing environment and a new private output,
source files are separate and independently pinned by the generated manifest.

```powershell
$d = "scripts/fixtures/statement_bridge"
python -I -B scripts/reconcile_account_statement.py --manifest "$d/manifest.synthetic.json" --expected-manifest-sha256 a24efd87de582aa6e90ea1d0f8cdae9da3df606b1ff8fe620347b929233daaf6 --opening "$d/opening.synthetic.json" --closing "$d/closing.synthetic.json" --fills "$d/fills.synthetic.json" --activity "$d/activity.synthetic.json" --out NEW_PRIVATE_STATEMENT_REPORT.json
```

Exit0 means matched *declared* complete sources without a blocking
exception; warnings remain visible. Exit3 is valid discrepant/partial
report written but complete amount withheld; exit2 is invalid,
unavailable or unsupported input/pin/file operation. No overwrite;
retained hash and exact report byte identity matter, not success code alone.
For a permitted user-owned local normalized export, create fresh separate
files, independently compute their exact pins, manifest and rights-review
commitment. Do not commit real account material or reports; do not send
them to third parties. This is not a broker's native export schema. Obtain
independent financial-domain interpretation of original amounts and
permission before conversion; unsupported transformations may not be
papered over with balancing entries.

Two independent actual fictional CLI receipts matched 7,362 bytes
SHA-256 `41c78cf96cf1e727f286b9470d8775a7645aa20feec09eef8db27efd2995de8f`.
Adverse local CLI receipt 7,441 bytes SHA-256
`cce4810d1a2f67845a7e7fa06080135e975eb9fe54cda2b9b6ddd31c124994e8`.
Manifest hash `a24efd87de582aa6e90ea1d0f8cdae9da3df606b1ff8fe620347b929233daaf6`.
Ruff passed. Independent hand arithmetic verified settled/economic
cash and inventory, pending and reserves, separate cash/fee components,
full reversal/rebook and assigned discrepancy amounts. Isolated adverse
controls rejected a changed source pin, withheld ambiguous cross-stream
same-clock events and unsupported correction, and preserved an overdue
pending liability without automatic settlement. No new project-wide test
batch or test file, no actual accounts, source data, spend or market action.

## Honest audit register

- Q241 remains **blocked external evidence**: independently authorized real
  statements, executions and activity exports plus human validation not present.
- Q243 partial: separate opening and closing source evidence identities/pins
  with explicit complete balance/pending/reservation axes, not independently
  authenticated actual balances.
- Q244 partial: settled, pending gross, reserved and conditional uncommitted
  bookkeeping; actual availability/broker reservation overlap unresolved.
- Q245 partial: explicit due/observed cash-unit legs, overdue status and
  no implicit settlement; actual venue calendars, jurisdictional rules and
  contractual terms not supplied.
- Q246 partial: separate normalized four-file reconciliation and actionable
  discrepancy receipt; no customer statements or actual independent audit.
- Q247 partial: explicit linked postsettlement fee adjustment, full
  settlement reversal/rebook; no native broker adjustment scheme nor all
  partial and complex corporate-action corrections.
- Q249 related timing only, state unchanged: the single-currency
  evidence lane has no FX conversion, translation/hedge or actual cross-currency
  settlement. Existing generated FX cash legs remain independent.
- Q250 related cash receipts only, state unchanged; no inferred
  dividend entitlement/record date/withholding or payable date proof.
- Q252 partial: unique source identities, settlement correction provenance,
  exact per-instrument and per-obligation closing comparison; no actual
  independent export or complete real trade bust protocol.
- Q253 related incomplete source evidence withholding, state unchanged;
  no global cross-account order uniqueness or actual status.
- Q254 partial: conditional uncommitted balances with payable/reserve
  restriction and explicit withdrawal; no actual payout constraint, overdraft,
  transfer authorization or account permission.
- Q258 partial: private exception queue with owner role, severity and
  signed diagnostic; no actual assigned reviewer, remediation or SLA.
- Q242, Q248, Q251, Q255–Q257, Q259, Q260 unchanged; legal, independent
  account/customer validation, venue readiness and real-source authorization
  remain external boundaries. No empirical or industry closure inferred.
