# Generated offline top-of-book microstructure proxy (M1577–1584)

This standalone synthetic paper exercise explicitly models acknowledgement and cancel latency, hypothetical queue-ahead and declared per-observation capacity. It does not change the native multi-paper replay. No external venue, exchange, credential, market order, socket, actual trade, fees, market data, realistic matching or actual fill probability. The model is a bounded research accounting proxy, not a limit-order-book simulator validated on actual depth, market impact or queue position.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1577 | Strict independently pinned generated top-of-book fixture, explicit symbols/source/ticks, integer prices/lot capacity and bounded clocks. | Reproducible instrument-specific inputs without implying market data access. |
| M1578 | Explicit submit-to-ack latency, acknowledgement decisions at exact internal clock, no fill until strictly later market event. | Separates intent and assumed acceptance; avoids same-clock or delayed historical quote fills. |
| M1579 | Deterministic FIFO by acknowledged priority, tied ACK by submission order, per-order hypothetical queue-ahead debit against new side capacity. | Observable queue proxy and no reuse of declared capacity, not empirical queue position. |
| M1580 | Partial fills at side price only within limit, exact integer buy/sell accounting, reserve buys at limit notional and sells at held lots on acknowledgement. | Cash-funded and long-only simulated quantity/accounting integrity. |
| M1581 | Explicit cancellation latency, effectiveness before same-clock quote, fill-before-cancel race and nonmutating rejected unknown/duplicate cancellation. | Defines causal cancellation semantics rather than assuming instantaneous cancellation. |
| M1582 | Strict source/clock/tick guards; stale/crossed/future/conflict/out-of-order quarantine; wrong source ignored and exact duplicate cannot refresh evidence. | No cross-symbol borrowing, no fills on untrusted evidence. |
| M1583 | Independent second allocation/check of exact FIFO queue debit, side capacity, quantity, limit price, clocks and terminal orders; future append invariant at cutoff. | Verifies generated outcomes instead of relying solely on engine result. |
| M1584 | Bounded aggregate receipt, exact independent source pin, exclusive local output and recomputation; 12 focused tests. | Deterministic offline acceptance evidence with zero network/spend. |

## Assumptions

All time values are generated integer milliseconds. External observations must strictly increase; internal deadlines process before external event of same time, cancel-effective before ACK at internal ties, then ACK priority by original submission order. A submitted order is pending until its explicit assumed acknowledgement latency elapses. At acknowledgement, require comparable current fresh mark, sufficient unreserved fictional cash for buys and sufficient unreserved held inventory for sells. No actual order submission or market orders. Internal deadlines are processed only when the next explicit external observation advances clock; no hidden horizon extension after final record.

Each quote has explicit selected source, market time, arrival/observation time, tick-valid bid/ask and hypothetical bid/ask capacity. Wrong source ignored; stale/crossed/future/conflicting/out-of-order selected observations quarantine current mark; duplicates cannot refresh or consume capacity. A fill requires fresh same-symbol selected quote, market event strictly later than acknowledgement, and side price satisfying limit. No visible trade prints, queue position, depth, actual execution capacity, market impact, maker/taker fee, price improvement or empirical latency assumptions.

For a selected eligible quote, hypothetical capacity is assigned by acknowledged order priority. Per-order declared queue-ahead is a synthetic debit first consumed from that side's current quote capacity, persisted until depleted. Remaining capacity may fill that order then proceed to the next; queue and fills jointly never exceed supplied side capacity. This is a stylized queue proxy, not standing exchange liquidity or proof of realistic matching. Cancel request remains pending through declared delay; fills may occur before effective time. Effective cancel removes remaining quantity before same-clock external quote. If already completely filled when delay expires, record race already terminal, not claimed cancellation success. All prices/cash integer cents, no fees charged because the generated scope does not model fees.

## Actual generated hand witness

Two independent symbols A/B; 31 explicit observations. At generated millisecond 4 the later submitted fast order is ACKed before the slow order at 5; quote at observed 6 with market 4 cannot fill either. At 7 capacity4 fills fast3 then consumes one slow queue-ahead lot. At 9 capacity2 consumes one remaining queue lot and fills slow1. Cancel request at10 effective14; at11 another slow1 fills; at14 two residual lots cancel before quote. Another sell cancel at20 effective23; its last lot executes at22, so cancel reports already terminal. No fill on stale, unknown, wrong-feed, conflict, future or duplicate evidence. Shared cash and sell inventory independently guarded at ACK.

Cutoff 11ms: 7 requested lots, 5 filled, 2 open/cancel-pending, fictional cash 4,500¢, reserved cash 200¢. Full 120 requested =108 rejected +10 filled +2 cancelled residual, no open/pending. Buy7 lots for 600¢, sell3 for 303¢, fictional cash 4,703¢ from 5,000−600+303. A2 and B2 lots retained. All reservations zero. Queue debit 3 lots and total supplied applied-side capacity 66 lots, not actual liquidity. Six explicit fill records. Quantity-weighted submit-to-ACK 14 lot-ms, ACK-to-market 29 lot-ms, market-to-observation 0 in fixed fixture; separate test variant demonstrates 3 lot-ms nonzero observed delay with unchanged fictional cash.

Independent FIFO/capacity audit verifies every applied quote; cutoff trace is exact prefix of full, unaffected by future append. No rates/strategy recommendations, no actual execution claim.

- Fixture file SHA-256: 497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd
- Fixture canonical body: 09784bd348e58df8adb67676133613411c7667e1c5fa64fc7e9ce291be59f2f5
- Two isolated CLI receipts byte-identical, 3,099 bytes, SHA-256: 648bf96c9c1674f7c6a0b17d1b9768fc5eeb14b97e0e03bb416685c9541f787e
- Independently verified body: cb3e08e7dc0807507489bb6daec9caef8ac1cd062b28a257137df76830b59bbf
- 12 focused tests passed (0.58s), Ruff clean.

## Local reproduction

```powershell
python -I -B scripts/audit_paper_microstructure.py run `
  --fixture scripts/fixtures/paper_microstructure.json `
  --expected-fixture-sha256 497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd `
  --out microstructure-new.json
```

Verify with same fixture/pin, replace run by verify and output option with --receipt microstructure-new.json --expected-receipt-sha256 648bf96c9c1674f7c6a0b17d1b9768fc5eeb14b97e0e03bb416685c9541f787e. No existing output overwritten. No actual execution or transport.
