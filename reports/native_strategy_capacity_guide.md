# Generated native strategy capacity envelope (local only)

This measures the existing SDK's *native paired return validation*, not the web stack,
network API, multi-user service, GPU, deployment, or end-to-end buyer capacity. The
actual native guard is 4,096 rows and 262,144 bytes. A 100,000-row request would exceed
the contract, so it was not generated, sampled, chunked or forced through the engine.

The fixed four sizes are 4, 256, 1,024 and 4,096 rows, generated calendar-daily gross
fractions with deterministic turnover. Each case checks exact native direct and SDK
receipt identity, independent SDK replay, complete support and five cost scenarios.
The tool explicitly checks one extra valid row and one extra byte fail before scoring.
No private real data, account, paid service, network, or broker is required.

## Run and verify

```bash
python -I -B scripts/benchmark_native_strategy_capacity.py --output-dir artifacts/native-capacity
```

Retain both printed pins separately. Each size uses three fresh Python children, with
three sequential uninstrumented warm operation sequences per child. A fresh child is
not a cold OS cache; the first SDK operation follows a native operation and the first
verify follows SDK execution. Parent child wall time includes launch, import, generation,
measurement sequences, allocation tracing and exit. Three separate import-only child
baseline runs are measured, not subtracted. Per-operation timing uses perf_counter_ns;
tracemalloc measures Python allocation peak in a separate instrumented SDK run. Where
supported, self-process peak RSS/working set includes imports and all child phases;
it is not a delta or process-tree metric. Unsupported measures remain null.

```bash
python -I -B scripts/benchmark_native_strategy_capacity.py --output-dir artifacts/native-capacity --verify-stable-sha256 STABLE_PIN --verify-observations-sha256 OBSERVATION_PIN
```

Stable identity is recomputed independently; observations are checked for bounded shape,
arithmetic and exact stable linkage, not historical measurement authenticity. New actual
runs use new output directories; they are expected to return different observation pins.
Only the stable source/receipt and limit identities should match on compatible same-runtime
runs. No forced repeat timing equality, production SLA, buyer savings or valuation claim.
No hostname, user name, hardware serial, paths or unrelated host data are recorded.

## Actual example observation (2026-12-26, owner's laptop)

One local run, isolated Windows Python 3.12.10. Median warm operation times from nine
sequential measurements per size, rounded below for legibility. Actual pinned operational
observations retain min/median/max in nanoseconds and memory bytes; this table is not a
guaranteed capacity result.

| Generated rows | Source bytes | Receipt bytes | Warm native ms | Warm SDK ms | Warm verify ms | Traced SDK peak bytes | Child peak working-set median bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 155 | 3,965 | 0.183 | 0.613 | 0.657 | 26,940 | 25,796,608 |
| 256 | 6,959 | 4,121 | 2.656 | 2.750 | 2.905 | 64,964 | 25,554,944 |
| 1,024 | 27,695 | 4,115 | 7.889 | 8.089 | 8.246 | 265,668 | 25,640,960 |
| 4,096 | 110,639 | 4,099 | 29.897 | 32.591 | 32.393 | 1,056,356 | 28,889,088 |

The separate import-only child median wall time was 211.361 ms; the full 4,096-row
profile child median (all operations, tracing, startup and exit) was 868.980 ms.
Profile input limits and actual single-request generated observations suggest a lightweight
local research workflow, not a production load promise. For a real authorized pilot,
measure the actual intended operation mix, concurrency, process tree, I/O, failure rates,
customer-local environment and SLO separately. Do not increase native bounds solely from
this microbenchmark or combine independently scored chunks as if one continuous portfolio.

Stable evidence SHA-256 `7e74cec1fb78d3544e28ad61f839035064b868055caf2da54e6b45908c612dc7`.
First observation SHA-256 `f54966754484126b057c2ec9d72bbe64a194d9befb169a8aeabf58167b542d22`.
The observation artifact remains local; hashes document exact historical recorded bytes
without claiming reproducible timing or historical-authenticity verification.
