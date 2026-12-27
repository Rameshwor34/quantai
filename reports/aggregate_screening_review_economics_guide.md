# C4: Aggregate screening review-budget economics (research only)

Q261–Q271. This is a new **aggregate-only** descriptive analyst-workload
research profile. It does not change BTC-X's historical preregistration,
registered H3 result, graph model, test predictions, API/demo metrics or
historical artifacts. Existing corrected H3 remains a negative finding:
post-drift mean gap approximately +0.00008 and interval
[-0.00694,+0.00710] (see the [registered replay](extension_280_milestones.md)).
Unknown Elliptic label coverage and uncertain feature publication time
still prevent population-performance or operational AML claims; the original
graph study's anonymous features are not demonstrated as strictly as-issued.
No real transaction/wallet/person identifier, accusation, enforcement
decision, external sharing, model training, real-data holdout, data purchase,
broker/trading or automated actual casework is admitted.

## Actual CLI and local data boundary

    python -B scripts/review_aggregate_screening_economics.py --input scripts/fixtures/aggregate_review_economics_generated.json --input-sha256 581b64718461d191d6be11ee51d1876501d4d8b4315a568bbcb2d0d1db9fb00c

Fixture is entirely fictional, Bitcoin-like labels only, no case data.
Inputs are one declared chain, transaction-level unit, named non-identifying
aggregate batches, and integer descending score bins with known-positive,
known-negative and unknown counts. No identifiers, record-level rows, graph
inputs, wallet lookups, addresses, entity linkages or broker connections.
Maximum 50,000 entries/count in a batch, 100,000 across up to 20 batches.
Internally bounded expansion of **counts** is used solely for the existing
`policy_audit.review_weights` and `unknown_label_bounds` calculations;
it is not recovery of individuals. Uses the existing exact
`ranking_prevalence.ranking` method for class-conditional prevalence
sensitivity. No alteration of their logic or historical conventions.

A second mode accepts only separately authorized local **aggregate**
declarations with independently retained exact input, frozen protocol,
aggregate-release and rights evidence pins. These declarations are not
self-authenticating and remain retrospective; an aggregate cannot prove
feature publication or case chronology. Verify the underlying data license,
derivative permission, independent labeling, appropriate lawful/privacy
process and ethical restrictions before any actual data use. No real-data
inputs were used here. Chain-specific results cannot establish performance
on another chain, and transaction-level counts cannot identify entity-level
precision or independence. Entity grouping and cross-chain transfer remain
withheld rather than inferred or attempted. No pooling batches because
aggregate evidence cannot prove disjointness or shared sampling dependence.

## Fixed review capacity instead of oracle positive count

Set available analyst minutes, maximum review count, initial minutes per
review, and hypothetical extra handling minutes for an ultimately negative
review before seeing labels. Capacity is min(max_count, floor(minutes /
initial_minutes)). Alternatively reserve worst-case negative follow-up time
in the denominator. A score floor is frozen at issue by policy, not chosen
from observed class outcomes. Select up to capacity in descending scores
above the floor; ties at the boundary receive equal marginal review
probabilities (no actual cases identified). The comparator is a uniform
marginal random review of the **same number** from the entire cohort. No
oracle k = true positive count. Review count zero is a valid abstention;
precision is undefined without reviewed records, while known-positive
recall is zero if known positives exist and nothing is reviewed.

For bin j let counts p_j,n_j,u_j be known positive, negative and unknown,
w_j marginal selected fraction. Expected reviewed known positive mass
T = sum w_j p_j, known negative mass F = sum w_j n_j, unknown mass U =
sum w_j u_j, integer budget k = T+F+U. Known-only precision is T/(T+F)
where defined; known-positive expected recall T/P where P=sum p_j>0.
Known F1 is the ratio of expected known counts 2T/(T+F+P), withheld if
P=0, not expected F1 of actual cases. In particular no-positive support
does not yield an AP/F1/recall of zero by convention. Population
precision bounds are T/k to (T+U)/k where k>0; existing native routine
gives sharp expected recall bounds conditional on positive population
support. Report possibility that population has no positives separately.
No assignment of unknown to licit; no missing-at-random assumption.

For fixed score queue versus uniform comparator w0=k/N, use the **same**
unknown labels when comparing. Known delta in expected positives is
sum (w_j-w0)p_j. For each unknown entry in bin j, its contribution can
be 0 or w_j-w0. Sharp lower/upper expected yield differences add
u_j min(0,w_j-w0) or u_j max(0,w_j-w0), respectively. Equal budget means
negative reviewed difference is minus positive reviewed difference.
This is a fixed marginal expectation and partial-identification comparison
across compatible assignments, not a confidence interval, actual review
outcome, independent draw comparison or ranking endorsement.
Even a strictly positive lower bound would be conditional on these supplied
counts, not proof of actual operational decision quality.

## Metrics and prevalence are separate from workload

Known prevalence P/(P+N_known) and population bounds P/N to (P+U_all)/N
are distinct. Compute AP using the step-weighted precision change in recall
at the descending score thresholds, and compute trapezoidal PR area by
trapezoids through those same points with explicit origin
(recall=0, precision=1). They are not interchangeable. AP/PR area/ROC AUC
are withheld if either known class is absent, preserving explicit
insufficient-support state. No change to legacy field named PR-AUC that
historically stored average precision; the new output fields are explicit.
Illustrative 1%,5%,10%,50% target prevalences transport the *known-label*
class-conditional score histogram only, preserving its shapes and
assuming no class-conditional shift for the sensitivity. Neither the
actual unknown label prevalence nor new cohort precision is identified.
A dramatic difference between AP and trapezoids can occur at very low
prevalence; do not choose preferred integration convention after seeing
results. No causal feature, chain transfer, calibration or drift inference.

## Economic scenario arithmetic

Let h0 = initial review minutes, h1 = extra negative-review handling minutes,
c = hourly analyst cost in USD cents, a = hypothetical extra **nonlabor**
handling cost in cents for a negative review, not measured harm or
penalty. These are stipulated numbers, not market wages, case harm,
fines, advice or actual productivity. Expected negative reviews lie
in [F,F+U]. Expected total minutes in [k*h0+F*h1, k*h0+(F+U)*h1].
Modeled cost = minutes*c/60 + a*expected_negative_reviews.
A reviewed negative label is not by itself proof an actual review was
incorrect or unnecessary; the extra cost is one illustrative handling
scenario only. Do not monetize actual rights, risks or social harm.

Expected cost per expected positive review is the ratio of expectations
with endpoints correlated under all-unknown-positive vs all-unknown-negative
assignment. With zero expected positives in a compatible assignment,
the corresponding ratio is undefined, not zero or a fabricated cap.
No inference that a review generates financial benefit. Wage/nonlabor
costs and budgets must be prospectively chosen and independently measured
before any actual productivity claim. The equal-count score vs random
cost difference under shared labels equals minus the paired positive
yield difference times (h1*c/60+a), so delta extrema cannot be obtained
by subtracting arbitrary independent cost intervals.

Expected time endpoints differ from a realized review queue. Report whether
the expected upper bound breaches budget and separately the conservative
*k*(h0+h1)* all-negative realized capacity cap. This latter bound may be
loose; reserving it is an explicit planning choice, not measured analyst
capacity. A human reviewer must assess uncertainty, fairness, false-positive
harms and permitted workflow independently; no automated sanctions,
blocking, adverse account action, person/identity decision or illegal
monitoring is implemented.

## Independent generated oracle

Fictional mixed batch bins: 9000 bp [1 pos,1 neg,0 unk], 8000 [0,1,2],
4000 [1,2,1]. Total 9, known labels 6, P=2. Known prevalence 1/3,
population prevalence range 2/9 to 5/9. Known score AP = 5/12; trapezoid
through explicit origin = 13/24, ROC AUC 9/16. At assumed 1% prevalence the
same known class shapes give AP 301/20200 (~0.0149) despite unchanged ROC
AUC; this is not actual detection quality.

60 available minutes, initial 10, extra negative 5, reserve all followups,
max 3 and score floor 7000 => budget 3. Weights 1,1/3,0 across bins.
Expected reviewed known positive 1, known negative 4/3, unknown 2/3.
Known precision 3/7, expected known recall 1/2; all-population precision
between 1/3 and 5/9. Known F1 ratio 6/13. Random weight 1/3 in each bin.
Enumerating all eight assignments of the three synthetic unknown labels
gives *same-assignment* expected positive-review improvement interval
[0,1/3], not strictly positive across all assignments.

Stipulate c=6000 cents/hour and a=300 cents, not actual rates.
Initial 30 minutes; expected total minutes [110/3,40].
Modeled total cost in cents [12200/3,4600] (approximately $40.67–46.00).
Shared-label modeled cost delta vs same-count random [-800/3,0] cents.
No guaranteed strict saving; no actual analyst or model evaluation.

Second fixture no known positives: AP, PR area, known recall and known F1
withheld. Third fixture all scores below threshold: no reviews, precision
and positive-cost ratios undefined; known-positive recall zero with
positive support. Separate fictional initial-only capacity setting
correctly identifies expected workload overrun and conservative
all-negative capacity warning. Actual CLI, independent hand AP/trapezoid,
enumeration of 8 fictional shared assignments and scope/abstention checks
passed; Ruff clean. No new project test suite.

Q264/265/266 bounded profile implemented, not a change to legacy protocol.
Q261–263, 267–271 remain partly or externally blocked: rights-cleared
label annotations, independently established issue-time feature lineage,
new prospective cohort, entity grouping and multi-chain transfer, actual
analyst timing/handling and evaluation consent not obtained. Negative
historical results remain intact; this arithmetic is a research
instrument, not an operational AML system.
