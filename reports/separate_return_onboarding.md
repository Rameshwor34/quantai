# Separate dated-return export onboarding to a native SDK job (M2065–2072)

This neutral local format is for a quant team with **two already computed daily return exports**, not a combined native file and not historical NAV/equity curves. The existing paired-return validator requires an already aligned date,strategy_return,benchmark_return CSV; the equity-curve adapter computes returns from paired NAV levels. This intake fills the narrower interoperability gap of onboarding independently exported daily strategy/benchmark return series using a separately supplied exact expected-date ledger. It reuses native number/date/paired parsing, native redacted schema preflight and the existing SDK job spec. It does not derive returns, fit a model, adjust costs or flows, connect to a broker, download market data or validate investment performance.

## Inputs and strict scope

Four separate local regular files with independently recorded lowercase SHA-256 pins:

1. Strategy CSV exact header `date,daily_simple_return`, or `date,daily_simple_return,turnover` only when measured one-way turnover is explicitly declared. Each row contains one complete ISO date label, a daily simple fraction, and when applicable a one-way notional turnover fraction of start NAV.
2. Benchmark CSV exact header `date,daily_simple_return`. No turnover column. Same dates, order and declared units.
3. Expected-date CSV exact header `date`, sorted unique labels. Calendar_daily requires every consecutive UTC date from first through last. Business_daily requires only weekdays; caller's explicit supplied weekday sessions may omit a weekday, counted in the receipt as an omitted nominal weekday, not a verified exchange holiday. Every expected ledger date must exactly equal both strategy and benchmark's label in the same position. Missing/extra/duplicate/out-of-order/one-side-only dates block the entire onboarding. No sorting, aggregation, forward-fill, zero-fill, intersection, nearest-date alignment, trimming or silently replacing omitted observations.
4. Exact declaration JSON schema `quantai-separate-dated-return-onboarding-v1`; see generated config fixture. Strategy and benchmark basis must be the same gross or net. Both fee-basis declarations must explicitly agree with the common basis: gross_before_reported_costs or net_after_reported_costs. Both external-cash-flow declarations must agree: none_declared or already_source_adjusted_as_declared. This describes the upstream author's return convention only; it does not verify equal realized costs, absence of flows, or that source adjustments are correct. No fee/flow observations are constructed. Return units must be daily_simple_fraction, not percent or log return. Date label semantics must be utc_date_label_not_observation_timestamp with timezone UTC. This restricted version deliberately rejects local-session timestamps, offsets, time-of-day or ambiguous clock conversions. If your export labels represent a different local exchange session rather than an explicit UTC date label, prepare a separately reviewed conversion outside this utility; it will not guess or convert.

Calendar policy must be complete_utc_calendar_daily or caller_declared_weekday_sessions as appropriate for the declared native clock. Strategy turnover must be not_provided or measured_one_way_notional_fraction_of_start_nav. Source authorization must be user_owned_or_authorized as a caller assertion; unknown rights block generation. No source rights or ownership authenticity is established.

Every input is bounded restricted ASCII with consistent LF or CRLF; exact number syntax/domain/finiteness and non-underflow checked by the existing native parser. The final paired native CSV uses LF, original ordered ISO dates and exact original numerical tokens without conversion, rounding, percent scaling or creating a return from a NAV. The final native parser must admit the exact resulting paired data. Source bytes remain unmodified.

## Fresh local outputs and explicit later validation

The tool prepares a fresh private local directory (within ignored artifacts if inside checkout) with exactly five files:
- paired-returns.txt: private normalized native CSV; retains source return and turnover values.
- strategy-preflight-metadata.json: exact existing native schema preflight declaration (family, rights declaration, basis, clock).
- preflight.json: independently computed native parser diagnostic receipt; no actual native validation/scoring.
- job-spec.json: one explicit strategy preflight_then_native, redacted_only SDK job, exact normalized and metadata pins.
- onboarding-receipt.json: completion marker written last; four original source commitments, exact output artifact digests/lengths, matching date count, declared convention and nominal omitted weekday count. No original dates/returns in the completion receipt.

No automatic native job run. It takes a separately invoked, explicit existing SDK runner to compute the generated job. Schema preflight is not approval, actual independent validation, rights clearance or model-performance evidence. The four exact original input pins and onboarding receipt pin are needed for exact recomposition/readback verification. Directory is new only, no replacement or deletion; partial absence of onboarding-receipt.json is not completion. Original source data is not copied except the normalized private paired CSV. Digest commitments can identify private data; never treat the local output as cleared for public sharing.

## Local commands

```text
python scripts/onboard_separate_daily_returns.py --strategy <strategy.txt> --strategy-sha256 <pin> --benchmark <benchmark.txt> --benchmark-sha256 <pin> --calendar <expected-dates.txt> --calendar-sha256 <pin> --config <declarations.json> --config-sha256 <pin> --output-dir artifacts/private-onboarding-one
```

Re-run with identical arguments and `--verify-onboarding-sha256 <independently-recorded-onboarding-pin>` to verify original exact inputs, fresh-directory inventory and output bytes, without launching any native scoring. By design no upload, network, auto alignment, model call or payment occurs.

When deliberately ready to run local descriptive validation:

```text
python scripts/run_sdk_local_jobs.py --manifest artifacts/private-onboarding-one/job-spec.json --manifest-sha256 <independent-job-spec-pin> --output-dir artifacts/private-job-one
```

Use the existing job verifier with `--verify-completion-sha256 <recorded-job-completion-pin>` on that output for exact native replay. Native output remains redacted by this generated job spec; it retains the native receipt digest commitment without writing private native aggregate values.

## Generated actual end-to-end evidence

Four new generated-only sample fixtures in tests/fixtures, matching 4 explicit weekday sessions with one caller-ledger omitted weekday and gross/flow-none/optional measured turnover declarations:
- separate_return_strategy_synthetic.txt SHA-256 `9209d0b02f00474908827603c6449e2f7d48d0e715002b9b30601e2316680aab`
- separate_return_benchmark_synthetic.txt `92cca76a555b0301b91c92671f269371e4bdd905b1798c78a9308a2e2655a59f`
- separate_return_expected_dates_synthetic.txt `7442e4beb63f7d14614a8c839a4af72fac870067f201de8459cbf046ead7e206`
- separate_return_config_synthetic.json `42e27926e41208bf4bc445c1c5045691c22df71cdca77ebfa2e3ea49fab12623`

Two actual CLI preparations produced five exact matching output files, independently pinned verification succeeded:
- paired CSV 154B `45c2e2625d9b34da22ef10dbfefb2a1d8713ebde057a15b2f08e824bfcb61720`
- metadata 186B `94134f7a455997bb91551e12ad552d1dc77f16c6a57fe87c02e7335cbe6e584a`
- job manifest 413B `adbd4139b489782605df41c137c8180ca39eb2a3e9410ef44fc43218b087fbbd`
- preflight 1122B `8325f59bc93ee57fa74d2f757c13a64a3deb923025b46438ab56e58e03c4b3f6`
- onboarding completion 2387B `496bf4647530166d7e7c67fa37202ce93a0254c6846d901b248cc6d2349125ce`.

After separately executing each generated native SDK job, both exact native replay verifiers succeeded; native receipt commitment `14555def4e968b6a6cf4e2dec08796ab82e61852207ea4a201944a93cda6fd90`, redacted SDK job completion `dd4b4db40d5d0978d80df2314dbc2e3edc81c9deb95e5cacec91cc6d5a50cad0`. The job's preflight bytes matched onboarding's prior parser-only receipt. No real data, returns outcome, customer evidence, trade or cost claim.

36 focused generated tests passed, Ruff clean. Controls include missing/extra/duplicate/misaligned dates, malformed date and numeric tokens, underflow/percent/NaN, turnover errors, incompatible basis/fee/cash-flow/UTC/source authorization, calendar gaps, no native scoring during onboarding, socket refusal, no overwrite and repinned replay mismatch.

## Eight acceptance milestones

1. Four independent bounded input pins and exact neutral source/metadata contracts: reproducible local input onboarding.
2. Native numerical and daily date-domain validation, preserved numeric text: avoid implicit conversion and numeric drift.
3. Strict explicit expected-date ledger and identical ordered source labels; detect missing/duplicate/extra dates without intersection.
4. Explicit UTC label/not-timestamp and caller calendar semantics; nominal gaps disclosed, no holiday inference.
5. Explicit compatible daily-simple, cash-flow, gross/net, fee and measured-turnover conventions; no guessed adjustments.
6. Exact normalized native source and independent parser-only preflight plus ready explicit redacted SDK job manifest, no scoring during intake.
7. Fresh completion-last no-overwrite local output and independent exact inventory verification; preserve original source identity and privacy.
8. Generated native replay parity, hostile controls and actual repeated five-file CLI output plus two exact SDK job verifications.

For a direct descriptive review of mutually date-matched independent returns (including explicit percent conversion), see the [separate return integration bridge](separate_return_integration_guide.md). This onboarding path instead strictly requires a separately pinned expected date ledger, simple-fraction original tokens, explicit calendar/fee/flow conventions, and no score until a separately invoked native job. Neither tool independently verifies source rights or venue calendar.
