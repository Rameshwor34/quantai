# Generated offline forward-paper decision scheduler (M1169–M1176)

**No market connection, brokerage account, credentials, live orders, real
fills, strategy recommendations, model training or learned alpha.** The
separate module integrates the previously verified quote normalizer and exact
paper engine without changing their contracts or the public API. The example
uses completely generated quote capacities and explicit generated limit-order
intent. Declared issue, observation and availability times are stipulated
fixture evidence, not authenticated provider clocks or evidence that any
external strategy is free of leakage.

| Milestone | Deliverable | Industry/research value |
|---|---|---|
| M1169 | Bounded strict selected stream and signal schema, independent quote/signal file pins | Reproducible intent and source lineage |
| M1170 | Quote normalization and strict per-source projection reused without a broker | Avoids source/feed/unit substitution |
| M1171 | Strict signal identity, separate issue/available clocks, stale and wrong-source refusal | Auditable signal admission and idempotency |
| M1172 | Deterministic chronological merge, prior exact evidence, collision refusals | Prevents same-time and post-issue observation use |
| M1173 | Actual paper engine limit submissions, next eligible observed quote fills, no clock shift | Causal generated paper execution witness |
| M1174 | Existing cash/inventory/notional gates, halt wins over tied quote/submissions, no liquidation | Conservative risk and stop behavior |
| M1175 | Independent exact ledger, future suffix and malformed/duplicate controls | Causality and accounting verification |
| M1176 | Bounded aggregate receipt, exact trace digests and opt-in local CLI | Portable evidence without raw events or live actions |

## Contract

* One predeclared source/schema/feed/instrument (USD paper contract only).
  Ignore other streams, including the same ticker from SIP when the selected
  one is IEX. The signal fixture pins the exact generated quotes file and
  canonical quote fixture body; the CLI separately verifies both supplied
  file digests. The signal fixture also declares strategy ID, paper policy and
  freshness bounds. No dynamic portfolio choice or implicit source substitution.
* Signal intent is a fixed buy/sell whole-lot quantity, integer limit cents,
  GTC/DAY, or an explicit halt. Issue and availability clocks are canonical
  whole UTC seconds in the quote module's bounded date range. No automatic
  signal creation, rescheduling, clock rounding, order recommendation or
  cancellation/replacement strategy. A repeated signal ID with exact same
  content (excluding delivery availability) is a no-op; conflicting duplicate,
  wrong declared source/feed/instrument/strategy, issue after availability, or
  overly delayed signal is refused. Earlier appended availability timestamps
  are classified out-of-order and never inserted into historical time.
* Reuse the generated quote-stream contract to admit and project only exact
  USD cents/lot/tick/whole-second representations. No source sequence ID means
  completeness unknown. The merge uses the quote stream's accepted arrival
  order and the signals' nondecreasing explicit availability timestamps.
  Invalid or unprojectable latest observation invalidates previous evidence
  until a usable later observation. Duplicate quotes do not refresh time or
  invalidate the preceding observation. A nonmonotonic quote arrival is
  quarantined without inventing a new clock or reinserting it into history.
* Submit requires the latest usable applied quote before availability to be
  named by exact content digest and event/observation timestamps. Its
  observation must precede issue **strictly**, and issue cannot exceed
  availability. This means a new quote observed between issue and availability
  rejects an older named intent instead of substituting newer knowledge.
  Freshness is measured from the quote's market event clock through submission,
  using the minimum of signal evidence, source and paper policy thresholds.
  A signal tied to **any** chronological quote arrival (even if unusable) is
  refused rather than assuming within-second ordering. Two otherwise valid
  submit signals sharing an availability second are both refused. The
  scheduler does not authorize real-world orders; only the generated intent is
  passed to the existing isolated paper engine.
* The actual paper simulator's fill rule is strictly later market event time
  than the order, as well as later arrival. Even if a quote appears after
  the order by arrival, equal market event time cannot fill. Later quote
  stipulated capacities and limit determine partial simulated fills in the
  existing engine. No assumptions about real quotes, market depth or realized
  fill probability; no execution against a provider.
* Halt is an explicit safety control, not a price-dependent strategy.
  The first valid halt in a same-clock group cancels outstanding orders
  through the existing engine. Other same-clock valid halts are redundant;
  tied submit signals are refused. A coincident representable quote is
  deliberately suppressed instead of choosing a favorable ordering or
  fabricating a new timestamp. A halt does not liquidate holdings, and later
  submissions still pass the engine halt gate. Position, cash, notional and
  other existing risk policies remain active, not bypassed.
* DAY expiry and engine accounting run only on actual processed synthetic
  engine events. No invented timer ticks from rejected upstream input.
  `paper_summary_at_last_engine_event` is as-of its actual last clock, not
  necessarily the final upstream time. End-of-input forward NAV requires
  fresh usable latest evidence for held assets; it is null otherwise (cash is
  known for an empty holding). Exact cash/quantity ledgers are reconciled.
* A strictly future suffix means all newly chronological observations and
  signal availability clocks are **after the previous combined-input cut**;
  an additional same-time message is not strictly future. The tests compare
  earlier decision and paper trace records exactly under future append, and
  prove separately that an appended arrival stamped out of order cannot
  rewrite earlier events. These are generated replay invariants only. The
  complete input is pinned; changes to earlier events or additions within an
  incomplete same-clock group may legitimately change later replay.
* At most 512 explicit signals, 1 MiB signal fixture, and 10,000 combined
  selected quote envelopes and signals. Output only aggregate counts, selected
  source metadata, pins and trace digests. No raw quote events, signal IDs,
  order IDs, positions or fill trace included in the receipt. The local
  no-overwrite CLI performs exact recomputation from both fixture files; these
  hashes are not a third-party signature.

## Generated known witness

10 selected quote envelopes (1 ignored alternate SIP envelope): 9 admitted,
1 crossed; 8 mathematically exact projections, 1 subsecond projection refused;
7 quotes applied, 1 quote suppressed by a same-clock halt. One open order
observed a quote whose market event time equalled its submission: no fill.

21 signals: 2 admitted to paper, 2 actual engine risk refusals (notional limit,
paper halted), one halt, one redundant halt, one halt-submit collision, one
quote-clock collision, two signal-clock collision refusals, one out-of-order
signal arrival, one duplicate, one conflicting duplicate, one wrong source,
one issue-after-availability, one stale signal, one latest-quote unavailable,
one evidence-not-before-issue, one wrong evidence digest, one stale evidence,
one off-tick signal.

The two accepted synthetic instructions were buy five lots, sell three.
Actual paper fill sequence: buys 2 + 2 + 1 at 1,000 cents; sell 2 at 995.
The coincident halt cancels one residual sale and leaves three lots held.
Engine four distinct orders includes the two risk-refused instructions; 109
requested = 7 filled + 101 rejected + 1 closed unfilled + 0 open.
Four fill events, cash 100,000 − 5,000 + 1,990 − 14 = 96,976 cents; max
cash reservation 5,010; ending reserve zero. Ending observed bid NAV 99,946
cents at the last engine clock 09:00:15 UTC only; terminal upstream NAV
null. Exact cash/position residual both zero. No financial or empirical
performance claim; the numbers are a controlled hand-computed witness.

14 focused tests passed, repository-configured Ruff passed. The controlled
cash/inventory constraints independently trigger the existing engine gates;
a same-ticker other-feed quote content digest cannot validate chosen IEX
evidence. A strictly future suffix preserves the entire earlier decision
and paper event trace through an earlier combined-input cutoff (five buy
lots filled, three sale lots open); no invalid late arrival reinserts a
historical action.

Two independent local `python -I -B` executions yielded identical 2,928-byte
receipts, file SHA-256
`5cfeec67f29f545efef54e1907bdbbf7f300af6cfdc1a8414f69e88702e2726f`.
Embedded canonical receipt body SHA-256
`d135d859e26fc23cafa46e2504b8d346cf7af7abca1ee80d4549977ab93a9c4e`.
Canonical signal fixture
`886a1042a2e5c5db36deae1368a599333106fc1961ea94c7a497a45b6266814d`.
Canonical quote fixture
`302ac4b1721c1b580ccdffde4471467cdef35a67b92ab8384dc4e6482024285c`.
Decision trace SHA-256
`577fbf149e6f7b5231618ba7b0c548fe3394ba155ebd1b916472a3b653928a75`;
paper trace SHA-256
`bee828a3f9292194aca9e1bed65cfb655ca6b9f074e0421b0b1cf034db6efe43`.

From repository root, choose a fresh local output file with an existing parent:

```powershell
$sp = '19ca2f73c6eda9db5d5f46f08ae9d5abd9acab0a875522ad76864a38bc48faf5'
$qp = '4632e21af67990d15685f3e82bdaa0d1106e3f462cd76bfbbfdc2ff31daf3fbe'
python -I -B scripts/audit_forward_paper.py run --signals scripts/fixtures/forward_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/forward_paper_quotes.json --expected-quotes-sha256 $qp --out artifacts/forward-paper-fresh.json
python -I -B scripts/audit_forward_paper.py verify --signals scripts/fixtures/forward_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/forward_paper_quotes.json --expected-quotes-sha256 $qp --receipt artifacts/forward-paper-fresh.json --expected-receipt-sha256 5cfeec67f29f545efef54e1907bdbbf7f300af6cfdc1a8414f69e88702e2726f
```
