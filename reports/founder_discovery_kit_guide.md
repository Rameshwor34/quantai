# QuantAI founder discovery kit: validate the problem before building more features

## Three candidate segments, free discovery channels, and bounded pilot asks

These channels were checked against public official documentation. They are
potential places to learn, not a list of actual prospects, buying intent,
verified leads or permission to post/promote. No messages were sent and no
individuals were scraped. Participation, posting and collaboration are subject
to current channel rules; do not treat a community as an unsolicited lead list.

| Candidate problem hypothesis | Official community channel | Existing scope and pilot |
|---|---|---|
| A small quantitative research team needs another check of paired returns before a research decision. | [QuantConnect forum](https://www.quantconnect.com/docs/v2/cloud-platform/community/forum) and [code of conduct](https://www.quantconnect.com/codeofconduct). | QuantConnect documents discussions and research assistance, not an invitation to advertise. Ask an independently authorized reviewer whether separately exported strategy and benchmark daily returns can be reconciled with explicit gross/net assumptions, missingness and turnover sensitivity. |
| A financial ML lab needs an auditable common-support review of probabilistic forecast exports. | [MLflow community](https://mlflow.org/docs/latest/community/) (project contribution and Slack channels). | [MLflow evaluation](https://mlflow.org/docs/latest/ml/evaluation/) already supports model metrics. QuantAI's narrow complementary pilot is a local second checker on explicit issue, target and label-availability clocks, fixed horizons, paired baseline and model coverage. |
| Financial open-source engineering/research teams need reproducible reconciliation evidence from another implementation. | [FINOS engagement](https://community.finos.org/docs/journey/engage/) and [contribution guidance](https://community.finos.org/docs/journey/participate/). FINOS states that joining existing open-source projects does not require paid membership; new contributions have a separate member sponsorship requirement. | Evaluate the reported executed-fill ledger checker against a generated spot ledger and independently declared opening/closing snapshots. No brokerage connection, execution or claim of accounting certification. Review scope with the relevant working group only if separately authorized. |

This does not assert competitors lack these features, that all third-party
accounts/features are free, or that community members have funds or demand.
The no-cost path is to run the existing local generated workflow, inspect
current public information, and defer any paid services, hosting or data
until justified and explicitly approved.

## Discovery sequence: eight acceptance requirements

1. **Separate hypothesis from permission.** Start with a single workflow and
   the problem it might solve. Read the community rules; the founder must
   specifically approve any proposed external contact. Neither a public
   channel nor a pseudonymous register entry is a lead.
2. **Voluntary interview before trial.** Ask whether the reviewer may talk
   about the workflow in non-confidential terms. Record only an opaque local
   case number; don't record their name, email, firm, screenshots, customer
   files or free-text private account details in this register.
3. **Elicit counterevidence.** Ask: what decision currently needs a second
   check? When did it last matter? Which input columns or clock conventions
   made it hard? Which tool already solves it? If it is already solved or
   outside supported formats, stop. Do not manufacture demand.
4. **Check authorization and constraints first.** Review the committed
   source's actual license status (see source-rights review), data terms,
   local-only privacy arrangement and voluntary observer consent before
   claiming an agreed pilot. A public repository or MIT metadata label
   alone does not confer a commercial grant. If uncertain, postpone
   external shipment or any actual dataset use; generated fixtures remain
   a local-only exercise. No participant data were gathered for this kit.
5. **Prespecify the pilot.** Use
   [independent quant pilot scorecard](independent_quant_pilot_scorecard_guide.md):
   pin the agreed source, options, minimum support and elapsed-time cap
   before any trial. Use paired gross/net daily returns and benchmark;
   clock-aligned binary forecast labels with common support; or reported
   spot fills plus separately asserted opening and closing snapshots.
   Pick a single relevant workflow, not a positive-return target.
6. **Demand reproducible evidence.** Run the native tool on eligible local
   data; independently recompute its receipt. Record an observed duration
   only if measured by an authorized observer under the frozen protocol.
   Unknown observations or a generated exercise never prove human time,
   task acceptance or savings. A failed or refused trial is not a completion.
7. **Review with the participant; distinguish evidence levels.** In a
   separately authorized real pilot, ask whether this particular output is
   useful for the original decision, what breaks, and what they would
   require next. A self-reported affirmative response is not verified
   independence, buyer authority, a signed agreement or paid adoption.
   Don't claim willingness to pay, valuation, customer count or revenue
   from charts or even a successful technical trial.
8. **Preserve constraints and stop conditions.** Use the offline register
   below to preserve mutually exclusive highest stage counts. Missing,
   refused, or unproven stages block later claims. Any newly proposed
   pricing, contract, release, public sharing or actual orders is outside
   this kit. A failed problem hypothesis is useful: prioritize fixes only
   with specific reproducible evidence and pause unsupported segments.

## Proposed outreach text for founder approval only (not sent)

> Hi, I'm Rameshwor, a Computer Engineering student in Nepal. I'm building
> QuantAI, a local research validation project, rather than a trading signal
> or execution service. I'm trying to understand whether independent checks
> of [paired returns / probabilistic forecasts / reported ledger balances]
> solve a meaningful problem for teams like yours. Would a short voluntary
> conversation about your existing workflow, without any private data,
> be useful? I have a generated example we can evaluate locally if there is
> a clear fit and the necessary permissions. I'm interested in what is
> already solved and what would make a second checker worth using, not in
> asking for an investment or promising better returns.

Tailor one bracketed workflow to a single consenting audience, not mass
posting. Check channel rules before sharing the draft. Do not send or offer
an actual source package or private dataset until separately approved and
source/data rights are reviewed. There is no automatic messaging.

## Local register and generated exercise

Use a private location outside the checkout, or ignored local artifacts.
Input schema is strict JSON, at most 64 cases and 128 KiB, no notes or
personal identifiers. Case IDs are locally assigned C0001 through C9999
and unique; they do not identify people. Segment-workflow pairs:
quant_research/strategy, financial_ml/forecast, financial_open_source/ledger.

Example local input:

    {"schema":"quantai-founder-discovery-register-v1","mode":"generated_hypothetical","cases":[{"case":"C0001","segment":"quant_research","workflow":"strategy","steps":{"permission_to_interview":"confirmed_declared","problem_confirmed":"unknown","pilot_scope_agreed":"unknown","local_trial_completed":"unknown","reviewer_acceptance_declared":"unknown"},"gates":{"source_license_review":"not_applicable_generated","dataset_rights_review":"not_applicable_generated","privacy_agreement":"not_applicable_generated","voluntary_observer_consent":"not_applicable_generated"}}]}

The generated mode uses invented status labels only; they are not observed
people. The alternative authorized_pseudonymous_declarations mode is reserved
for separately authorized observer assertions; gates must be confirmed_declared
before a claimed pilot agreement. Allowed real declaration states are
confirmed_declared, refused_declared, unknown. Unknown or refused stages
cannot support later stages. Keep corroborating evidence privately with
permission and do not upload it to this tool: the register deliberately never
turns a declaration into an independently verified customer or buyer.

With the existing runtime and an independent SHA-256 for the exact input:

    python -I -S -B scripts/run_founder_discovery_register.py create --source <private-register.json> --source-sha256 <pin> --directory <fresh-output>

Retain the new report digest separately. Recompute:

    python -I -S -B scripts/run_founder_discovery_register.py verify --source <private-register.json> --source-sha256 <pin> --directory <existing-output> --expected-summary-sha256 <report-pin>

Output: local deterministic JSON and static HTML, no row IDs, segment
breakdowns, private notes, source digests, exact dates or metrics. Generated
stage counts are visible; actual declaration sample counts under five are
withheld, and all actual stage cells are withheld together when any nonzero
cell has fewer than five cases. This simple conservative suppression does not
guarantee anonymity or protect against differencing multiple released
snapshots; no external publication is authorized. No overall success score
or calculated conversion rate. No actual verified leads, buyers or customers
can be established by this register, even when all self-declared stages pass.
Use source rights and pilot scorecard evidence separately; exact summary
recomposition authenticates bytes, not declarations or buying intent.
