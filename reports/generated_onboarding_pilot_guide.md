# Three-minute generated onboarding pilot (M1193–M1200)

This is a free, offline walkthrough for a prospective design partner to inspect
QuantAI's six existing native workflows **with supplied generated examples only**.
It is not a real customer trial, evidence of savings or revenue, an investment
recommendation, a commercial-license determination, a broker integration, or
security certification. The runner has no field for customer inputs, API keys,
real holdings, broker credentials or arbitrary commands. No packages or data
subscriptions are needed for these specific source-checkout demos; use Python
3.12 and the repository's included fixtures.

## Start, inspect, verify

**Minute 0–1: create a fresh private result directory.** From the local repository
root, use the following PowerShell commands. Choose a fresh suffix if the result
already exists. Do not put output in tracked code, static website files, shared
folders or a public deployment. The source-checkout exception is the already
ignored `artifacts/` subtree.

~~~powershell
if (-not (Test-Path -LiteralPath artifacts)) { New-Item -ItemType Directory artifacts | Out-Null }
$out = 'artifacts/generated-pilot-demo-1'
python -I -S -B scripts/run_generated_onboarding_pilot.py run --out $out
~~~

**Minute 1–2: inspect the manifest and generated native receipts.**

~~~powershell
Get-ChildItem -LiteralPath $out
Get-Content -LiteralPath (Join-Path $out 'pilot-manifest.json') -Raw | ConvertFrom-Json
~~~

The workflow manifest is the final completion file. It lists six receipts with
their source and result digests, per-kind evidence classification, independent
same-runtime native rerun, reference-byte comparison, and noncomparable count
units. It includes no raw fixture rows, position records, journal, account data,
financial metric values, or customer timestamps. The six separate **generated
native aggregate receipts** contain demo-specific numeric summaries and should
not be confused with the redacted manifest or a private-customer report.

| Demo | Fixed generated support | What to inspect |
|---|---|---|
| Strategy | 6 paired return rows; 5 cost scenarios | Gross/net assumptions, matched support, hypothetical costs |
| Forecast | 33 issues, 27 paired labels, 17 issue groups | As-asserted cutoff, abstentions, probability diagnostics |
| Paper | 18 generated events | Offline accounting and order lifecycle, no actual orders |
| Multicurrency valuation | 2 snapshots, 4 currencies, 3 stipulated shocks | Exact FX transfer and fixed-basket attribution |
| Portfolio intake | 3 generated positions, 5 declared currencies | Exact local lot/mark conventions and complete NAV gate |
| Quotes | 26 generated envelopes, 14 admitted, 4 projected | Unit, time and exact paper quote boundaries; no actual fills |

**Minute 2–3: independently verify the output.** Preserve the manifest digest
printed by the first command outside the result directory and compare it to the
reviewed reference in the project report. On a different machine, verify the
fixed source pins and generated oracle counts; the floating-point strategy and
forecast native bytes may differ by platform/libm, which is explicitly reported.
For the four exact integer/rational workflows, the reviewed reference bytes are
mandatory. Never silently turn a mismatch into a byte-identical claim. The
verification command needs the independently preserved SHA-256 of the
particular generated bundle it is checking.

~~~powershell
$pin = 'REPLACE_WITH_INDEPENDENTLY_RECORDED_MANIFEST_SHA256'
python -I -S -B scripts/run_generated_onboarding_pilot.py verify --directory $out --expected-manifest-sha256 $pin
~~~

A verified directory is exactly seven regular files: the six native aggregate
receipts plus the completion manifest. The verifier re-runs all six native
calculations twice from independently pinned included source bytes and compares
the actual receipt bytes and complete manifest. Unknown extra/missing or
altered files fail closed. A directory creation interruption preserves any
partial result rather than deleting or silently overwriting it; the completion
manifest is only written after receipt readback. Path and no-overwrite controls
cover local cooperating workflows, not hostile filesystem races, durable
power-loss recovery, or malicious operating systems.

## Design-partner acceptance rubric (future, not performed)

A consenting prospective design partner can evaluate a user-owned and
appropriately licensed input **through the individual local workflows**, not
through this fixed-demo runner. Agree on a sample problem, owner, metric scope,
known oracle and maximum data exposure before accepting any private file.

| Acceptance dimension | Evidence to measure, not claim |
|---|---|
| Onboarding usability | Completion of each relevant step without assistance; observed setup/interruption minutes on a stated machine |
| Arithmetic correctness | Compare independently calculated expected results, support, missing values, currency units and rounding/uncertainty with local native receipt |
| Error recovery | Deliberately test unavailable marks, abstention, malformed file and tampered digest; record correct fail-closed outcomes |
| Privacy and deployment scope | Verify data stays local, no credentials or outbound data, no actual orders; explicitly agree any sharing and source rights |
| Workflow time | Measure current manual workflow and QuantAI-assisted workflow with the same task/data; report both, variability and limitations |
| Buyer relevance | Record a consenting reviewer's actual workflow feedback, unresolved product gaps and whether they choose a bounded paid pilot/renewal |

No observations of real customers, paid pilot results, savings, acceptance,
renewal, commercial clearance or revenue have been obtained by this runner.
The user may inspect local generated receipts but is not asked to fund, subscribe
to, or activate any market or broker service.
