# Generated offline multi-instrument shared-account paper replay (M1249–M1256)

This module extends the generated quote normalizer and existing exact local
paper engine without modifying their APIs or the single-instrument scheduler.
Two or three explicit USD instrument mappings share one simulated cash and
inventory ledger, not separate subaccounts. No real money, broker, market
connection, credentials, paid feeds, actual fills, model recommendations or
learned alpha. The included fixtures are entirely generated, including signal
intent, source identity, timestamps, assumed quote lots and quote capacity.
A locally supplied strict fixture is not authenticated market data or proof
of a causal external trading strategy.

| Milestone | Deliverable | Industry/research value |
|---|---|---|
| M1249 | Exact two/three-instrument source, feed, strategy, quote and signal pins | Explicit instrument identity, no assumed feed equivalence |
| M1250 | Independent per-stream quote admission and globally nondecreasing chosen arrival tape | Preserve source identities and avoid retrospective insertion |
| M1251 | Strict per-instrument causal evidence, signal clocks, global ties and duplicate/refusal rules | Avoid same-time or post-issue signal knowledge |
| M1252 | One native paper engine using shared capital, gross/positions/order limits and per-symbol inventory | Demonstrate competing reservations without leverage |
| M1253 | Only later market-event fills of matching symbol, independent partial fills, other-exposure mark gate | Instrument-level chronology and conservative shared-risk protection |
| M1254 | Explicit authority-controlled halt, simultaneous quote suppression and separate inventory release | Cancel pending work without forced liquidation |
| M1255 | Hand-derived cash and per-symbol quantity/principal checks, prefix/late-input and risk controls | Independently reconciled cross-instrument generated evidence |
| M1256 | Local fresh-file CLI, aggregate only, dual input pins and exact repeated receipt | Portable research verification without connectivity or private raw outputs |

## Source and chronological contract

One generated source/schema/feed/strategy/wire symbol mapping per selected
instrument; mapped stream IDs, wire symbols and paper symbols are unique.
Two selected feeds for the same wire symbol are forbidden. Alternate source
rows in the quote fixture are ignored, not pooled or substituted. In the
demonstration ALPHA uses the generated IEX-shaped stream and BETA the generated
SIP-shaped stream; an alternate same-ticker SIP-shaped ALPHA row is not used.
These are provider-document-shaped generated messages, not actual free
provider subscriptions or feed comparisons. Existing normalizer restrictions
on exact decimal/lot/tick/UTC nanosecond representation still apply; USD paper
projection rejects non-USD or subsecond conversion.

Independently pin the exact signal and quote fixture files. Signals also
embed the quote canonical identity. Fixture mappings and shared paper policy
are explicit. Signals use the existing strict whole-UTC-second issue and
availability clocks, declared buy/sell integer lots and limit cents or halt.
Duplicate signal ID with identical content (excluding delivery availability)
is ignored; conflicting identity, wrong source/strategy/feed/instrument,
future issue, stale signal or stale evidence is rejected.

Within each selected source stream reuse the existing independent quote
admission chronology and digest identity. In addition, selected source
envelope arrivals must be globally nondecreasing in supplied input order.
A later delivered raw row stamped before that frontier is quarantined without
inserting it into history or updating an instrument's quote state. Signals
independently require nondecreasing availability chronology. Merge only these
chronologically admissible observations. Exact same-time multiple mapped
quote contexts are ambiguous: suppress every projectable quote in that
group, not order them as sequential fills or fabricate milliseconds.
Two otherwise valid submits sharing availability are both rejected.
A submit coinciding with any chronological selected quote arrival is refused
even when the ticker differs. Shared account reservations could otherwise
depend on an invented within-second order.

A submitted signal must identify the current latest applied and usable quote
for its own mapped instrument by exact digest and event/observation clocks.
Observation must be strictly earlier than issue, issue <= availability,
and freshness must hold through availability. A new same-instrument quote
between issue and availability cannot be substituted for the old signal.
Other instrument quote updates are not treated as signal evidence for this
ticker. Duplicate quote deliveries do not refresh evidence time. Invalid,
unprojectable or collision-suppressed latest source observation makes that
instrument unavailable for new evidence until a usable subsequent observation.
No quote message sequence/completeness inference is asserted.

## Shared paper account and conservative limits

The existing engine processes actual generated events; the scheduler does
not replace its cash, holdings, reservation, fill or risk mathematics.
Cash-funded long only, integer USD cents per declared paper lot, integer
whole lots, existing per-lot fee, no borrowing, leverage, shorting or real
settlement. The native ask/limit gross exposure proxy includes marked
holdings and pending buys across mapped symbols. Total cash and gross limits
are global; sell lots reserve inventory per symbol. All projected capacities
are hypothetical capped source-lot conversions, not proven market depth,
queue fill quality or probability. A fill must match the originating
instruction and quote symbol, and its quote market event time must strictly
follow the order submission, even if equal-time market data is observed
later. No cross-instrument fill.

Additional conservative shared-exposure guard: before new buys and before
sending a quote capable of filling an open buy for that instrument, each held
or pending-buy instrument must have a latest usable source context and
fresh mark. Missing/invalid/stale latest mark refuses a new buy, or suppresses
the entire prospective buy-filling quote without modifying its capacity or
clock. Suppression can also postpone an exit on that symbol and may block
progress until usable evidence or explicit halt; this is not an exchange
routing algorithm. Sell-only operations still use native inventory/risk rules.
The processed engine's known gross-proxy sample summary is diagnostic, not
guaranteed market exposure, and may reflect its previous applied marks; new
market values can change gross exposure.

The fixture explicitly designates one mapping as halt authority. A different
mapping cannot halt the shared engine. First valid authorized halt at a clock
wins: it cancels all pending orders and suppresses coincident projectable
quotes across mappings rather than create an ambiguous fill. Same-clock
submits are refused. Other valid halts are redundant. Halt never liquidates
held lots; afterward native halted-risk gate still refuses submissions.

Exact per-symbol fills are independently summed into principal/fees/counts
and checked against the native shared ledger. Each ending inventory equals
that symbol's buys minus sells; no aggregate share quantity is interpreted
as economic exposure across different instruments. Engine cash, quantity,
reservation accounting residuals are exact. Engine NAV is at its last actual
processed event only. Terminal source-aware NAV requires all held
instruments' latest usable/fresh quote contexts at the actual combined input
frontier; otherwise null (empty holdings cash is still known). DAY expiry
is only the existing engine's processed-event expiry, not invented timers.

Strictly future suffix means new chronological quote/signal observations
after the prior combined-input cut; a same-time addition is not strictly
future. Tests compare prior decision and paper event traces exactly. Late
appended old timestamps are separately refused. Limits inherited from
existing fixtures and max 512 signals, 2–3 mappings, 10,000 combined selected
quotes/signals, 1 MiB signal fixture and 128 KiB receipt. Existing cooperative
local path guards, independent file pins and exclusive fresh file output;
no raw order/signal IDs, quote rows or per-event fill traces exported.
Stream-level declarations, aggregates, counts and exact trace digests
are present; hashes are not privacy encryption or third-party signatures.

## Independent generated arithmetic

18 selected quote envelopes plus one ignored alternate-source row. 15
admitted and exactly projectable; 11 applied, two suppressed for simultaneous
global quote observations, two suppressed by halt-tie priority. One
timestamp conflict, one duplicate and one global out-of-order delivery.
One equal-market-event open-order observation cannot fill. 18 signals:
four admitted to the native engine, four actual risk rejections, one halt,
one halt-priority collision, one quote-clock collision, two signal-clock
collisions, one late arrival, one duplicate, one conflict, one unauthorized
halt, one wrong source. Actual native rejection reasons are insufficient
unreserved cash, gross limit, insufficient unreserved inventory and paper
halted (one each).

Cash 6,000 cents, shared max gross 5,000. Initial ALPHA buy4 at limit 1,000
requires 4,008 cents; competing BETA buy4 at 500 requires 2,008 > free
1,992, rejected. BETA buy2 reserves 1,004, accepted; max cash reservation
5,012. An additional BETA buy1 is cash-feasible but gross 5,500 > 5,000,
rejected. Twenty native processed marks/order/halt gross-proxy observations
all known, max 5,000 cents in this fixture. Six simulated fills:
BETA buy1 at 500, ALPHA buy2 at 1,000, BETA buy1 at 500, ALPHA buy2 at
1,000, ALPHA sell2 at 995, BETA sell1 at 495. No cross-symbol fills.
Accepted pending sells initially reserve ALPHA3 and BETA2 separately; an
extra ALPHA sale exceeds its unreserved inventory. The later shared halt
cancels the two remaining pending sale lots, retaining ALPHA2 and BETA1.
Requested 19 lots = 9 filled + 8 rejected + 2 closed unfilled + 0 open
(instrument quantities not directly economically comparable). Buy principal
5,000, sell principal 2,485, fees18; cash 6,000−5,000+2,485−18 = 3,467 cents.
Engine bid NAV at 09:00:19 UTC = 3,467+2×990+490 = 5,937 cents. Final
source-aware terminal NAV null after later ambiguous/corrupt latest marks.
No actual investment performance evidence.

Exact controls separately demonstrate a third mapping and native shared
position limit, invalid/stale other-exposure rejection for new buys and
pending buy-filling quote suppression, strict own-instrument issue evidence,
other-feed same-ticker digest refusal, no same-time cross-symbol fill,
tamper/late-prefix invariance and CLI no-overwrite with previous files intact.
At prefix after sell submissions, reserve ALPHA3/BETA2, cash988, all earlier
paper and decision traces preserved under later suffix. 15 focused tests
passed; repository-configured Ruff passed.

Two isolated local CLI executions byte-identical 4,273-byte aggregate receipt,
file SHA-256:
2ed79b174bc2fc3febf117bfc2cb1533bab4acaa4aacb60da4e32abb7698a24c.
Embedded canonical body:
3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a.
Quote canonical fixture:
f88ff69c1023e019fbd9530978296bdeef56701c9b42a72de76b7e86421218d6.
Signal canonical fixture:
77d38ca6399ab21abf472e2d8144be8081b2296867fcb744875028971368d78e.
Decision trace digest:
3e743a83e605b281bd4e2afb0042de2076b36aba6052d3c2322878f60bd65153.
Paper event trace digest:
b1f6a0a961ef501ef439105c98c29cea6f609b2108e82f053fe10ff5a792163d.

From repository root, choose a fresh local output file with existing parent.

```powershell
$sp = '67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d'
$qp = '3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0'
python -I -B scripts/audit_multi_paper.py run --signals scripts/fixtures/multi_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/multi_paper_quotes.json --expected-quotes-sha256 $qp --out artifacts/multi-paper-fresh.json
python -I -B scripts/audit_multi_paper.py verify --signals scripts/fixtures/multi_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/multi_paper_quotes.json --expected-quotes-sha256 $qp --receipt artifacts/multi-paper-fresh.json --expected-receipt-sha256 2ed79b174bc2fc3febf117bfc2cb1533bab4acaa4aacb60da4e32abb7698a24c
```
