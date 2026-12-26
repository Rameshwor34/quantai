# Offline generated buyer capability benchmark

Use this harness to get a bounded, same-host operational observation before
an authorized local design-partner trial. It is not a production load test,
cloud bill estimate, customer productivity result, system inspection,
service-level guarantee, procurement quote or commercial approval.

## Exact source and run

Start with the narrow synthetic buyer evaluation ZIP, independently recorded
archive SHA-256, and separately trusted local Git commit. See the existing
buyer evaluation guide for build and trust boundaries. The harness first
checks exact archive/source parity and rejects a mismatched revision or
changed bytes before creating an output directory. It performs 3-5
sequential trials, each into a fresh named trial directory. Every trial
runs the native buyer kit's trusted-source independent reference and
two extracted generated run/verify operations; then separately invokes
the native independent rehearsal verification against the same source.
The harness demands all independently verified trial evidence bytes and
commitments match. The generated inputs are the existing fixed synthetic
fixtures, not customer data.

Choose a fresh local output directory, outside checkout or ignored
artifacts. Optional parent-process CPU timing is disabled by default.

    python -I -S -B scripts/benchmark_buyer_capability.py run --archive <buyer.zip> --archive-sha256 <archive-pin> --repo <trusted-local-repo> --revision <trusted-exact-commit> --directory <fresh-local-directory> --repetitions 3

Add --parent-cpu only to observe parent process CPU time. No paid
dependencies, network calls, deployment or external services are used by
the fixed local workflow. Trusted source code must be independently
reviewed; a matching hash obtained from an untrusted party is not trust.

The result includes a capability receipt SHA-256. Record this separately.
The output retains each trial tree plus operational-observations.json
and capability-complete.json. The latter is written last. Existing outputs
are not overwritten; if interrupted, preserve any partial directory and
retry into a new path. Do not equate presence of the completion file with
a verified result.

    python -I -S -B scripts/benchmark_buyer_capability.py verify --archive <buyer.zip> --archive-sha256 <archive-pin> --repo <trusted-local-repo> --revision <trusted-exact-commit> --directory <existing-directory> --expected-capability-sha256 <recorded-pin>

Verification independently recomputes and verifies all native trial trees
and exact stable receipt. It also checks observation structure, counts,
units, scope, and recomputes median/min/max from the recorded samples.
It does not execute the retained extracted tree; the native verifier runs
a fresh reference from separately trusted Git blobs.

## Two output classes

**Stable generated capability receipt:** exact source/ZIP identity, exact
trial proof, repeated count, logical retained byte counts and scoped
authorization flags. No measured time, environment values, CPU readings
or observation digest. The native floating-point receipt is
compatible-runtime evidence; different platform math libraries may
reproduce different bytes, never silently replace historical pins.
Logical retained bytes are based on actual admitted source/member
lengths and exact native receipt commitments: original archive, one
extracted source tree, each seven-file native receipt set, rehearsal
manifest, one combined trial tree and all trial trees. They do not include
temporary scratch peak, filesystem block overhead, or the benchmark's
two small top-level JSON files; they are **not** total required disk space.
Reserve additional local space rather than treating these as a disk quota.

**Noisy operational observations:** one recorded wall elapsed value for
each full rehearse phase and separate independent verify phase per trial.
Clock is time.perf_counter_ns, units integer nanoseconds. Optional
time.process_time_ns captures only the harness parent CPU, including
its own local I/O processing, not CPU consumed by subprocesses or full
process tree. If not requested, CPU entries and summary remain null;
peak RSS, process-tree CPU, GPU memory and energy are explicitly unsupported
and null. No unsupported quantity is inferred as zero. Platform family
and Python implementation/version only describe the run; no hostname,
user, serial, process list, network identity or system-wide metrics are
collected. No cache flush, warm-up exclusion, concurrency, power or
hardware utilization measurement is attempted.

Median (exact fraction for even sample size), minimum and maximum describe
all sequential observations, without outlier exclusion. Both phases include
subprocess startup, filesystem I/O, and trusted-source checks. These are
not isolated inference latency, throughput or a service-level target.
A first run may be cold or warm; do not compare against another machine
or customer baseline as a controlled experiment. Observation values are
not precisely reproducible and deliberately do not affect the stable
receipt hash. Verification checks observation structure and arithmetic,
not their historic authenticity; a consistently changed observation
could pass arithmetic verification. Record actual observed files separately
and retain original provenance if the observation itself matters.

No customer source, adoption, savings, valuation, commercial release,
external sharing or production capacity is established. Review these
limits and rights separately before any prospective customer trial.
