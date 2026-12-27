# Financial validity C2 / D3: prospective study and reviewer protocol

**Status: proposal and executable local review, not registered a priori.**
Baseline: main merge 3ca2a2c7e98f8e514081fd8a6828e04ce3272fe0. No previously
examined real-market result was reopened, no new market outcome read,
no rights granted, no reviewer contacted and no customer study conducted.
This companion does not replace the December 16 preregistration or the C1
precision planner. Its draft is deliberately incomplete where evidence is
not available.

## One paper, one primary comparison

Research question: in a rights-cleared, separately frozen US equity cohort,
does a fixed LightGBM versus ridge policy retain a practically meaningful
date-balanced paired **net** return difference after point-in-time universe,
chronology, distributions and modeled execution-cost constraints? Negative or
indeterminate results are legitimate. A later crypto cohort is a **separate**
forward-only registration, not a pooled replication or a new claim from the
previously reopened 18-month crypto holdout. No current equity or crypto
performance claim is possible from this design alone.

For session t, compute d_t = 10,000(r_model,t - r_ridge,t) on mutually eligible
sessions in USD total return. Both policies must use the same ex-ante universe,
beginning NAV basis, constraints, benchmark, FX/cash conventions, cost source
availability and execution rules. First aggregate assets to one portfolio
return per session; never estimate precision by treating asset rows or all
training seeds as independent market histories. Report count, calendar
coverage, pairwise support and reasons for exclusions; do not impute missing
returns, recovered delisting proceeds or missing cost inputs to zero. A
different portfolio-level risk/exposure policy is a different estimand.

A practical equivalence margin in bp/session must be justified from allowed
funding/transaction cost, capital capacity and research utility, with
independent development/calibration evidence; the draft has none. Use the C1
precision planner for stipulated variance/dependence/target power sensitivity,
not a claim of adequate actual sample. A 95% interval crossing zero neither
proves equivalence nor absence of edge. If the margin is established, use the
appropriate predeclared two-one-sided-tests interval and report the complete
interval, economic magnitude and limitations. One primary comparison only;
secondary fixed family with explicit multiplicity method; exploratory results
separate. Include every recorded attempted candidate configuration, even failed
training, and the original negative result; do not select reporting eras,
candidate variants or bootstrap parameters after viewing the holdout.

## Design lock steps before any outcome read

1. Authorized custodian and finance reviewer identify the exact cohort, source
   terms, raw/total-return basis, dated prices/adjustments and corporate
   actions, membership/universe definitions, trading sessions, benchmarks and
   quantitative eligibility gates. Verify data receipt, permissions and
   the actual decision-time calendar. Do not use market data for which terms
   remain unknown. Use a separate equity vs crypto protocol.
2. Split development, calibration and future test windows using actual UTC
   timestamps and sessions. Event release and as-known clocks must precede
   each decision. Fix label horizon and purge/embargo in sessions before
   evaluation; validate session indexing against the calendar artifact.
   Candidate design is one-session outcome at regular-session boundaries.
   Confirm that the return definition matches executable decision timing,
   not a close mark silently assumed executable.
3. Freeze the source revision, calendar, universe rule, development and
   calibration receipts, full trial registry, execution economics, margin,
   test horizon, target exposure, inference, block-size selection and
   predefined regime strata. Justify dependence model on development and
   calibration. Distinguish date-sampling uncertainty from conditional seed
   variation. Repeated optional stopping is disallowed; no e-process guarantee
   without its assumptions independently established.
4. Separately appoint a voluntary independent custodian who can time-stamp
   the exact frozen design and evidence pins, maintain an access log and
   control the future outcome file outside the developer workspace. Model
   fitting/selection ends before test start. Freeze trial family and all
   windows before seeing outcomes; only once all test observation windows
   and outcome availability end, allow the protocol-authorized single open.
   Record time of freeze, seal, allowed earliest open, and actual access as
   immutable independent evidence, not an editable local file claiming trust.
5. Review the local gate without supplying an outcome file. Obtain independent
   chronology/rights verification outside this program; only a separately
   authorized evaluation may open the data. Pin every evaluation receipt
   and compare to the original frozen protocol. Changed design or early
   outcome access downgrades the study to exploratory and requires a newly
   unseen, independently locked cohort for confirmatory claims.
6. Report all support, all fixed windows, paired gross and net outcomes,
   fee/spread/impact, turnover, exposure, withheld cases and marginal
   capacity assumptions on matched observations. Publish the eight
   fixed Alpha Survival Ladder cells and full interaction contributions
   as conditional methodology evidence, not causal effects or external
   market capacity estimates. Retain peer review/independent replication
   as an external gate; no claim of Q1/A* acceptance.

Run the actual draft check (stdlib only, no outcome or market-data access):

    python -I -S -B scripts/review_financial_study_pilot.py review-design --input scripts/fixtures/financial_study_design_draft.json

The review exposes named declaration gates. Null values are blockers.
Copy and personalize the draft in a private local workspace. If eventually
frozen, independently capture the complete file SHA-256 and pass
`--input-sha256 <actual-pin>` for the local check.
Even all local declarations met **do not authenticate an independent
timestamp, actual market rights, actual embargo or immutable custody**.
This program never opens outcomes or runs a financial study. The C1 precision
planner remains separate, and a real evaluation is gated until human
evidence exists. The time chronology here is not an exchange calendar;
the calendar digest is an input declaration only.

## Narrow original contribution and literature grid

Do not claim novelty from module count. Compare methods based on exact
information set, support, execution model, inference family and meaning of
result; use only primary published author/venue sources.

| Prior work | Established concern | QuantAI question to justify (not a novelty finding) |
|---|---|---|
| [Bailey et al., Probability of Backtest Overfitting](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253) | Candidate selection changes apparent out-of-sample strategy quality | Whether independently pinned as-known membership and costs add economically important sensitivity when candidate family is fixed |
| [Bailey and Lopez de Prado, Deflated Sharpe Ratio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551) | Selection and return distribution affect estimated Sharpe credibility | Whether gross edge disappears under causal admission and economic cost assumptions, while preserving all tests rather than cherry-picking |
| [Novy-Marx and Velikov, A Taxonomy of Anomalies and Their Trading Costs](https://doi.org/10.1093/rfs/hhv063) | Turnover and transaction-cost mitigation affect anomaly performance and capacity | A second independent, reproducible audit of information clocks, costs and fixed comparison support; do not imply previous studies omit costs |

Systematic follow-up: preregister databases/search phrase/date range,
screen papers on actual dated investable data, costs and holdout methodology;
extract the five columns above before choosing a comparison. A finance
reviewer must judge novelty and appropriate submission venue after results.

## Consent-based paired analyst economic review

The current D1 local workflow produces a verifiable Markdown or full JSON
report from the same input. The existing scorecard measures bounded native
technical criteria/time on three tasks; this narrower new protocol compares
the **same task under existing manual method and QuantAI**. It measures
incremental analyst utility, not annual revenue, willingness to pay,
production market access or accuracy on unreviewed financial records.

Invite only after explicit user approval. Candidate participant: one financial
data analyst, quant model validator, portfolio analyst or independent
econometrics researcher. Prior to any input read, confirm voluntary consent,
data owner permission for this activity, output/retention/deletion restrictions
and independent adjudicator. Obtain only local pseudonym, task IDs, active
timing/error counts and optional private qualitative feedback agreed up front;
no names/credentials/accounts/client balances in the structured record.
Review data owner's exact permission and ethical requirements with institution
or owner. Participant may decline or stop without any penalty. No outreach
has been made.

**Reviewer script (draft, not sent):** "Would you voluntarily spend 30–45
minutes comparing how you validate a small authorized return/cost report
using your usual spreadsheet/notebook and this local tool? We want to learn
what discrepancies cause a finance reviewer to reject a result, not show
that the tool outperforms you. You can decline any task, exclude sensitive
files and stop at any point. No uploads, trades or real account connection.
We would keep only the agreed task timings, adjudicated findings and your
optional comments for the agreed retention period."

### Fixed tasks and endpoints

Create two independently authorized, similarly scoped paired task instances
before the participant sees them. The independent adjudicator pins a fixed
checklist and the set of actual issues for each instance, not necessarily
fabricated or seeded defects. Agree tolerance/units, source files, start/stop
clock, corrections, active vs waiting time, excluded preprocessing and
timeout before the review. Both arms use identical prepared source and
instruction scope for a task; note the learning effect, use a prespecified
balanced task order (one manual-first, one QuantAI-first), separate tasks
and do not change truth or thresholds after seeing results.

- Task A: reconcile dated total-return support, benchmark and cash reference,
  identify conflicting dates/unsupported intervals and compare report values
  with independent calculations.
- Task B: reconcile cash-funded gross/net cost and zero-friction
  counterfactual; check fee, spread, impact, funding and withholding.
- Each arm: start when eligible prepared input/instructions are supplied,
  stop once the same defined report/checklist decision is produced, measure
  active milliseconds; no timing estimate from logs or assigned synthetic
  value. Adjudicator, not software, adjudicates truth check count, actual
  issues, missed issues and false flags from each completed arm.
- Completion, source scope mismatch, protocol deviation/retention failure:
  report but withhold paired metrics. One pair's time saved in ms is
  manual minus QuantAI; percentage is this divided by manual time. Report
  missed and false flags independently as QuantAI minus manual.
  Improvement is only a candidate when time is lower and neither error
  count increases. No arbitrary pooling across tasks or reviewer cohorts.
  Order imbalance, uncertainty, learning effect and incomplete pairs are
  limitations; a single reviewer is not a generalizable causal estimate.
- An analyst's voluntary willingness to repeat, specific task preference
  and blockers can be collected privately. Only actual consented evidence
  supports usage claims; no invented participants, customer promise, demand
  or investment advice.

Before collecting observations, retain the exact reviewer protocol document
and its independent digest. Use private observation schema
`quantai-paired-finance-review-v1`: status not_started or
locally_declared_completed; protocol_sha256; consent/rights/adjudicator each
state unknown/refused/declared_authorized plus evidence_sha256; rows containing
reviewer_id, task_id, order manual_first/quantai_first, matched_input_scope
boolean, protocol_deviation boolean, truth_check_count, true_issue_count,
manual and quantai each completed boolean, active_ms, missed and false_flags.
Incomplete arms use null metrics. No private underlying data enters the
scorecard. No unapproved observations are admitted. Copy the following empty
template to a private file, substitute the actual independently retained
reviewer protocol digest; all other gates remain unknown until independently
documented.

    {"schema":"quantai-paired-finance-review-v1","status":"not_started","protocol_sha256":null,"consent":{"state":"unknown","evidence_sha256":null},"rights":{"state":"unknown","evidence_sha256":null},"adjudicator":{"state":"unknown","evidence_sha256":null},"rows":[]}

With two independently retained actual digests:

    python -I -S -B scripts/review_financial_study_pilot.py review-pilot --input PRIVATE_OBSERVATIONS.json --input-sha256 <observations-pin> --protocol-sha256 <protocol-pin>

The script computes exact rational paired time saving only for declared
authorized complete matched pairs; separately records error counts and
order balance. Negative time saving is valid. It authenticates neither
person nor permission and withholds pooled efficacy/release authorization.
No actual observations, verified reviewers or commercial outcomes are
committed in this work.
