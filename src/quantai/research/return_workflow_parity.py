"""Shared intersection of the direct bridge and caller-ledger onboarding; no adapter rewrites."""
from __future__ import annotations

import re
import tempfile
from html import escape
from pathlib import Path

from quantai import local_validation_sdk as sdk
from quantai import sdk_local_jobs as jobs
from quantai.paper.model import canonical, strict_json
from quantai.research import external_strategy_validation as native
from quantai.research import private_validation_project as paths
from quantai.research import separate_return_integration as direct
from quantai.research import separate_return_onboarding as onboarding
from quantai.research.external_strategy_validation import write_receipt

SCHEMA="quantai-shared-separate-return-parity-v1"
REPORT="quantai-separate-return-workflow-parity-v1"
JSON="workflow-parity.json"
HTML="workflow-parity.html"
PROOF="PRIVATE-workflow-parity-proof.json"
MAX_CONFIG=8192
MAX_OUTPUT=128*1024
AUTH=dict.fromkeys(("independent_performance_validation","source_authenticity","rights_verified",
                    "commercial_release","external_sharing","actual_customer_acceptance","actual_orders"),False)
METRIC_FIELDS=("schema","scope","declarations","coverage","strategy","benchmark","paired",
               "cost_sensitivity","provenance","limitations")
LIMITS=(
    "Intersection only: daily simple fractions in restricted fixed decimal syntax, common basis/currency and caller-declared UTC date ledger; no external flows declared.",
    "The direct bridge accepts explicit percent scaling and normalizes decimal tokens; the ledger intake accepts native exponent syntax and preserves original tokens. These broader domains are not interchangeable.",
    "Direct validation does not require an expected date ledger. The shared path does; calendar_daily requires every consecutive date, weekday omissions remain caller declarations.",
    "The ledger intake is preparation-only. This explicit parity command separately invokes native descriptive scoring on the admitted paired bytes for both paths; it changes neither existing workflow.",
    "Identical parsed observations and native descriptive fields can coexist with different exact paired bytes and native receipt identity. Compare all metric fields without pretending input-digest equality.",
    "No real customer evidence, benchmark authenticity, fees/flow accuracy, calendar verification, market performance, source transfer or actual trade is established.",
)


def _must(ok,message):
    if not ok:
        raise ValueError(message)


def contract():
    return {"schema":SCHEMA,"strategy_header":"date,daily_simple_return or date,daily_simple_return,turnover",
            "benchmark_header":"date,daily_simple_return","ledger_header":"date","return_units":"daily_simple_fraction",
            "lexical":"fixed base-10 decimal tokens only (intersection of direct and onboarding), no exponent",
            "date_semantics":"utc_date_label_not_observation_timestamp","timezone":"UTC",
            "calendar_policies":["caller_declared_weekday_sessions","complete_utc_calendar_daily"],
            "basis":["gross","net"],"external_cash_flows":"none_declared",
            "turnover":["not_provided","measured_one_way_notional_fraction_of_start_nav"],
            "roles":{"direct":"immediate descriptive validation; decimal normalization and explicit percent outside intersection",
                     "onboarding":"strict ledger and parser-only job preparation, original fraction tokens retained",
                     "shared_parity":"explicit local native scoring of both generated/common typed exports"},
            "authorization":dict(AUTH)}


def declaration(raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_CONFIG,"bounded shared declaration")
    d=paths._fields(paths._checked_json(raw),{"schema","mode","source_authorization","basis","currency","clock",
                     "calendar_policy","fee_basis","external_cash_flows","date_label_semantics","timezone",
                     "return_units","turnover"})
    _must(d["schema"]==SCHEMA and all(type(x) is str for x in d.values()),"unsupported declaration")
    _must(d["mode"] in ("generated_fixture","authorized_local_inputs"),"explicit scope required")
    scope="generated_only_no_human" if d["mode"]=="generated_fixture" else "user_owned_or_authorized_declared"
    _must(d["source_authorization"]==scope and d["basis"] in ("gross","net")
          and re.fullmatch(r"[A-Z]{3}",d["currency"]) is not None
          and d["clock"] in ("business_daily","calendar_daily"),"incompatible scope, basis, currency or clock")
    fee="gross_before_reported_costs" if d["basis"]=="gross" else "net_after_reported_costs"
    calendar="caller_declared_weekday_sessions" if d["clock"]=="business_daily" else "complete_utc_calendar_daily"
    _must(d["fee_basis"]==fee and d["calendar_policy"]==calendar
          and d["external_cash_flows"]=="none_declared"
          and d["date_label_semantics"]=="utc_date_label_not_observation_timestamp" and d["timezone"]=="UTC"
          and d["return_units"]=="daily_simple_fraction"
          and d["turnover"] in ("not_provided","measured_one_way_notional_fraction_of_start_nav"),
          "outside shared fee/flow/unit/ledger contract")
    return d


def mapped_configs(d):
    on={"schema":onboarding.SCHEMA,"strategy_basis":d["basis"],"benchmark_basis":d["basis"],
        "strategy_fee_basis":d["fee_basis"],"benchmark_fee_basis":d["fee_basis"],
        "strategy_external_cash_flows":d["external_cash_flows"],"benchmark_external_cash_flows":d["external_cash_flows"],
        "return_units":d["return_units"],"date_label_semantics":d["date_label_semantics"],"timezone":d["timezone"],
        "clock":d["clock"],"calendar_policy":d["calendar_policy"],"strategy_turnover":d["turnover"],
        "source_authorization":"user_owned_or_authorized"}
    dr={"schema":direct.SCHEMA,"mode":d["mode"],"source_authorization":d["source_authorization"],
        "strategy_units":"fraction","benchmark_units":"fraction","strategy_basis":d["basis"],"benchmark_basis":d["basis"],
        "strategy_currency":d["currency"],"benchmark_currency":d["currency"],"clock":d["clock"],
        "return_convention":"daily_simple_return_no_external_cashflow_adjustment_declared",
        "turnover_units":"not_provided" if d["turnover"]=="not_provided" else "one_way_fraction"}
    return canonical(on)+b"\n",canonical(dr)+b"\n"


def header_map(raw,turnover):
    lines=onboarding._lines(raw,native.MAX_BYTES)
    expected=onboarding.TURNOVER if turnover else onboarding.HEADER
    _must(lines[0]==expected,"wrong shared input header")
    for text in lines[1:]:
        cells=text.split(",")
        _must(len(cells)==(3 if turnover else 2) and all(direct.NUM.fullmatch(x) for x in cells[1:]),
              "outside shared fixed-decimal lexical intersection; choose explicit workflow")
    # Header-only mapping; canonical LF framing for direct parser, no numeric token rewrite.
    header="date,daily_return,turnover" if turnover else "date,daily_return"
    return ("\n".join([header,*lines[1:]])+"\n").encode("ascii")


def metric_payload(raw):
    doc=strict_json(raw)
    _must(doc["schema"]==native.SCHEMA and doc["scope"]=="descriptive_only"
          and set(doc)==set(METRIC_FIELDS)|{"input","content_sha256"},"unexpected native result")
    return {key:doc[key] for key in METRIC_FIELDS}


def _pinbytes(raw):
    return sdk.PinnedBytes(raw,paths._sha(raw))


def compose(strategy_path,strategy_pin,benchmark_path,benchmark_pin,ledger_path,ledger_pin,config_path,config_pin):
    config=paths._read_pin(config_path,config_pin,MAX_CONFIG)
    d=declaration(config)
    p=[paths._checked_local_path(x,exists=True).resolve() for x in
       (strategy_path,benchmark_path,ledger_path,config_path)]
    _must(len(set(p))==4,"four distinct input roles required")
    strategy=paths._read_pin(strategy_path,strategy_pin,native.MAX_BYTES)
    benchmark=paths._read_pin(benchmark_path,benchmark_pin,native.MAX_BYTES)
    ledger=paths._read_pin(ledger_path,ledger_pin,onboarding.MAX_CALENDAR)
    on_config,dr_config=mapped_configs(d)
    declares_turnover=d["turnover"]!="not_provided"
    mapped_s=header_map(strategy,declares_turnover)
    mapped_b=header_map(benchmark,False)
    # Existing onboarding path checks the caller ledger and creates parser-only bundle in memory.
    on_files,on_completion=onboarding.compose(_pinbytes(strategy),_pinbytes(benchmark),_pinbytes(ledger),_pinbytes(on_config))
    on_marker=strict_json(on_completion)
    _must(on_marker["assertions"]["native_scoring_dispatched"] is False,"onboarding unexpectedly dispatched scoring")
    on_pair=on_files[onboarding.NORMALIZED]
    dr_decl=direct.declarations(dr_config)
    s=direct.parse_csv(mapped_s,dr_decl,"strategy")
    b=direct.parse_csv(mapped_b,dr_decl,"benchmark")
    dr_pair=direct.paired_bytes(s,b,dr_decl)
    # Same native parsed dates/values/turnover required; byte identity is separately reported.
    parsed_a=native.parse_paired_csv(on_pair,clock=d["clock"])
    parsed_b=native.parse_paired_csv(dr_pair,clock=d["clock"])
    _must(parsed_a==parsed_b,"native parsed observations differ; no scoring")
    # Explicit parity operation separately runs native SDK on the ledger-prepared source.
    req=sdk.StrategyRequest(_pinbytes(on_pair),d["basis"],d["clock"])
    result=sdk.run_strategy(req)
    verified=sdk.verify_strategy(req,_pinbytes(result.receipt))
    _must(verified.verification=="exact_recomputed_receipt_identity","onboarding-path native result differs")
    # Exercise actual complete direct bridge with only the header-mapped, generated/private local files.
    with tempfile.TemporaryDirectory(prefix="quantai-return-parity-") as tmp:
        root=Path(tmp)
        sources=(("strategy.txt",mapped_s),("benchmark.txt",mapped_b),("declarations.json",dr_config))
        for name,raw in sources:
            write_receipt(root/name,raw)
        args=tuple(x for name,raw in sources for x in (root/name,paths._sha(raw)))
        direct_files=direct.compose(*args)
        # Separately dispatch the onboarding-generated *redacted-only* job.
        # This parity harness explicitly requests it; onboarding itself still never scores.
        inputs=root/"ledger-prepared"
        inputs.mkdir()
        for name,raw in on_files.items():
            write_receipt(inputs/name,raw)
        job_spec=inputs/onboarding.MANIFEST
        job_pin=paths._sha(on_files[onboarding.MANIFEST])
        job_output=root/"ledger-job"
        job_result=jobs.run(job_spec,job_pin,job_output)
        job_completion=paths.read_bounded(job_output/jobs.COMPLETE,jobs.MAX_OUTPUT)
        job_receipt=strict_json(job_completion)
        job_row=job_receipt["jobs"][0]
        _must(job_receipt["job_count"]==1 and job_row["native_dispatch_attempted"] is True
              and job_row["native_receipt_sha256"]==verified.receipt_sha256
              and job_row["status"]=="native_descriptive_receipt_completed"
              and jobs.verify(job_spec,job_pin,job_output,job_result["job_run_sha256"])["exact_local_recomputation"] is True,
              "onboarding-generated native job commitment mismatch")
    _must(direct.NATIVE in direct_files,"direct bridge withheld native result")
    dr_receipt=direct_files[direct.NATIVE]
    dr_proof=strict_json(direct_files[direct.PROOF])
    _must(dr_proof["normalized_paired_sha256"]==paths._sha(dr_pair),"direct native input commitment mismatch")
    on_receipt=verified.receipt
    m1,m2=metric_payload(on_receipt),metric_payload(dr_receipt)
    _must(canonical(m1)==canonical(m2),"native descriptive fields differ")
    _must(on_pair!=dr_pair or on_receipt==dr_receipt,"same paired bytes produced different native exact receipt")
    body={"schema":REPORT,"mode":d["mode"],"matched_observations":len(parsed_a.dates),
          "declared_basis":d["basis"],"declared_clock":d["clock"],"turnover_declared":declares_turnover,
          "onboarding_preparation_dispatched_native":False,"explicit_parity_dispatched_native":True,
          "onboarding_generated_job_exact_replay_verified":True,
          "native_parsed_observations_equal":True,"paired_bytes_equal":on_pair==dr_pair,
          "native_receipt_bytes_equal":on_receipt==dr_receipt,"all_native_descriptive_fields_equal":True,
          "native_nominal_unobserved_slots":m1["coverage"]["unobserved_nominal_slots"],
          "native_cost_sensitivity_status":m1["cost_sensitivity"]["status"],
          "native_cost_scenario_count":len(m1["cost_sensitivity"]["scenarios"]),
          "authorization":dict(AUTH),"limitations":list(LIMITS)}
    files={JSON:canonical(body)+b"\n",HTML:render(body)}
    proof={"schema":"quantai-private-return-workflow-parity-proof-v1",
           "strategy_sha256":strategy_pin,"benchmark_sha256":benchmark_pin,"ledger_sha256":ledger_pin,
           "shared_config_sha256":config_pin,"direct_config_sha256":paths._sha(dr_config),
           "onboarding_config_sha256":paths._sha(on_config),"mapped_strategy_sha256":paths._sha(mapped_s),
           "mapped_benchmark_sha256":paths._sha(mapped_b),"onboarding_completion_sha256":paths._sha(on_completion),
           "onboarding_normalized_sha256":paths._sha(on_pair),"direct_normalized_sha256":paths._sha(dr_pair),
           "onboarding_native_sha256":paths._sha(on_receipt),"direct_native_sha256":paths._sha(dr_receipt),
           "onboarding_job_completion_sha256":paths._sha(job_completion),
           "verified_descriptive_fields_sha256":paths._sha(canonical(m1)),
           "outputs":{name:paths._sha(raw) for name,raw in files.items()},"authorization":dict(AUTH)}
    files[PROOF]=canonical(proof)+b"\n"
    for path,pin,cap,raw in ((strategy_path,strategy_pin,native.MAX_BYTES,strategy),
                            (benchmark_path,benchmark_pin,native.MAX_BYTES,benchmark),
                            (ledger_path,ledger_pin,onboarding.MAX_CALENDAR,ledger),
                            (config_path,config_pin,MAX_CONFIG,config)):
        _must(paths._read_pin(path,pin,cap)==raw,"source changed")
    return files


def render(body):
    fields=("matched_observations","native_parsed_observations_equal","paired_bytes_equal",
            "native_receipt_bytes_equal","all_native_descriptive_fields_equal","native_nominal_unobserved_slots",
            "native_cost_sensitivity_status","native_cost_scenario_count")
    lines=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Return workflow parity</title>',
           '<h1>Shared return contract: local parity</h1><p>Descriptive native arithmetic only, no source rights or permission.</p><ul>']
    lines.extend("<li>"+escape(k.replace("_"," "))+": "+escape(str(body[k]))+"</li>" for k in fields)
    lines.extend(["</ul><h2>Scope</h2><ul>",*("<li>"+escape(x)+"</li>" for x in LIMITS),"</ul></html>\n"])
    return "".join(lines).encode()


def _check(d,files):
    paths._directory(d)
    paths._inventory(d,set(files))
    for name,raw in files.items():
        _must(paths.read_bounded(d/name,MAX_OUTPUT)==raw,"parity output mismatch")


def _result(files):
    return {"verified":True,"summary_sha256":paths._sha(files[JSON]),
            "private_proof_sha256":paths._sha(files[PROOF]),"commercial_release_cleared":False}


def create(directory,*args):
    d=paths._output_path(directory)
    _must(not d.exists() and not d.is_symlink(),"fresh parity output required")
    files=compose(*args)
    d.mkdir()
    for name,raw in files.items():
        write_receipt(d/name,raw)
    _check(d,files)
    return _result(files)


def verify(directory,expected,*args):
    d=paths._output_path(directory)
    paths._directory(d)
    raw=paths._read_pin(d/PROOF,expected,MAX_OUTPUT)
    files=compose(*args)
    _must(raw==files[PROOF],"parity differs from independent recomposition")
    _check(d,files)
    return _result(files)
