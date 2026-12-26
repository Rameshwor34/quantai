# Generated unit/lot parity and per-order non-linear fee review (M2073–2080)

Existing native paper engine and quote bridge use exact fixed tick/lot conversions and linear cents-per-lot fees. Earlier M1624 fixed-fill overlay is also linear cents per lot. This separate module tests two generated USD contract conventions with non-unity lot sizes and different unit ticks and per-symbol/side cumulative order fees. It is not a real exchange fee schedule, live quote feed, market model, liquidity evidence or order recommendation.

| Milestone | Acceptance / value |
|---|---|
| M2073 | Strict pinned unit-level contract fixture with two distinct generated sources, explicit whole units, lot size and unit price tick. Unsupported fractional lot or off-tick conversion fails closed. |
| M2074 | Exact unit price × lot size and unit quantity ÷ lot size projection into unchanged native PaperEngine. Independent later-quote/source/time/side/limit/capacity and cumulative unit checks of every observed fill. |
| M2075 | Native zero-fee witness with partial fills, cancellation and adverse stale quote; stale quote cannot fill; zero-side capacity cannot manufacture a fill. |
| M2076 | Declared per-instrument/side cumulative fee F(0)=0, F(G)=max(minimum, ceil(G×bps/10,000)) for positive cumulative executed gross G; exact integer incremental charge F(new)-F(old), not fee minimum per fill. |
| M2077 | Independent prefix cash and source-unit inventory conservation against native result; fee-adjusted cash and conservative remaining buy reservation use maximum fee increment at limit notional. Sell inventory reservation checked in source units. |
| M2078 | Aggregate exact instrument/side fee and principal attribution, unfilled canceled order no fee, zero-fee parity, three generated cost scenarios. Infeasible same-fill extreme minimum reports mechanical arithmetic but withholds fee-aware ledger. No matching replay under changed fees. |
| M2079 | Bounded independent file pin, exact native fixture/trace commits, deterministic no-overwrite local receipt and exact verification. |
| M2080 | Twelve targeted hand/adversarial tests for partial fee partition invariance, stale source, capacity, tick/lot, future clocks, wrong source, type/coercion/duplicate, receipt tamper and extreme cost feasibility. |

Witness: ALPHA five-unit lot/two-cent unit tick and BETA ten-unit lot/one-cent unit tick yield exact native lot ticks of 10 cents; distinct unit conventions are not pooled. Eight native fill events/8 lots, 2,500¢ buy and 1,560¢ sell principal, 49,060¢ zero-fee ending cash, ALPHA 5 and BETA 10 held source units, one stale no-fill quote and one cancelled unfilled lot. Fee tier example: ALPHA buy 7+0+1=8¢, sell 4+4=8¢; BETA buy 8+2=10¢, sell 3¢, total 29¢, cash 49,031¢, peak buy reserve 2,569¢. An extreme fictional minimum produces 140,000¢ mechanical fees, cash −90,940¢ and infeasible reservation/fee evidence, so ledger null. Fixed native trace is never re-matched under alternative fees; fee-aware feasibility means only these cash and inventory/reservation constraints on the same observed generated fills, not comprehensive risk approval or production execution. No actual data/provider/account/order/credentials/network/spending.

Run:

    python -I -B scripts/audit_paper_tiered_fee_parity.py run --fixture scripts/fixtures/paper_tiered_fee_parity.json --expected-fixture-sha256 54717ac23c96b1baf044d19bc7af67a7296b2d73c60405329a2b4f95a0133f51 --out fee.parity.receipt.json

Use verify with the same source pin and --receipt/--expected-receipt-sha256 in place of --out. Output contains generated aggregates only, not actual financial performance.
