# Private offline executed-fill reconciliation pilot (M1281–M1288)

A neutral, explicit JSON contract for customer-owned executed fills. This is
not a broker import format, trading interface, order engine, valuation or
performance report. No network, paid service, order, market data or actual
customer data was used. Use the supplied **generated** fixture only for learning.

## Input and execution

Inspect tests/fixtures/executed_fill_ledger_synthetic.json for the complete exact
schema. Convert a permitted private export offline into this explicit contract
only after confirming the original source's meaning. Unknown fields fail closed.
Do not infer missing fills, FX, fees, timestamps or snapshots. Source authorization,
actual execution status, snapshot independence and completeness are user declarations
rather than externally authenticated facts.

Compute and independently retain the source digest before intake. For this generated
fixture the observed SHA-256 is
7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e.

    python -I scripts/intake_executed_fills.py --source tests/fixtures/executed_fill_ledger_synthetic.json --expected-source-sha256 7eaded3cf854d188dfdabd67779f43d729d0c5125afd8a5c50f587dd40a8099e

The command prints an aggregate-only private receipt; it writes nothing by default.
Optional --write-receipt PATH creates a new local file atomically without overwrite;
use only a private folder you control. --verify-receipt PATH with
--expected-receipt-sha256 PIN verifies exact receipt byte identity against independently
retained pins and full arithmetic recomputation. Verification is not proof of broker
execution, ownership or authenticity. Exit status 0 means a snapshot match (or
successful receipt verification, which can verify an authentic mismatch receipt);
2 is blocked invalid input/pin/file operation, 3 is a snapshot mismatch. Avoid
copying private financial outputs into a public repository. Use byte-preserving
redirection if desired; the explicit write option is safer across Windows shells.

## Milestones and industry/research value

| Milestone | Acceptance evidence | Value |
|---|---|---|
| M1281 | Bounded ASCII JSON, duplicate key rejection, exact declared schema and authorization, independent SHA-256 pin before parsing | Stable audit lineage and fail-closed admission |
| M1282 | Exact UTC second/microsecond timestamp, strict opening/closing boundaries, monotonic order and contiguous integer sequence | Removes ambiguous timestamp and inferred order handling |
| M1283 | Stable bounded unique execution IDs, instrument membership and single account currency | Prevents duplicate booking, unknown instruments and implicit FX |
| M1284 | Signed decimal unit quantity, strictly positive price, nonnegative currency-denominated fee, exact rational arithmetic | Avoids rounding drift and undocumented fee/sign conversions |
| M1285 | Explicit complete opening inventory and cash, replay each execution, reject transient negative cash or inventory | Transparent spot cash and unit reconciliation without unsupported leverage |
| M1286 | Independently supplied closing snapshot comparison with cash delta, inventory mismatch count and conservation witnesses | Detect missing or discrepant bookkeeping without silently repairing it |
| M1287 | Aggregate-only deterministic receipt, no execution IDs or instrument IDs, optional atomic local publication, independent source and receipt pins, exact recomputation | Private reproducible evidence with no raw data distribution |
| M1288 | Generated worked fixture, 39 tests, Ruff and two fresh CLI byte-equal repeats | Reproducible offline intake demonstration and guidance for future adapters |

## Accounting and limitations

For execution k with signed unit quantity q (positive buy, negative sell),
positive price p in single account currency per unit and nonnegative fee f in
that currency, inventory of its instrument changes by q and cash changes by
-(q*p)-f. Replay in explicit contiguous source sequence order; an equal
timestamp does not imply simultaneity. The sequence starts at one and represents
the declared ledger order, not a claim that the broker supplied a complete record.
No sorting, gap repair, rounding, conversion or synthetic offset is performed.
Decimals have at most 15 integer and 12 fractional digits, exact fractions carry
multiplication and summation, and negative zero is rejected. Currency codes are
syntax-checked uppercase three letters, not asserted ISO database membership.
No margin, leverage, borrowing, short inventory, external cash movement,
withdrawal, dividend, split, corporate action, transfer, fee in another currency,
rebate, derivative multiplier, or settlement lag is supported. No tolerance is
applied; sources with rounded statements must explicitly derive commensurate
exact ledgers or remain unsupported. Snapshot timing strictly brackets fills.
Neither initial nor closing inventory is assumed zero: list every instrument,
including unchanged positions, in both. No mark-to-market or P&L is computed.
An aggregate receipt is private financial information even without row IDs.
Privacy depends on user storage and access controls, not redaction alone.

## Actual generated repeat evidence

Three synthetic fills, two buys and one sell, two of three declared instruments
touched, one same-time following fill. Opening cash 1000 USD, buy notional 50,
sell notional 15, fees 3/10, gross executed notional 65, closing and minimum
cash 9647/10. All three inventory balances match, exact cash delta zero.
Two fresh subprocess receipts were byte-identical, 1428 bytes.
Receipt SHA-256 4078f56b3a085f52e92808e34f783136a050803c774ee93b53ce7e98feca2837.
Embedded body SHA-256 052d9b4fcbd7a6dbd5cdfd566bbcc3ae956c900a5224220aba12e5124633f1a6.
Focused tests (including local no-overwrite verification) 39 passed, Ruff passed.
This is a generated arithmetic witness only. No real executions, independently
confirmed balances, realized performance, trading readiness or commercial clearance
were demonstrated. No customer source data is part of the repository.
