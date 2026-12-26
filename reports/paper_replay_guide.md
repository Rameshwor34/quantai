# QuantAI paper replay: offline synthetic demonstration

**Scope:** No network, broker, credentials, real orders, market-data authentication,
actual fill-quality estimate, or investment recommendation. The included fixture is
entirely fabricated. A user-created fixture is not itself authenticated by the
replayer. The replay code treats supplied quotes, capacities, clocks and policy as
hypotheses. It does not turn the historical execution/capacity engine into a live
broker. The existing public API remains read-only and unchanged.

## Why a separate subsystem?

The existing batch dollar-weight simulator estimates next-bar filled notional
and expires residuals. The offline paper simulator instead carries discrete
limit orders, reserves cash/inventory, and records later partial fills and
terminal states. No live adapter or market interface is present.

| Milestone | Implementation | Research/industry value |
|---|---|---|
| M1057 | Exact bounded UTC, prices, lots, IDs, instrument tick/currency, fixture schema | Deterministic input admission and safe parsing |
| M1058 | Open/partial/filled/cancelled/expired/rejected and command identity | Explicit terminal states and duplicate-command protection |
| M1059 | Integer principal, fee, cash, inventory and reservations | Transparent cash-funded accounting, no leverage/short selling |
| M1060 | Strictly later quote event, observation clock, FIFO partial fills, finite capacity and marketable limit | Avoids assuming stale/ineligible fills or retrospective price access |
| M1061 | Notional, position, reservation, submission/freshness/mark limits and cancel-only halt | Deterministic bounded research policy |
| M1062 | Canonical bounded hash-chained local journal, cooperative writer lock and prefix recovery | Detects torn/tampered or wrong-fixture input, never silently repairs it |
| M1063 | Exact full deterministic replay and independently pinned receipt check | Reproduction and aggregate accounting evidence |
| M1064 | Offline fixture-only adapter seam; other modes rejected | Separates event source from paper simulation without brokerage connectivity |
| M1065 | Explicit init, advance, finalize, run, verify CLI, fresh output only | Inspectable restart and replay without account creation |
| M1066 | Bounded aggregate trajectory/receipt and known exact integer and fixture evidence | Safe inputs for a synthetic educational dashboard |

## Contract and assumptions

* USD cents per lot, integer lots; lot units metadata and tick size per lot
  are explicit (single currency only). Initial cash and policy bounds are
  finite integers; quote capacity/lots max 100,000, price max 1,000,000 cents per
  lot, at most 10,000 events and 32 instruments. The arithmetic envelope and a
  runtime receipt check keep all exported integers within exact browser range.
* New observations have strictly increasing canonical UTC-second clocks.
  Per-instrument market event times also increase, are never in the future
  relative to observation time, and must be strictly later than submit time
  before a fill. Identical command repeats are no-ops even if delivered after
  another event; conflicting command IDs and malformed clocks fail.
* DAY is expiry on the next **observed UTC calendar date**, not exchange-session
  semantics. GTC orders remain open. There is no market order or short order
  type or exchange order book. Filled lots consume a supplied per-quote,
  per-side capacity; FIFO priority means accepted order sequence, not venue
  queue position. The model stipulates bid on sales and ask on buys, within
  limit, and a fixed per-lot fee. No borrowing, commissions beyond that fee,
  market impact, queue realism, tax, FX, interest or corporate actions.
* Gross exposure is a conservative ask-mark/limit proxy for held positions
  and all pending buys; new buys and buy fills pass it, stale/missing relevant
  quotes block buys, and unknown market moves can still exceed a policy
  threshold. Exit sales must pass their own admission gates and inventory
  reservation, but are not blocked by gross exposure. The halt stops new
  submissions and cancels residual orders; it does not liquidate holdings.
* End NAV uses observed fresh bid marks only, otherwise null. It is not
  liquidation value. Cash flows reconcile exactly with principal and fees;
  quantity accounting reconciles against the bought and sold lots.
* Journal is a locally inspectable canonical hash chain of the pinned fixture
  prefix, not a signature, blockchain, independent third-party attestation,
  adversarial filesystem sandbox, distributed transaction or power-loss
  guarantee. Cooperating writers use an exclusive lock. A process crash may
  leave a lock or torn record. Never clear an unknown lock or truncate a
  journal automatically. A damaged journal is evidence to preserve; use a
  fresh directory to replay independently. No actual user archive or private
  market data was generated.

## Reproduce the generated witness

Run from the repository, replacing the output directory with a **new** local
path:

```powershell
$pin = 'fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a'
python -I -B scripts/paper_replay.py run --fixture scripts/fixtures/paper_demo.json --expected-fixture-sha256 $pin --out artifacts/paper-demo-fresh
python -I -B scripts/paper_replay.py verify --fixture scripts/fixtures/paper_demo.json --expected-fixture-sha256 $pin --receipt artifacts/paper-demo-fresh/receipt.json --expected-receipt-sha256 3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf
```

A bounded staged replay uses `init` with a fresh local output directory,
`advance --journal <path>/journal.jsonl --count 3` (or any positive count no
larger than fixture event count), repeat `advance` until complete, and then
`finalize --journal <path>/journal.jsonl`. Every invocation must pass the
original fixture and independently pinned file digest. A new receipt is
created only once after complete replay; previous receipts are not overwritten.

Two isolated Windows runs returned the same journal file SHA-256
`8625362f88711a24ba3730a1546b02b2c29a0535a07bdaf73c305ea79389f040`
and 3,865-byte aggregate receipt file SHA-256
`3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf`.
Canonical body SHA-256 (excluding embedded hash)
`609f4ef7249ff4b048a749c4b661790c6273ecd51e9dea8422544f31d8382a20`;
canonical fixture SHA-256 (without final newline)
`431f08b6d7e748ef13367115a0a4aa99e106c0ddd48380de0ae6cfde9c536480`.

Hand reconciliation: 18 input events, seven distinct orders, one exact
duplicate delivery, six fill events, two filled and two cancelled orders, one
expiry, two rejections. Requested 32 lots = 19 filled + 7 rejected + 6 closed
unfilled + 0 open. Cash 100,000 - 11,900 + 6,895 - 38 = 94,957 cents; five
remaining lots marked at 970 bid cents per lot imply NAV 99,807 cents. Maximum
reserved cash was 15,030 cents; final reserve zero. Exact cash and position
residuals zero; halt retains holdings. These values are generated validation,
not market performance. Focused local unit suite: 18 passing tests; repository
Ruff clean. Receipt contains 18 aggregate checkpoints, no raw events, order
identifiers, symbols, quotes or market rows.
