# Q206 — complete-session volume and shared-instrument horizon

The PDF asks to estimate days-to-liquidate from conservative observable volume assumptions, not from volatility alone. Existing factor stress uses an explicitly declared dollar-ADV and independent per-position ceiling; existing joint liquidation uses stipulated displayed depth and obligations. This additive local workflow measures a dated **native whole-share volume-day proxy** from independently pinned user-authorized neutral bars, a caller-declared session ledger and an explicit separate position plan. It does not place or recommend orders, choose trades, compute execution prices, or infer a real liquidation timeline.

## Source and measurement contract

Reuse the [private session ledger](private_session_ledger.md) exact source/calendar schema and admission, including rights declarations, contiguous local day labels with explicit holidays and open UTC times, exact bar boundaries, no missing/extra/duplicate repair, nonnegative exact reported volume, currency and units. Capture-only mode requires both source and calendar captures strictly BEFORE the review cutoff. All raw input and calendar rights, completeness and clocks are caller-declared and remain unauthenticated. The historical vendor cache reviewed in B7 does not establish raw close/volume lineage; do not silently relabel that data as compatible shares. Actual authorized native-share evidence is not present in this example.

The separate bounded pinned JSON plan has exact schema `quantai-shared-share-volume-horizon-v1`:

- scope: `generated_only` or `private_authorized_research`; share_basis: `caller_declared_same_native_share_basis_unverified`.
- as_of_utc and positions_observed_at_utc: canonical UTC-second stamps; snapshot strictly prior and at most one day old. No account access or holdings verification.
- window_first_label and window_last_label: ISO date labels inclusive, fixed before evaluation, under 62 calendar days. Exactly 21 declared open sessions are required for each included instrument. Labels are the supplied calendar labels, not assumed equal UTC sessions. The newest open session's close must be strictly before cutoff and no more than seven days old. This is a bounded dated window, not a proof it is the latest true exchange calendar. A different choice needs its own plan and pin.
- positions: 1–128 explicit, unique position_id, instrument, direction (long/short) and positive integer shares. Every instrument must be present in the pinned ledger. Independent source/holding share-unit consistency and corporate action review are required; no inference from adjusted prices. Only raw-unadjusted, volume-unit shares are admitted. Fractional source share volumes withhold, not round. Neither prices nor FX are used in capacity. One missing bar or unavailable session withholds that entire instrument's comparison without replacing it with an earlier favorable day.

For each complete prior session, sum **all** its exact interval volumes. Compute arithmetic mean of 21 totals and their minimum; a true zero session remains supported zero. At fixed stipulated fractions 5%, 2.5% and 1.25%, round daily capacity DOWN to whole shares. Mean at 5% is a reference (not conservative); minimum at 5% is the conservative historical proxy, and the latter two are distinct stressed fractions of that same minimum. These are scenario choices, not calibrated participation or executable volumes. The observed minimum is not a guaranteed future floor.

Positions sharing the exact same instrument/calendar/volume pool are aggregated GROSS, including a long and a short in different pockets, rather than netting opposite directions or pretending each independently has access to the same total capacity. For capacity C > 0, shared volume-days = ceil(sum absolute shares / C); naive diagnostic = max per-position ceil(shares / C). Partitioning the same gross quantity does not change shared horizon. Zero capacity gives no finite conditional result, not zero days. Distinct instruments have separate conditional capacities: return the parallel maximum only when all have finite support and the same declared calendar, avoiding false synchronization across different calendars. This does not establish cross-instrument venue/desk sharing, borrow/collateral eligibility, actual real-world capacity, queue, settlement, liquidation proceeds, prices, cost, calendars or solvency. No real trades or future price decisions.

## Generated exact independently computable witness

The test fixture generator defines Jan 5–Feb 2, 2026 labels (21 opens; eight declared closed labels), two one-hour bars per open session for each of two fictional instruments. ALPHA has one 800-share session and 20 1,000-share sessions, and BETA 400 each day. ALPHA long 100 and short 140 gross 240; BETA long 30. All marks constant 10, so the result is intentionally independent of price volatility. Both captures Feb 2 18:00 UTC, cutoff Feb 3 12:00 UTC, fictional position observation Feb 3 10:00 UTC.

| Scope | Mean 5% | Minimum 5% | Minimum 2.5% | Minimum 1.25% |
|---|---:|---:|---:|---:|
| ALPHA whole-share cap | 49 | 40 | 20 | 10 |
| ALPHA shared volume-days | 5 | 6 | 12 | 24 |
| ALPHA naive per-position max | 3 | 4 | 7 | 14 |
| BETA volume-days | 2 | 2 | 3 | 6 |
| Conditional parallel max | 5 | 6 | 12 | 24 |

Independent integer arithmetic: mean ALPHA 20,800/21, capacity floor(20,800/420)=49, then ceil(240/49)=5; minimum 800 and fractions yield 40,20,10 and exact gross-day ceilings 6,12,24. The naive two-pocket maximum for 140 shares is 3,4,7,14. A single missing interval withholds ALPHA and total while BETA remains supported; a known zero session gives observed minimum zero and no positive minimum-scenario capacity. Fractional volume, adjusted basis, stale window, unknown instrument, duplicate position, invalid position clocks and plan pin are tested with explicit refusals; distinct calendars withhold the parallel proxy.

Generated pins: source `9073d2f88dfa9ff475bb02bef1be30601543b2cff1fde561ceb167be9383cf0e`, calendar `23bb20ae839f99a12373cb5b663be2c0dfa51756dc87b85573081a0265c86e19`, plan `e08461aafd2bdc3e363025f7c2b3934a4df382629881b843e4cfd71bc54a02ef`. Exact canonical body `476169f1470053196802a79d4ad48840aa3af5bc87e2834c2ece30af9b1117a3`. No actual data or actual account was used. The source and holdings of a real authorized review are private: never upload raw inputs, real receipt or source-derived values.

## Local entry point

Use the existing private file rights boundary and separate independent input pins. The default command emits redacted counts and a commitment, not instrument IDs, size, daily volumes or dates. Even counts and hashes can disclose a collection. Opt-in `--write-private-receipt` writes the full private result to a new local file; it refuses overwrite. `--verify-private-receipt` and independently retained `--expected-receipt-sha256` reproduce the exact bytes.

```text
python -I -B scripts/audit_shared_volume_horizon.py --source private-bars.txt --ledger private-calendar.json --plan private-plan.json --expected-source-sha256 <pin> --expected-ledger-sha256 <pin> --expected-plan-sha256 <pin>
```

Reproduce the generated oracle and CLI regression with `python -m pytest -q tests/test_shared_volume_horizon.py`. Existing factor stress and joint liquidation reports are unchanged: they answer different economic questions. Actual source rights, current, independently verified share volume compatible with position lots, venue concentration, available executable market depth, future liquidity, settlement/funding and independent calibration remain external. Q206 stays a partial evidence gate rather than a validated liquidity claim.

Verification at B36 base `9f4fd2d04a9d97fb11ce63b2e012fdca6192868d`: 20 focused generated cases including redacted CLI, private exact receipt replay, tamper detection and no overwrite; 95 total passing cases including existing neutral session/calendar, OHLCV, liquidity-basis tests. Ruff clean for the three changed Python files. Existing AnyIO pytest deprecation warning only; full hosted CI not triggered for this review push.
