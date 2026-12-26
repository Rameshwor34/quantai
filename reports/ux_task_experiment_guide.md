# Prospective offline UX task experiment

This is a local manual observation protocol, not an automated usage tracker,
customer outreach campaign or real customer experiment conducted by QuantAI.
The included fixtures are generated hypothetical exercises, not observations
of humans. No participant data or contact has been collected. There is no
pricing, promised benefit, measured customer time saving or causal claim.

## Before a prospective trial

1. Define a specific local baseline procedure (e.g. the participant's existing
   spreadsheet/reconciliation process) and QuantAI candidate workflow.
   Write a versioned instruction packet for each, keep both locally, and
   independently record distinct SHA-256 pins. Define a comparable task
   packet with equivalent data and acceptance checks for each task; record
   its SHA-256 separately. This tool does not independently read or validate
   those separately declared workflow/task packets.
2. Seek explicit voluntary informed permission from prospective participants
   before any task: purpose, what is recorded, who can see it, retention,
   withdrawal and refusal with no penalty. Do not collect names, contacts,
   actual account IDs, financial amounts, recordings, screenshots or free
   text. Assign pseudonymous codes (P000-P999), with no mapping in the
   protocol. Store any necessary consent evidence separately with appropriate
   confidentiality and access control. Consent is a participant-specific
   declaration, not independently authenticated by this tool.
3. Freeze the protocol before observations, record its digest independently
   and timestamp the freeze separately. The tool links observations to the
   exact protocol hash but cannot prove chronology or genuine consent.
   Plan 2-64 participants and assign baseline-first or QuantAI-first order
   before attempting the tasks. Use balanced or independently randomized
   order when feasible, comparable instructions and equivalent alternate
   instances to reduce practice/carryover effects; record departures outside
   the experiment file locally and do not silently rewrite the planned order.
4. Agree the four prespecified tasks, allow withdrawal/aborts, avoid actual
   orders and use synthetic/authorized non-sensitive workflow evidence only.

| Task | Explicit checks (all required for successful completed task) |
| --- | --- |
| Paired NAV | Matched observation dates checked; declared flow/basis checked; blocked-gap result recognized. |
| Executed ledger | Exact cash identity checked; inventory match checked; mismatch status recognized. |
| Portfolio stress | Mark/FX completeness checked; scenario units checked; withheld amounts recognized. |
| Buyer readiness | Engineering gate checked; outstanding rights gates recognized; external sharing withheld recognized. |

A completed task assesses every check true/false; at least one false means
completed but unsuccessful. An aborted task may have partial checks (null
for unassessed), and is an attempted unsuccessful task. Explicit
not_attempted requires all null checks, errors and duration. An omitted
planned row represents missing observation, not a failed or a performed task.
Count observed operational errors separately (0-1000) even if corrected;
do not label a task unsuccessful solely because a corrected error occurred.

Record optional elapsed duration only if measured manually using a consistent
start/stop rule (e.g. start when instructions are released, stop at completion
or abort), whole milliseconds from 1 to 14,400,000 (4 hours). Null is
unmeasured. Do not enter estimated times as elapsed measurements.
Actual task order, stopwatch accuracy and observer judgments remain
unverified by this collector. Generated mode instead uses assigned values
that are explicitly not measured.

## Input and local CLI

Two example JSON files are checked into scripts/fixtures:
ux_task_protocol_demo.json and ux_task_observations_demo.json. Copy them
unchanged into an ignored artifacts or data directory (or a separate local
directory), rather than editing committed fixtures. Record each exact SHA-256
independently using your local hashing tool. The protocol includes strict
schema, mode/consent/baseline/candidate/duration declarations, two workflow
specification pins, four task packet pins and participant/order/consent
declarations. The observation file references that protocol SHA-256, mode,
observation declaration and rows. No other keys are accepted.

For generated mode, use the declarations literally in the example. The
four task packet pins are commitments to canonical generated objects with
task, checks and scope generated_hypothetical_packet. The two workflow pins
are commitments to the literal generated hypothetical baseline specification
only and generated hypothetical QuantAI acceptance workflow specification
only. These are illustrative declarations, not independently verified tasks.
For a future authorized local experiment, choose mode
authorized_local_design_partner, consent_mode (also per participant)
declared_explicit_voluntary_local_consent_unverified, baseline_definition
existing_local_workflow_manually_observed, candidate_definition
quantai_offline_acceptance_workflow, duration_basis manual_elapsed_ms_unverified
and observation_mode manual_authorized_observation_unverified. Replace the
example workflow/task pins with independently recorded actual authorized
packet commitments, participant assignments with pseudonymous codes, and
all observed rows with explicitly consented local manual observations.
Do not claim a trial has been conducted by modifying generated fixtures.

    python -I -S -B scripts/collect_ux_task_experiment.py create --protocol <protocol.json> --expected-protocol-sha256 <independent-pin> --observations <observations.json> --expected-observations-sha256 <independent-pin> --output <fresh-receipt.json>

Record the returned receipt pin independently, then:

    python -I -S -B scripts/collect_ux_task_experiment.py verify --protocol <protocol.json> --expected-protocol-sha256 <independent-pin> --observations <observations.json> --expected-observations-sha256 <independent-pin> --output <receipt.json> --expected-receipt-sha256 <independent-receipt-pin>

Inputs are local bounded regular JSON files, exact independently pinned
and reread. Output never overwrites. Reverification repeats the exact
source-byte aggregation; it does not prove those inputs were observed.
A receipt write/readback error is not verification; preserve any file for
local diagnosis and use a fresh output. Do not upload inputs or receipts;
external sharing is explicitly not cleared.

## Interpret the generated hand witness

In the synthetic paired NAV exercise, three paired attempts give baseline
two successes and candidate three; candidate-minus-baseline success
fraction among joint attempts is exactly 1/3. Only two pairs succeeded
in both arms with both times present. Their assigned baseline-minus-candidate
elapsed differences are +2000 ms and -1000 ms; mean and median are both
+500 ms. These are arithmetic controls, not human performance or time savings.
Ledger includes an explicit not-attempted row, an omitted candidate row,
an abort and missing elapsed values. Buyer readiness has no observed rows.

Per task/arm report missing, not attempted, attempted, aborted,
completed-failed and successful counts (attempted is an umbrella count).
Per paired task calculate success differences on joint attempts only,
where aborts count unsuccessful. Timing uses paired successful attempts
with both durations, not successful or aborted unmatched trials. Positive
baseline-minus-QuantAI difference means shorter recorded candidate time on
this conditional subset; no causal or generalized speedup interpretation.
Exact fractions are strings, and unavailable statistics are null, not zero.
There is no pooling across tasks or inference, statistical significance,
customer benefit or extrapolated revenue.

For local cohorts, withhold counts for arms with fewer than five attempted
participants, paired success below five joint attempts and conditional
timing below five joint successful timed pairs. Do not publish small cells
or infer anonymity from this heuristic: aggregate values can still be
sensitive and consent/rights review is required. Order counts are withheld
if either order group is below five. No raw codes, task packet hashes or
individual outcomes are copied into the receipt. Protocol and observation
hash commitments can still be sensitive.

After an actual authorized experiment, jointly review observed friction,
unsupported tasks and withdrawal/missingness with the participant or
authorized reviewer. Correct the workflow and preregister a new protocol
rather than rewriting results. Separate customer fit and procurement
conversations require actual consent/permission; no outreach is performed.
