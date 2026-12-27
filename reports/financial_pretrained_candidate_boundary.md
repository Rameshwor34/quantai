# Financial audit B35 — one proposed lightweight pretrained candidate, gated comparison

Q138 asks to compare one justified lightweight pretrained method to
simple models on a frozen protocol. This milestone **does not claim
an actual pretrained forecast**. It documents one specific candidate
and a byte-only, opt-in local preflight plus separately invented mock
scoring witness. No model weights, package runtime, data or service
were downloaded or invoked; no account, cost, deployment, actual
prediction or existing holdout opened.

## Candidate decision and exact public metadata

Choose Amazon's smaller `amazon/chronos-bolt-tiny` as a **proposal**,
not an inference result or recommendation to use a bigger model. It
is a univariate, numeric time-series transformer with direct quantiles,
approximately nine million parameters; makes a zero-shot comparison
with simple quantile baselines computationally plausible on a CPU
without a new heavy training task. The [publisher model card](https://huggingface.co/amazon/chronos-bolt-tiny)
describes a large pretraining corpus (nearly 100 billion observations),
not evidence that the user's finance inputs are disjoint or that its
accuracy transfers to financial returns. Even a low-latency inference
model may not beat a simple baseline; no inference effort or latency
has been measured here.

Freeze the reviewed model repository revision
[`f6ff2d2ba9168d498c015bc8dd07e3b395b31b3f`](https://huggingface.co/amazon/chronos-bolt-tiny/tree/f6ff2d2ba9168d498c015bc8dd07e3b395b31b3f).
The publisher revision lists an approximately 34.6 MB safetensors
model file and Apache-2.0 license. The
[revision-specific weight metadata](https://huggingface.co/amazon/chronos-bolt-tiny/blob/f6ff2d2ba9168d498c015bc8dd07e3b395b31b3f/model.safetensors)
publishes SHA-256
`75068728d376d2bec670379eeef4bfb4d24c0cfe24d957451f8d19b447030a32`.
This is a publisher pointer, **not a verified local download**.
The [revision-specific configuration](https://huggingface.co/amazon/chronos-bolt-tiny/blob/f6ff2d2ba9168d498c015bc8dd07e3b395b31b3f/config.json)
describes context capacity 2048, patch size/stride 16, forecast
capacity 64, nine native quantiles from 0.1 to 0.9. It uses numeric
patch processing; this checkpoint listing does not contain a
separate text tokenizer. Pin preprocessing implementation and runtime
instead of pretending that a text tokenizer was acquired. The
[upstream code license](https://github.com/amazon-science/chronos-forecasting/blob/main/LICENSE)
and published checkpoint Apache-2.0 declarations are meaningful
license metadata, not proof of training-data licenses, absence
of benchmark contamination, vendor support or customer-data
redistribution rights. No checkpoint file was fetched; exact local
config and runtime inventory hashes require future separately
approved capture/inspection. No use of the hosted inference or
training examples, no provider substitution. The scope is one
candidate only.

## Fail-closed local preflight, no weight execution

In a separately approved private candidate directory, the future
operator must provide an independently pinned `candidate.json`
declaration with reviewed repository/revision/publisher weights
SHA, explicit local candidate approval reference and private
data-rights reference, training-overlap disposition (unknown or
caller-declared independently reviewed), exact local configuration
and runtime-inventory SHA. The component reads only the prescribed
bounded local files via the existing checked path reader. A local
weight file must match the fixed publisher SHA (bounded 40 MiB)
without loading/deserializing/executing it. Config must be byte
pinned and match the displayed architecture/context/patch/quantile
contract; reject remote-code auto_map. No downloaded configuration
hash is invented. Runtime inventory must declare CPU/local-only
zero-shot and network-disabled execution, pinned preprocessing
source, dependency identities including chronos-forecasting, torch
and transformers; hashes bind the supplied inventory, not actual
installed packages or sandbox guarantees. This code **does not
launch** the declared runtime, validate real approval, independently
establish rights/training overlap or import a pretrained inference
library. Even a successful local byte preflight is not an actual
forecast. Real model acquisition and execution are intentionally
outside this run pending approval and independently cleared
data/source plan. The fixed source, config and artifact identities
are a reproducibility gate, not permission to execute remote code.

## Frozen prospective comparison design

Before any genuine model run, register one separately permitted
univariate financial return cohort, with actual as-issued source
clocks and fixed native observation calendar. Freeze target and
context definition **before** independently collected later labels:
128 complete preceding native observations, one subsequent
held target observation, numeric returns expressed in bp, context
cutoff before prediction and target start, distinct nonoverlapping
issue/label intervals. No recalc on the known historical holdout.
Use native 0.1/0.5/0.9 quantiles; 0.5 is a median (not an assumed
conditional mean). Zero degenerate quantiles and fixed preceding
128-row empirical quantiles on the **same context** are simple
baselines. Fixed median absolute error and quantile pinball per
quantile; report calibration/interior and inclusive coverage
counts, crossing and all same-target outputs, not price-level
error, strategy return, IID confidence or real economic utility.
No model tuning or choosing a best cohort on the later labels.
A real scorer needs prospective issuer/model/feature/label
receipts and pre-horizon recorded forecasts, independent overlap
review, runtime and data permission, and an external prospective
registry. Actual market calendars may not be regular calendar
days; freeze their genuine native schedule instead of imposing
the toy witness described next.

The executable mock is **only generated scoring mechanics**.
It explicitly requires `generated_mock_not_pretrained_model`.
Four fixed distinct daily synthetic issues have exactly 128
regular-day preceding observed context rows, one-day issue to
target-start embargo and a one-day target interval. Every
context row is hash-pinned; repeated support or a previously
observed realized label must reconcile exactly across later
contexts. Prediction recording precedes target start, outcomes
are known before report. Crossed quantiles, late or missing
context, changed roster, target-clock mismatch and inconsistent
repeated observations reject; no repairing or dropping examples.
The mock numbers are invented quantiles, **not** predictions
from the proposed model. They serve as an independent arithmetic
witness that the score contract will not force a favorable
model result.

| Generated-only scoring mechanics | Median MAE (bp) | 10% pinball | 50% pinball | 90% pinball |
|---|---:|---:|---:|---:|
| Invented mock quantiles | 82.5 | 15.375 | 41.25 | 12.5 |
| Zero degenerate | 77.5 | 47.75 | 38.75 | 29.75 |
| Prior empirical quantiles | 77.0 | 20.4 | 38.5 | 20.85 |

Mixed/negative mock outcome intentionally retained: worse median
MAE vs both simple references, better lower/upper quantile
pinball. No weight file was exercised in producing these numbers.
This table is **not** a Chronos performance comparison or
evidence for or against the proposed model. Economic utility and
actual pretrained evaluation remain unperformed.

## Local reproduction and remaining requirement

```sh
PYTHONPATH=src python scripts/audit_pretrained_forecast_boundary.py --make-generated-mock NEW_MOCK.json
PYTHONPATH=src python scripts/audit_pretrained_forecast_boundary.py --mock-input NEW_MOCK.json
# Future approved local byte preflight only, NOT loading model:
PYTHONPATH=src python scripts/audit_pretrained_forecast_boundary.py --candidate-dir PRIVATE_APPROVED_LOCAL_DIRECTORY --expected-manifest-sha256 INDEPENDENT_CANDIDATE_MANIFEST_PIN
```

Generated input exact SHA-256
`babcf1f423a2f5ac736ef3f3ee5f572d581863f90e7c7de9bc563abeb219349c`;
canonical mock receipt
`392d5968ddce73adc0895f643f302dec666a806eb8afb45302675575170bf7ab`;
CLI JSON SHA-256
`40466202391438880a491d1e7284edcff6427331db007a2208afb943a20b79f6`.
Repeat generated fixture and scoring are exact. The test-only
preflight exercises a monkeypatched **fictional** weight identity,
not the actual publisher artifact; the production candidate
constant stays fixed. Tests check candidate/revision and exact
file pins, config/remote-code rejection, explicit CPU/offline
declaration, no output claim of actual inference, quantile score
arithmetic, prior context/clock and overlapping-context integrity.

107 local focused/regression checks passed (26 new preflight/scoring
checks, 27 filing-text, 20 GARCH and 34 existing SEC admission checks).
Scoped Ruff passed. No full remote CI claim for the review branch
until a new pull request is opened.

Q138 is **partial evidence gate**: one publicly documented, pinned
candidate and preparatory comparison protocol, local byte preflight
and generated scoring witness. Actual owner-approved candidate bytes,
config and runtime dependency/preprocessing provenance, training
overlap analysis, permitted genuinely prospective as-issued market
dataset, actual inference, comparable baseline forecasts and
independent net economic evaluation remain unperformed.
Do not portray mock results or publisher benchmarks as evidence
of financial performance; no new model dependencies or weights
are committed.
