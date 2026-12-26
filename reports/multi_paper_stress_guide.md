# Generated shared-account paper stress grid (M1289–M1296)

This is a fixed, bounded offline sensitivity grid applied to the exact
M1256 generated multi-instrument quote and signal fixtures. It adds no
network access, broker/account, actual market data, real order submission,
investment recommendation, learned alpha, or paid dependency. The shared
paper clock, ledger and risk gate APIs are unchanged. The included examples
are synthetic, not a statistically independent market holdout or evidence
of profitability, execution reliability, market capacity or legal eligibility.

| Milestone | Deliverable | Research/industry value |
|---|---|---|
| M1289 | Independently pinned bounded stress plan and unchanged baseline fixture pair | Prevent post-hoc case selection and source substitution |
| M1290 | Explicit ex-ante fee, shared gross, evidence-age and capacity assumptions | Traceable hypothetical policy changes |
| M1291 | Prospective quote outage and arrival-delay cases with unchanged market payload | Expose missing/stale input handling without inventing observations |
| M1292 | Prospective signal availability delay with unchanged issue/intent/evidence, halt protection | Prevent silent knowledge-time edits |
| M1293 | Actual shared ledger replay per fixed case, known evidence and risk statuses | Demonstrate state/account consequences without ranking strategies |
| M1294 | Exact cutoff prefix invariance and observed generated suffix accounting | Separately inspect earlier and later flows without hindsight selection |
| M1295 | Independent applied-quote, fill clock, cash, fee, symbol, limit and capacity checks | Exact audit rather than assumed plausible fills |
| M1296 | Pinned local aggregate receipt, readback/replay and fixed reproduction guide | Shareable bounded verification evidence, no raw events |

## Predeclared scopes and information time

The plan pins the **exact original** signal and quote files and declares all
eight cases in a fixed order, first BASE (unchanged), unique case definitions.
No case ranking, winners, parameter optimization, estimated trading edge
or significance testing. Fee, gross, freshness and synthetic per-stream
capacity assumptions apply from the beginning of a case; they do not
pretend to be intraday platform configuration changes. Cap overrides strictly
reduce the already hypothetical cap. Gross and evidence-age overrides strictly
tighten. This remains a stipulated sensitivity, not an estimate of actual
available order-book liquidity or detailed queue/latency process.

Prospective outages and delays target an explicit mapped source and inclusive
window on the **original** arrival/availability clock, strictly after the
fixed cutoff. Quote outage removes only those selected input envelopes;
quote delay changes only their arrival timestamps by exact integer seconds,
preserving market payload and market event clock. Signal delay changes only
availability of matching submit intents, not signal issue time, identity,
strategy, intended order, or cited evidence digest/clock. No automatic
rebinding to newly available information or later quote. Halt intent is
never delayed; a counterfactual submit delay that would push a previously
chronological authorized halt out of chronological order is refused.

All original tape order is retained (except explicitly dropped rows). Delay
can thus generate nonincreasing global delivery clocks relative to
subsequent unchanged envelopes or signal ties; the existing scheduler
quarantines those cases. This is an explicit conservative **delivery-order
assumption**, not a realistic network-reordering model. No sorting an older
timestamp into historical knowledge and no silent time shift to facilitate
fills. It is not a claim that delay would always produce these states in
production. Transformed fixture identities and changed row counts are
reported. Original files are read-only; no case edits them, changes quote
market payloads or rewrites signal issue/evidence. Unsupported scopes and
empty disruptions fail closed.

## Fixed generated split

Declared cutoff 09:00:10 UTC in the original generated fixture. Each case
constructs a separate exact leading quote/signal arrival-prefix, rejecting
a noncontiguous cutoff or cutoff that is not a complete observed selected
scheduler boundary. The full case must preserve exact earlier chronological
decision and late-rejection trace prefixes separately, and actual paper
event trace prefix. All eight satisfy this oracle. OUTAGE-B, DELAY-B and
SIGNAL-LATE have no ex-ante policy/cap changes, so each also matches the
BASE prefix decision and paper traces exactly. COMBINED changes ex-ante
assumptions as well: its own prefix remains exact, not an asserted identity
to BASE.

Generated observed-holdout accounting uses full minus cutoff counters
(principal buys/sales, fees, fills, signal statuses, per-symbol quantity
changes), not retraining, selection, or a realized-return estimate. Cash
flow is reconciled exactly as sale principal minus buys minus fees.
Source-aware NAV change is null unless both endpoints have fresh usable
marks for all held instruments. Engine gross is the existing ask/limit
proxy at actual processed engine snapshots; it is not a real market risk or
future guarantee.

Independent audit verifies every applied paper quote is an exact
mathematically projectable member of the transformed quote inputs, checks
source freshness and native stale-no-fill gate, and every fill's strictly
later market event, mapped symbol, best supplied bid/ask price, order limit,
quantity-times-price, explicit per-lot fee and aggregate side capacity.
Observed holdout fills are independently counted on quote observation time.
This is a conservative source membership and fill witness complementary to
the actual scheduler admission logic, not a separate external broker,
venue depth witness or provider authentication. Across the eight cases,
source-stale/missing applied quotes, native stale-quote fills, noncausal/
cross-symbol fills and capacity breaches all zero. A valid quote with a
native stale age, if present under other fixtures, may be observed but cannot
fill. A missing/dropped quote cannot produce a matching symbol fill.

## Exact generated outcomes

All monetary values below integer USD cents. Lots across different assets
are simple accounting counts, not economic exposure. No recommendation
or performance ranking should be drawn from these stipulated paths.

| Case (fixed) | Assumption | End cash | Fees | Total filled lots | Suffix filled lots | Suffix cash flow |
|---|---|---:|---:|---:|---:|---:|
| BASE | existing fixture | 3,467 | 18 | 9 | 3 | +2,479 |
| FEE-HIGH | fee 10 cents per lot | 3,395 | 90 | 9 | 3 | +2,455 |
| GROSS-TIGHT | gross proxy limit 3,500 cents | 4,987 | 8 | 4 | 2 | −9 |
| CAP-LOW | ALPHA capacity cap 1 lot/side | 3,476 | 14 | 7 | 3 | +484 |
| OUTAGE-B | omit BETA arrivals 11–18 seconds inclusive | 2,974 | 16 | 8 | 2 | +1,986 |
| DELAY-B | BETA arrivals 11–18 seconds +12 seconds | 2,974 | 16 | 8 | 2 | +1,986 |
| SIGNAL-LATE | BETA submit availability at second 12 +1 second | 2,974 | 16 | 8 | 2 | +1,986 |
| COMBINED | fee 5, evidence-age 4 seconds, cap 1, outage and signal delay | 6,000 | 0 | 0 | 0 | 0 |

Fee case independently reconciles 9 × (10−2) = 72 cents additional fees,
unchanged fill count. Tight gross has 20 known processed proxy samples,
maximum exactly 3,500. Cap change produces three ALPHA buy and one sale
lots, not the BASE allocation path. BETA outage removes three envelopes
and BETA delay shifts those three clocks by twelve seconds; delay produces
three BETA stale-quote refusals plus four ALPHA and three BETA global
out-of-order refusals under stipulated preserved delivery-array order.
No BETA holdout fill in either case. The submit-delay case shifts one
availability second without evidence/issue rewrite; two additional
simultaneous-signal refusals occur, with no BETA holdout fill. Combined
strict evidence/freshness and cap assumptions suppress all fills; unchanged
cash is not evidence that this is the optimal risk policy.

Final source-aware NAV change is null in all but COMBINED (empty holdings,
zero change), not substituted from the engine's earlier marks. BASE full
receipt exactly equals prior M1256 generated receipt body
3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a.

## Reproduction and limits

13 focused tests pass, repository-configured Ruff passes. Two independent
isolated local Python CLI runs yielded byte-identical 74,324-byte aggregate
receipts; independent replay verification passed. File SHA-256
e2667b8f20060f8a999b2d923c4b4b2d8b640b4f64376625d025522d6cb9965b;
canonical embedded body c83118eed4eb97ff032f2d1a7c1d596fd04576a965be8233d4aca7f7f9147886.
Canonical plan body 33e238b6638b1f457ea7751d01dcc6aaf933a18ca6264e3e16f41d85508706dc.

At most 12 predeclared cases, 64 KiB plan and 512 KiB aggregate receipt;
all existing quote, signal, mapping and paper engine bounds apply.
Exclusive fresh local output and readback, no overwrite or mutation of
previous files. Aggregate-only output contains scenario assumptions, counts,
source/trace/receipt pins, prefix and full account summaries, and per-stream
suffix diagnostics; no raw event payloads, source symbols, individual
signal or order IDs, or fill trace. Hashes are integrity commitments, not
privacy encryption or third-party signatures; local path checks are not a
hostile-filesystem sandbox.

Run with an existing output parent and fresh filename:

```powershell
$pp = '641a3927fe2c516662ddf0d7758603b2e981ddec8f68cbfd818f9237ade84048'
$sp = '67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d'
$qp = '3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0'
python -I -B scripts/audit_multi_paper_stress.py run --plan scripts/fixtures/multi_paper_stress_plan.json --expected-plan-sha256 $pp --signals scripts/fixtures/multi_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/multi_paper_quotes.json --expected-quotes-sha256 $qp --out artifacts/multi-paper-stress-fresh.json
python -I -B scripts/audit_multi_paper_stress.py verify --plan scripts/fixtures/multi_paper_stress_plan.json --expected-plan-sha256 $pp --signals scripts/fixtures/multi_paper_signals.json --expected-signals-sha256 $sp --quotes scripts/fixtures/multi_paper_quotes.json --expected-quotes-sha256 $qp --receipt artifacts/multi-paper-stress-fresh.json --expected-receipt-sha256 e2667b8f20060f8a999b2d923c4b4b2d8b640b4f64376625d025522d6cb9965b
```
