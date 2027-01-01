# Trading product direction: from independent review to user-operated execution

Status: implementation planning and limited local prototype, January 1, 2027.
This is a global-market product, not a claim of brokerage, regulated advice,
operational readiness, or market-performance superiority.

## Established competitor capabilities and a measurable hypothesis

| Competitor | Documented existing capability | QuantAI opportunity to validate |
| --- | --- | --- |
| [TradingView: order ticket](https://www.tradingview.com/support/solutions/43000784804-what-is-an-order-ticket/) and [journal](https://www.tradingview.com/support/solutions/43000800231-getting-started-with-the-trading-journal/) | Broker/paper order entry, trade analysis and account history | Bind each research decision to a reproducible preflight, source timestamps, risk assumptions and later fill reconciliation. |
| [Interactive Brokers: margin preview](https://www.interactivebrokers.com/support/faq/content/preview-margin-impact-new-orders-691853055) and [WhatIf](https://www.interactivebrokers.com/docs/tws-api/doc/orders/whatif) | Account-specific order impact and commission/margin preview | Explain which checks are local assumptions versus broker-verified facts; reconcile differences without pretending our estimate is broker approval. |
| [QuantConnect: pre-trade risk](https://www.quantconnect.com/docs/v2/writing-algorithms/trading-and-orders/pre-trade-risk-control) and [live reconciliation](https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/reconciliation) | Brokerage-aware validation and out-of-sample comparison of real versus simulated orders | Compare alternative execution models on matched intents, attribute economic shortfalls and provide reviewer-readable proof of source and decision timing. |
| [Alpaca: paper trading](https://docs.alpaca.markets/us/docs/paper-trading) | Separate paper and live environments with documented simulation limitations | Keep paper and live credentials, events, balances and results separate; explicitly quantify fill-model failure against independently observed broker records. |

These are research hypotheses, not claims competitors lack audit or risk features.
Measure them against equivalent, authorized workflows with independent analysts:
time-to-reconcile, failure detection, false rejection rate, economic attribution
residual, data completeness, and cost. No claim of "better" before evaluation.

## Incremental delivery and evidence gates

1. **Local Trading Desk:** explicit limit ticket, bid/ask timestamp, lot/tick
   grid, modeled fee, cash and available inventory, cap and adverse deviation.
   It is a static, local, user-asserted hypothetical USD whole-unit review.
   A [declared price-ladder comparison](trading_depth_ladder.md) contrasts hypothetical single-price and multi-level allocation without inferring unobserved liquidity. Paper Lab remains separate. [Local decision evidence](trading_decision_receipt.md) binds review inputs, clocks and arithmetic to a portable digest without authenticating the source. No broker or order exists. Do not call this live.
2. **Broker-neutral observation:** the [local market and account context review](trading_market_context.md) now checks self-declared session, rights, age and settled balances; independent observation remains open. Support a rights-cleared, manually supplied
   quote and instrument identity, including capture, exchange event and receive
   clocks, session state, venue, revision, delay and declared quote entitlement.
   A [separate fractional spot review](trading_fractional_spot.md) now supports explicitly declared base, price and quote settlement scales; actual venue rules remain unverified.
3. **Paper execution:** an [in-memory immediate-or-cancel rehearsal](trading_paper_rehearsal.md) now stages a frozen local ticket, reserves resources, and models one snapshot or cancellation/expiry. Persist isolated simulated order intents and append-only
   event histories, enforce at-most-once intent identities and atomic reserves,
   model partial fill, cancel/replace races, expiry, fees, queue uncertainty and
   settlement; no simulated outcome used as actual account evidence.
4. **Account bridge (read-only first):** authorized broker sandbox only; match
   balances, open orders, fills and settlements, distinguish account identity,
   timestamp and permissions; disallow withdrawals or trade-enabled secrets for
   this phase. Validate duplicate, delayed and out-of-order responses.
5. **Pre-execution server boundary:** tenant isolation, verified identity and
   authorization, secure secret storage, CSRF/CORS, strict instrument metadata,
   risk limits, kill switch, immutable intent digest, one-time confirmation and
   deduplication. No automatic transition from paper to real.
6. **User-operated order submission:** require legal/contractual eligibility for
   the chosen jurisdiction/venue, explicit authorization, production-grade
   reconciliation, documented security/incident review and independent evidence.
   Present exact instrument, side, quantity, order type, estimated total cost,
   source currency, freshness, account and unresolved risks. The user personally
   authorizes and submits the actual order; no agent trade placement.
7. **Post-trade audit:** full lifecycle including lost acknowledgments, broker
   status ambiguity, correction events, corporate actions, settlement and
   counterparty balances; escalate unresolved discrepancies without inventing
   fills or balances.
8. **Research track:** preregister matched paper-vs-observed execution and
   benchmark comparisons with realistic costs, protected holdouts, uncertainty,
   and coverage limits. Independent replication and rights clearance precede
   any publication or sponsor claim.

Initial cash-equity scope does not imply support for shorting, derivatives,
fractional crypto, margin, FX conversion, cross-venue custody or live feeds.
These need their own precision, settlement, market-rule and lawful access
models. No paid data, real credentials, cloud deployment or live orders are
required for the local phase.
