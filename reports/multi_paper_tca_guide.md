# Generated multi-instrument paper transaction cost attribution (M1329–1336)

This is a deterministic offline **synthetic** transaction-cost accounting exercise for the existing multi-paper scheduler and eight-case stress plan. No actual market data, broker, accounts, execution, fees, slippage calibration, performance claim, venue comparison or strategy selection. Zero spending or new dependencies. It is a foundation for independently checking implementation shortfall in a future research workflow, not verified execution quality.

## Eight additions

| Milestone | Addition | Research/industry value |
|---|---|---|
| M1329 | Independently pinned exact source pair and existing stress plan; recompute M1296 stress witness, then compare each prefix/full M1256 replay identity. | Reproducible, source-specific audit evidence, rather than accepting a reported outcome without inputs. |
| M1330 | Reconstruct admissible per-stream quote contexts, matching exact source identity, applied quote, signal issue, available clock and signal evidence hash, without filling missing or stale quotes. | Prevents venue mixing, stale benchmark substitution and look-ahead. |
| M1331 | Exact side-signed implementation shortfall on completed quantity, integer half cents. | No round-off on odd-tick midpoints, correct adverse/favorable sign for buys and sells. |
| M1332 | Decompose into decision-to-arrival movement, arrival-to-execution midpoint movement, executed-side spread and explicit fee. | Diagnoses modeled costs rather than treating all price difference as slippage. |
| M1333 | Record quantity-weighted issue-to-arrival, arrival-to-fill market and market-to-observation durations separately. | Distinguishes delivery and market waiting without pretending measured broker latency. |
| M1334 | Reconcile accepted, executed, open and closed residual quantity; mark residual only against latest fresh comparable applied horizon source midpoint. Native rejected lots excluded; scheduler status counters separately retained. | Honest null complete shortfall when an opportunity mark is unavailable, no invented fills or benchmark prices. |
| M1335 | Independently reconcile buy/sell principal, fees, quantity and arithmetic; recompute all eight cases and require exact causal fill-attribution prefix and incremental suffix. | Guards future contamination and verifies fixed counterfactual accounting, not model selection. |
| M1336 | Bounded aggregate receipt, digest-only internal fill evidence, exclusive output creation, independently pinned verification, 16 focused tests. | Auditable deterministic local operation, no raw order records in output. |

## Mathematical contract

For a simulated fill of q lots, side sign s=+1 buy and -1 sell; decision midpoint d, arrival midpoint a, execution-quote midpoint m, simulated execution price p (all cents per lot), fee f (total cents), signed executed shortfall in half-cent units is:

```
IS = s q (2p - 2d) + 2f
   = s q (2a - 2d) + s q (2m - 2a) + s q (2p - 2m) + 2f
```

Midpoints are represented as bid+ask, in half cents per lot. The sign convention is adverse-positive, favorable-negative. Executed side equals supplied quote ask for buy and bid for sell, independently checked against side capacity, order limit, event time and fee. Consequently the spread term is nonnegative by design. This is not empirical market impact or a liquidity model. Decision and arrival benchmarks are the same exact source quote because the current scheduler admits a signal only with that same exact prior evidence; the movement term is zero by contract, not a finding of zero real-world latency. The clock terms are independent quantity-weighted durations in lot-seconds. No averaging across different instrument lot sizes as though they were equivalent physical quantities.

For accepted remaining r lots and a valid same-source horizon midpoint h, residual marked opportunity is s r (2h-2d). The horizon mark is not an execution, does not add fees, and is not an actual loss or cash movement. The declared horizon is the last admitted chronological input timestamp of that run, not the last successful fill or a selected favorable price. If the latest context is stale, invalid, suppressed, not projected, incompatible, or unavailable, the residual remains unmarked. No forward filling past an invalid context. Complete accepted-order shortfall = executed shortfall + residual opportunity only if every residual lot is marked; otherwise null. Known opportunity sum is zero for an empty marked subset, and must be read with marked/unmarked counts; zero never means the unknown residual has zero cost. Open/closed status and rejected quantities are separately reconciled. Pre-native suppressed/refused signals remain separate scheduler status counts, not silently included in accepted-order cost. Residual opportunity changes at different horizons, so it is not additive over prefix/holdout; executed costs alone have an exact additive suffix.

## Actual local generated witness

Two isolated Python `-I -B` CLI runs created equal 67,854-byte output; verified by independent file and exact recomputed receipt-body identities.

- File SHA-256: `0d6f87e7b11fe646a6ab09517e13bf9e724688eb1c7e261496d2583b7b3198a6`
- Receipt body SHA-256: `6ee49e0dca670e94a54dfe0897fd799aa7508fdd8c718d6243694d6cad241e43`
- Existing M1296 stress receipt body rederived: `c83118eed4eb97ff032f2d1a7c1d596fd04576a965be8233d4aca7f7f9147886`

| Case | Accepted lots | Executed lots | Executed shortfall half-cents | Unmarked residual | Complete shortfall |
|---|---:|---:|---:|---:|---|
| BASE | 11 | 9 | 91 | 2 | null |
| FEE-HIGH | 11 | 9 | 235 | 2 | null |
| GROSS-TIGHT | 9 | 4 | 36 | 5 | null |
| CAP-LOW | 10 | 7 | 73 | 3 | null |
| OUTAGE-B | 11 | 8 | 82 | 3 | null |
| DELAY-B | 11 | 8 | 82 | 3 | null |
| SIGNAL-LATE | 9 | 8 | 82 | 1 | null |
| COMBINED | 6 | 0 | 0 | 6 | null |

Different cases have different execution coverage and populations; smaller completed cost is not a better strategy. BASE 9 executed lots: spread +65 half-cents, midpoint waiting -10, fees +36, total +91 (=45.5 cents). FEE-HIGH same nine executed lots incurs exactly +144 half-cents (+72 cents). BASE horizon at 14 seconds instead has three open residual lots with fresh marks, signed opportunity -5 half-cents and complete accepted-order shortfall 77 half-cents. A separate declared generated latency variant demonstrates 4 lot-seconds issue-to-availability and another 1 lot-second market-to-observation; neither is measured real market delay.

## Replay locally

Existing fixtures are reused unchanged. From repository root, using existing Python environment:

```powershell
python -I -B scripts/audit_multi_paper_tca.py run `
  --plan scripts/fixtures/multi_paper_stress_plan.json `
  --expected-plan-sha256 641a3927fe2c516662ddf0d7758603b2e981ddec8f68cbfd818f9237ade84048 `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --out tca-new.json
```

For verification use the same pinned source arguments, replace `run` with `verify`, and replace `--out` with `--receipt tca-new.json --expected-receipt-sha256 0d6f87e7b11fe646a6ab09517e13bf9e724688eb1c7e261496d2583b7b3198a6`. Output must be new on run. Only bounded aggregate fields and digest commitments are rendered. No actual fees, price or execution account data imported.
