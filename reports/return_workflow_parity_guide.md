# Shared separate-return workflow parity and routing contract

The two existing separate-return tools are **complementary**, not two
independent financial validators. Both ultimately use the same native
paired-return arithmetic. This new local tool exercises their overlapping
input domain without changing either source implementation or any
historical receipt schema.

## Use the correct workflow

| Feature | Direct separate-return bridge | Caller-ledger onboarding |
|---|---|---|
| Neutral export header | date,daily_return | date,daily_simple_return |
| Lexical input | Fixed decimal text, optional explicitly declared percentage scaling | Native fraction syntax includes exponents; preserves numeric tokens |
| Date support | Exact equality of two export dates; reports mismatch counts, withholds native | Exact ordered equality with separate caller-pinned ledger; mismatch refuses preparation |
| Calendar | Native observed nominal business/calendar slots, no independently expected ledger | Business caller-declared weekday sessions; calendar_daily requires every consecutive date |
| Declared conventions | Same gross/net and currency code, daily simple convention, no adjustment | Same gross/net, explicit fee and flow conventions, UTC date labels; no currency declaration |
| Turnover | Optional measured fraction or percent; native sensitivity on gross only | Optional measured fraction only; prepared job will use native sensitivity when separately invoked |
| Processing | Immediately native descriptive metrics and independent exact SDK verification | Parser-only preflight and explicit job manifest; no native scoring until later invocation |
| Outputs | Private aggregate report and native receipt; redacted summary; no paired CSV copied | Private paired CSV and metadata, preflight and redacted-only native job spec; local only |

The [direct bridge](separate_return_integration_guide.md) is convenient
when only mutually matched independent exports are needed for a second
check, including explicitly declared percentage fields. The
[caller-ledger onboarding](separate_return_onboarding.md) is stronger
for explicit expected-date scope, preserves original numeric tokens,
and prepares a reproducible job for later deliberate scoring. Neither
verifies a real exchange calendar, equivalent economic exposure, flow
or fee authenticity, information availability, real customer data rights
or actual investment skill. Do not use a permissive feature of one
workflow to silently reinterpret a different input policy.

## Eight shared parity acceptance requirements

1. Publish a machine-readable common subset contract, not a third
   financial model. Use the onboarding neutral input headers and a
   separately pinned date ledger. Shared values are simple **fractions**
   with fixed decimal tokens only, explicit UTC date labels (not
   observation times), common declared currency, gross/net basis and
   matching fee convention. Require external cash flows none_declared
   in this intersection, not the broader already-source-adjusted option.
2. Independently pin all four local files and require declared generated
   or separately authorized local scope before reading the source.
   No rights verification or external transfer. Map explicit common
   declarations to both existing schemas. The generated example is
   local invented input; the onboarding's caller rights assertion is
   not independent clearance.
3. Map only neutral header and line-ending framing for the direct
   adapter, preserving original fixed decimal numeric tokens at the
   adapter boundary. Reject exponent notation from the shared subset
   even though native onboarding alone accepts it. Never convert
   percent to fraction implicitly for the ledger path. A shared
   fixed-point representation with trailing zeros may later be
   canonicalized by the native direct adapter.
4. Use the existing caller-ledger onboarding parser, exact ordered
   three-file support and calendar policy. Compare with the direct
   parser's admitted paired data. If parsed dates, strategy, benchmark
   or turnover values differ, refuse parity before scoring. No dropped
   rows, sorting, guessed holidays, cash-flow adjustments or rounding
   to get a passing comparison.
5. Confirm onboarding completion explicitly has no native dispatch. In
   this *separate parity command* deliberately run its generated native
   SDK job in private scratch and verify the exact redacted job output
   and native receipt commitment. Independently re-run the native SDK
   from its paired source; confirm the job's native commitment matches.
6. Actually run the complete direct bridge on the header-mapped input
   through its own declaration and native SDK verification. Compare
   all native descriptive fields (declarations, coverage, strategy,
   benchmark, paired, cost sensitivity, scope, provenance, limitations)
   using exact canonical JSON equality. Report parsed observations,
   paired **byte** equality and native **receipt byte** equality as
   separate facts. Native input digest and content commitment are not
   metrics; if original lexical tokens differ, the exact input/receipt
   digests can differ while native descriptive fields remain identical.
7. Demonstrate explicit gross/turnover five-scenario status, net-withheld
   and no-turnover-withheld tests. Document calendar and flow exceptions,
   generated and private data boundaries. No model, broker, new
   backtest or independent performance claim; same native arithmetic
   is deliberately exercised through both paths.
8. Produce only a redacted local JSON/HTML comparison and a separate
   PRIVATE proof binding original source, mapped configuration, both
   paired/native digests, onboarding job completion and exact descriptive
   field digest. No raw paired data or metrics are written to the
   retained output directory. Local scratch is used for complete native
   paths and then removed. Fresh outputs, exact no-overwrite independent
   recomposition and hostile scope/ledger/input tests. Existing tools
   and historic fixtures remain unchanged.

## Shared generated fixture and use

The common neutral config is explicitly restricted:

    {"schema":"quantai-shared-separate-return-parity-v1","mode":"generated_fixture","source_authorization":"generated_only_no_human","basis":"gross","currency":"USD","clock":"business_daily","calendar_policy":"caller_declared_weekday_sessions","fee_basis":"gross_before_reported_costs","external_cash_flows":"none_declared","date_label_semantics":"utc_date_label_not_observation_timestamp","timezone":"UTC","return_units":"daily_simple_fraction","turnover":"measured_one_way_notional_fraction_of_start_nav"}

The source strategy and benchmark share the same exact date ledger.
For a **generated** canonical fixed-fraction version of the existing
four-session example (not a rewrite of the original exponent fixture):

    date,daily_simple_return,turnover
    2026-01-02,0.01,0.1
    2026-01-05,-0.02,0.2
    2026-01-07,0,0
    2026-01-08,0.03,0.15

    date,daily_simple_return
    2026-01-02,0.002
    2026-01-05,0.001
    2026-01-07,-0.005
    2026-01-08,0.01

    date
    2026-01-02
    2026-01-05
    2026-01-07
    2026-01-08

Canonical fixed tokens produce identical paired bytes and native
receipt bytes in both paths. A separately supplied generated lexical
variant with 0.0100, 0.10 and -0.0/0.00 has the same parsed observations
and exact same full native descriptive field payload but different
paired/receipt identities. The original exponent fixture remains
admitted by onboarding only, not this common contract. The actual
shared parity witness has four matched observations, one nominal
unobserved weekday, five native cost scenarios; no expected return or
historical market claim.

Inspect the common contract:

    python -I -S -B scripts/compare_return_workflows.py describe

Use the real existing project runtime, separately pin each local
source/config, then:

    python -I -S -B scripts/compare_return_workflows.py create --directory <fresh-output> --strategy <source.txt> --strategy-sha256 <pin> --benchmark <source.txt> --benchmark-sha256 <pin> --ledger <dates.txt> --ledger-sha256 <pin> --config <config.json> --config-sha256 <pin>

Use verify with identical inputs and --expected-private-proof-sha256
<independently recorded pin>. The output includes neither normalized
paired file nor native metric values; inspect the original appropriate
workflow when those private aggregates or job artifacts are actually
needed. Any out-of-intersection source should use the specific standalone
tool only when its own explicit requirements hold; do not reinterpret
source bytes or infer missing scope to force parity.

No external data transfer, account, fee, deployment, customer validation
or security/legal/commercial clearance.
