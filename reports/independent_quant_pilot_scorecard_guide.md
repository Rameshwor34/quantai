# Independent quant validation: local buyer-pilot playbook

## Positioning and candidate workflows

The commercial roadmap prioritizes independent quantitative validation over
stock selection. This focused pilot asks a prospective quant lab, research
team or fund whether three bounded local tasks actually fit their workflows.
It is not outreach, a buyer commitment, real adoption, valuation, production
approval, alpha claim or financial advice. All three can be rehearsed using
the existing project and generated example inputs without a subscription,
paid feed, external API or execution account. No actual prospective
participants have been contacted or measured.

Current official product documentation reviewed for scope comparison:

- [QuantConnect backtest results](https://www.quantconnect.com/docs/v2/local-platform/backtesting/results)
  documents equity/benchmark results, fees, statistics and trade fills.
  QuantAI's candidate task is a second, bounded checker of a separately
  supplied paired return series and its declared cost assumptions, not a
  replacement for an execution/backtesting engine.
- [MLflow classic ML model evaluation](https://www.mlflow.org/docs/latest/ml/evaluation/)
  documents classifier metrics and probability-based evaluation.
  QuantAI's candidate task emphasizes an explicit issue/target/label cutoff,
  paired model/baseline support and descriptive uncertainty on supplied
  forecasts. This is a proposed fit, not a claim MLflow lacks timing controls.
- [Interactive Brokers Activity Statement FAQ](https://www.interactivebrokers.com/support/faq/content/find-transaction-trade-history-27290344)
  documents exported account activity including positions, cash and trades.
  QuantAI's bounded ledger checker reconciles separately asserted opening and
  closing cash/inventory against reported fills; it is not a broker adapter,
  accounting replacement, authentication of exports or verified completeness.

These are verifiable documented scopes, not claims of product superiority,
competitor feature absence, free competitor access or pricing. The local
pilot makes no calls to these services and contacts nobody.

## Prespecify three tasks and eight acceptance requirements

1. Obtain actual authorization for the data and reviewer, agree local-only
   privacy handling, and confirm voluntary observer consent before accessing
   inputs. Unknown or refused rights/privacy/consent blocks source reads.
   No customer names, credentials, order interfaces or real-time trading.
2. Confirm format and domain eligibility separately for each task. Unknown
   is not an eligible workload. Record blocked/not attempted as such;
   do not manufacture receipts. Native validation rejects unsupported input.
3. Freeze a local protocol before any trial. Each task has a source basename
   and independent source digest, explicit native options, technical
   thresholds and maximum acceptance elapsed milliseconds. Record the
   protocol pin separately before starting. The collector verifies linkage,
   not independently authenticated freeze chronology.
4. Paired return validation: use daily paired strategy/benchmark returns,
   explicit gross/net and calendar choice. Prespecify minimum observations,
   maximum nominal unobserved slots, and whether cost sensitivity is required
   (gross returns with measured turnover). Nominal slots do not establish
   exchange-holiday coverage. Do not demand positive returns or alpha.
5. Binary probabilistic forecast validation: supply model and baseline
   probabilities with issue, target and label-availability clocks, fixed
   horizon, as-of cutoff and block length. Prespecify minimum joint eligible
   labels, joint-coverage bps, minimum issue clusters and whether native
   descriptive uncertainty is required. Compare like support, not
   performance win thresholds; external timestamps/labels remain asserted.
6. Executed-fill reconciliation: use a permitted, separate offline spot
   ledger with exact opening/closing cash and holdings, reported fills,
   fees and exact currency/unit declarations. Prespecify a minimum fill
   count; require exact cash/inventory conservation and matched declared
   snapshots. No real execution, inferred fills or completeness claims.
7. Agree a maximum elapsed task budget BEFORE attempting each workflow;
   define clock start as receipt of the eligible prepared source + frozen
   instructions, end after the observer completes native receipt creation
   and its independent local verification. If including manual conversion
   work, record that as a separately agreed scope in the private protocol
   documentation before starting, not as invented or backfilled time.
   A local observer records measured elapsed milliseconds or null; do not
   infer time from tool logs or estimate. Missing, over-budget, blocked or
   ineligible time does not prove task acceptance. Generated assigned times
   are arithmetic controls, not measured humans or hours saved.
8. Recompute exact native receipt from original pinned inputs locally and
   preserve a categorical scorecard. The scorecard reports each criterion
   met/not met or not proven, independently of other tasks; no pooled score.
   Actual observer declarations, receipt matching and threshold compliance
   are still not independently authenticated buyer acceptance or commercial
   release approval. Resolve missing evidence privately and freeze a new
   protocol if changing thresholds; do not rewrite the first result.

## Local generated packet

With the existing project runtime, create a fresh generated packet directory
outside checkout or in ignored artifacts. The application uses existing
native fixtures, computes same-runtime receipt bytes, and writes its
protocol before generated outcomes. It does not simulate a person's
elapsed time measurement: the sample strategy/ledger values are assigned
and the forecast time is deliberately absent.

    python -I -S -B scripts/run_buyer_pilot_scorecard.py prepare-demo --directory <fresh-generated-packet>

Record the returned protocol and observations SHA-256 separately, then:

    python -I -S -B scripts/run_buyer_pilot_scorecard.py create --directory <fresh-output> --protocol <packet/protocol.json> --protocol-sha256 <protocol-pin> --observations <packet/observations.json> --observations-sha256 <observer-pin>

For independently authorized local evaluation later, keep all source,
protocol, observer and native receipt files in one private local sibling
directory (outside source checkout or ignored data/artifacts), reject
symlinks/unsafe names, record exact pins separately, and use the same
schema as the generated packet. Change protocol mode to
authorized_local_observer; observations mode must match, observer_mode
observer_declared_authorized_unverified, rights_gate and privacy_gate
declared_authorized_local only if explicitly authorized, otherwise unknown
or not_authorized; observer_consent_gate declared_voluntary_observer_consent
only if explicitly confirmed, otherwise unknown or not_authorized.
For each task eligibility is eligible_declared, unknown or ineligible;
status completed, blocked or not_attempted. Completed task supplies native
receipt basename/pin and optional measured elapsed_ms; uncompleted task
must not claim a receipt, not_attempted has null elapsed. The tool will not
access source if unconfirmed gates/eligibility or uncompleted task.
A completed native criterion failure remains a valid negative outcome.
Do not use real customer data in the generated exercise.

Generate and independently verify native receipts using the repository's
scripts/validate_external_strategy.py, scripts/validate_external_forecasts.py,
and scripts/intake_executed_fills.py. Use their help and native guides;
retain exact source/options/receipt pins, never pass a broker account or an
order request. Native floating-point receipt bytes must be compatible with
the current runtime; never silently reseal prior receipts on a different
platform. Source permission and measured observer task completion are
separate from native arithmetic.

Record the scorecard SHA-256, then verify with:

    python -I -S -B scripts/run_buyer_pilot_scorecard.py verify --directory <existing-output> --expected-scorecard-sha256 <recorded-pin> --protocol <packet/protocol.json> --protocol-sha256 <protocol-pin> --observations <packet/observations.json> --observations-sha256 <observer-pin>

Output is static local HTML plus exact machine receipt, no raw source
identifiers, financial metrics, timestamps, actual elapsed values or
probabilities. The JSON retains protocol/observer digest commitments;
HTML omits them. Keep both local. The receipt is written last, no overwrite,
verify exact inventory and all admitted native sources again; preserve
partial outputs for local diagnosis and retry into fresh output.
There is no automatic external shipment or outreach.

The actual generated reference exercises the three native arithmetic
paths; all technical criteria pass for the deliberately small examples,
but the forecast elapsed value is missing and the other times are assigned.
All three actual task acceptance flags remain not established. This
is a test of reproducible behavior only; there are no actual observers,
no measured customer success or validated business traction.
