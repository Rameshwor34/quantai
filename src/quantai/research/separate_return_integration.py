"""Neutral two-file export bridge into the existing local native strategy validator."""
from __future__ import annotations

import re
from datetime import date
from html import escape

from quantai import local_validation_sdk as sdk
from quantai.paper.model import canonical, strict_json
from quantai.research import external_strategy_validation as native
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

SCHEMA="quantai-separate-daily-return-contract-v1"
REPORT="quantai-separate-return-bridge-v1"
JSON="integration-summary.json"
HTML="integration-summary.html"
PROOF="PRIVATE-integration-proof.json"
NATIVE="PRIVATE-native-strategy-receipt.json"
AGGREGATE="PRIVATE-native-aggregate.html"
MAX_CONFIG=16*1024
MAX_OUTPUT=256*1024
NUM=re.compile(r"-?(?:0|[1-9][0-9]{0,4})(?:\.[0-9]{1,18})?\Z")
UNITS=("fraction","percent")
AUTH=dict.fromkeys(("actual_customer_acceptance","source_authenticity","commercial_release",
                    "independent_performance_validation","external_sharing","actual_orders","rights_verified"),False)
LIMITS=(
    "This neutral schema is not a vendor-native export parser, broker adapter or account integration.",
    "Exact date support and declared daily simple return basis/currency/clock consistency do not prove exchange-calendar completeness, equivalent benchmark exposure or authentic inputs.",
    "No interpolation, filling, sorting, overlap selection, cash-flow adjustment or inference of turnover.",
    "Fraction/percent conversion is exact decimal text scaling; existing native metrics use bounded binary64 arithmetic on the resulting paired observations.",
    "Cost sensitivity is the native hypothetical fee model on supplied gross return and declared one-way turnover; net returns or absent turnover withhold it.",
    "Private aggregate metrics are local descriptive arithmetic, not performance, alpha, customer savings, investment advice or actual orders.",
    "No raw input rows or normalized paired source are exported; the private proof retains separate input/output digest commitments for local replay.",
)


def _must(ok,message):
    if not ok:
        raise ValueError(message)


def contract():
    """Stable third-party adapter target; no inferred provider-specific field mappings."""
    return {"schema":SCHEMA,"strategy_header":"date,daily_return or date,daily_return,turnover",
            "benchmark_header":"date,daily_return","encoding":"restricted ASCII CSV with consistent LF or CRLF",
            "return_units":list(UNITS),"return_basis":["gross","net"],
            "clock":["business_daily","calendar_daily"],
            "turnover_units":["not_provided","one_way_fraction","one_way_percent"],
            "required_declarations":["schema","mode","source_authorization","strategy_units","benchmark_units",
                                     "strategy_basis","benchmark_basis","strategy_currency","benchmark_currency",
                                     "clock","return_convention","turnover_units"],
            "date_support":"identical strictly increasing ISO daily dates; mismatch withholds entire native validation",
            "daily_return_fraction_domain":"greater than -1 and at most 10",
            "turnover_fraction_domain":"0 through 10","max_rows_each":native.MAX_ROWS,
            "max_bytes_each":native.MAX_BYTES,"never_auto_correct":True,"network_required":False,
            "authorization":dict(AUTH)}


def declarations(raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_CONFIG,"bounded declaration required")
    body=paths._fields(paths._checked_json(raw),set(contract()["required_declarations"]))
    _must(body["schema"]==SCHEMA and body["mode"] in ("generated_fixture","authorized_local_inputs"),
          "explicit mode required")
    expected="generated_only_no_human" if body["mode"]=="generated_fixture" else "user_owned_or_authorized_declared"
    _must(body["source_authorization"]==expected,"explicit source authorization declaration required")
    _must(body["strategy_units"] in UNITS and body["benchmark_units"] in UNITS
          and body["strategy_basis"] in ("gross","net") and body["strategy_basis"]==body["benchmark_basis"]
          and body["clock"] in ("business_daily","calendar_daily")
          and body["return_convention"]=="daily_simple_return_no_external_cashflow_adjustment_declared"
          and body["turnover_units"] in ("not_provided","one_way_fraction","one_way_percent"),
          "incompatible or unknown declarations")
    for key in ("strategy_currency","benchmark_currency"):
        _must(type(body[key]) is str and re.fullmatch(r"[A-Z]{3}",body[key]) is not None,
              "explicit currency code declaration required")
    _must(body["strategy_currency"]==body["benchmark_currency"],"currency mismatch; no FX inference")
    return body


def _decimal(cell,units,turnover=False):
    _must(type(cell) is str and NUM.fullmatch(cell) is not None,"restricted decimal syntax required")
    negative=cell.startswith("-")
    whole,_,frac=cell.removeprefix("-").partition(".")
    coeff=(whole+frac).lstrip("0") or "0"
    scale=len(frac)+(2 if units=="percent" else 0)
    if coeff=="0":
        text="0"
    else:
        padded=coeff.zfill(scale+1)
        text=(padded[:-scale]+"."+padded[-scale:]).rstrip("0").rstrip(".") if scale else padded
        if negative:
            text="-"+text
    native._parse_number(text,turnover=turnover)
    return text


def _lines(raw):
    _must(type(raw) is bytes and 0<len(raw)<=native.MAX_BYTES,"bounded local CSV required")
    try:
        text=raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("restricted ASCII required") from exc
    if "\r" in text:
        remain=text.replace("\r\n","")
        _must("\r" not in remain and "\n" not in remain,"mixed line endings")
        text=text.replace("\r\n","\n")
    lines=text.split("\n")
    if lines[-1]=="":
        lines.pop()
    _must(native.MIN_ROWS<=len(lines)-1<=native.MAX_ROWS,"bounded row count")
    return lines


def parse_csv(raw,decl,role):
    _must(role in ("strategy","benchmark"),"explicit role required")
    lines=_lines(raw)
    has_turnover=role=="strategy" and decl["turnover_units"]!="not_provided"
    expected="date,daily_return,turnover" if has_turnover else "date,daily_return"
    _must(lines[0]==expected,"wrong neutral export header")
    rows=[]
    prior=None
    for line in lines[1:]:
        cells=line.split(",")
        _must(len(cells)==(3 if has_turnover else 2),"unexpected source row shape")
        _must(native.DATE_PATTERN.fullmatch(cells[0]) is not None,"ISO date required")
        day=date.fromisoformat(cells[0])
        _must(1900<=day.year<=2199 and (prior is None or day>prior)
              and (decl["clock"]!="business_daily" or day.weekday()<5),"invalid, duplicate or unsorted date")
        prior=day
        values=[_decimal(cells[1],decl[role+"_units"])]
        if has_turnover:
            values.append(_decimal(cells[2],decl["turnover_units"].removeprefix("one_way_"),turnover=True))
        rows.append((cells[0],tuple(values)))
    return rows


def _support(strategy,benchmark):
    a={x[0] for x in strategy}
    b={x[0] for x in benchmark}
    return {"strategy_observations":len(a),"benchmark_observations":len(b),
            "shared_observations":len(a&b),"strategy_only_observations":len(a-b),
            "benchmark_only_observations":len(b-a),"exact_support":a==b}


def paired_bytes(strategy,benchmark,decl):
    _must([x[0] for x in strategy]==[x[0] for x in benchmark],"unequal exact date support")
    turnover=decl["turnover_units"]!="not_provided"
    lines=[native.TURNOVER_HEADER if turnover else native.BASE_HEADER]
    for (day,s),(_,b) in zip(strategy,benchmark,strict=True):
        values=[day,s[0],b[0]]
        if turnover:
            values.append(s[1])
        lines.append(",".join(values))
    blob=("\n".join(lines)+"\n").encode("ascii")
    native.parse_paired_csv(blob,clock=decl["clock"])
    return blob


def _metric(value):
    return "undefined" if value is None else f"{value:.8g}"


def private_html(doc):
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Private aggregate strategy review</title>',
         '<h1>Private native aggregate review</h1><p>Observed descriptive arithmetic only; no raw source rows.</p>',
         '<table><thead><tr><th>Metric</th><th>Strategy</th><th>Benchmark</th></tr></thead><tbody>']
    for key in ("total_return","annual_mean_return","annual_volatility","sharpe_zero_rf","max_drawdown"):
        out.append('<tr><th>'+escape(key.replace("_"," "))+'</th><td>'+_metric(doc["strategy"][key])
                   +'</td><td>'+_metric(doc["benchmark"][key])+'</td></tr>')
    out.append('</tbody></table><h2>Hypothetical cost sensitivity</h2><p>'+escape(doc["cost_sensitivity"]["status"])+'</p>')
    if doc["cost_sensitivity"]["scenarios"]:
        out.append('<table><thead><tr><th>Fee basis points</th><th>Status</th><th>Strategy total return</th>'
                   '<th>Annual tracking error</th></tr></thead><tbody>')
        for row in doc["cost_sensitivity"]["scenarios"]:
            out.append('<tr><td>'+str(row["cost_bps"])+'</td><td>'+escape(row["status"])+'</td><td>'
                       +_metric(row["strategy"]["total_return"] if row["strategy"] is not None else None)
                       +'</td><td>'+_metric(row["paired"]["annual_tracking_error"] if row["paired"] is not None else None)
                       +'</td></tr>')
        out.append('</tbody></table>')
    out.extend(['<h2>Scope</h2><ul>',*("<li>"+escape(x)+"</li>" for x in LIMITS),"</ul></html>\n"])
    return "".join(out).encode()


def _public_html(body):
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><title>Local two-file integration</title>',
         '<h1>External strategy export bridge</h1><p>'+escape(body["status"].replace("_"," "))+'</p>',
         '<h2>Date support</h2><ul>']
    out.extend('<li>'+escape(k.replace("_"," "))+': '+str(v)+'</li>' for k,v in body["support"].items())
    out.extend(['</ul><h2>Native diagnostics</h2><p>'+escape(canonical(body["native_diagnostics"]).decode())+'</p>',
                '<h2>Next action</h2><p>'+escape(body["next_action"])+'</p><h2>Scope</h2><ul>',
                *("<li>"+escape(x)+"</li>" for x in LIMITS),"</ul></html>\n"])
    return "".join(out).encode()


def compose(strategy_path,strategy_pin,benchmark_path,benchmark_pin,config_path,config_pin):
    # Rights and explicit declarations precede any source read.
    raw_c=paths._read_pin(config_path,config_pin,MAX_CONFIG)
    decl=declarations(raw_c)
    admitted=[paths._checked_local_path(x,exists=True) for x in (strategy_path,benchmark_path,config_path)]
    _must(len({x.resolve() for x in admitted})==3,"distinct input file roles required")
    raw_s=paths._read_pin(strategy_path,strategy_pin,native.MAX_BYTES)
    raw_b=paths._read_pin(benchmark_path,benchmark_pin,native.MAX_BYTES)
    s=parse_csv(raw_s,decl,"strategy")
    b=parse_csv(raw_b,decl,"benchmark")
    support=_support(s,b)
    files={}
    normalized_pin=None
    detail=None
    if support["exact_support"]:
        paired=paired_bytes(s,b,decl)
        normalized_pin=paths._sha(paired)
        req=sdk.StrategyRequest(sdk.PinnedBytes(paired,normalized_pin),decl["strategy_basis"],decl["clock"])
        result=sdk.run_strategy(req)
        exact=sdk.verify_strategy(req,sdk.PinnedBytes(result.receipt,result.receipt_sha256))
        _must(exact.receipt==result.receipt and exact.verification=="exact_recomputed_receipt_identity",
              "native SDK parity mismatch")
        doc=strict_json(exact.receipt)
        _must(doc["coverage"]["observations"]==support["shared_observations"],"native support discrepancy")
        files={NATIVE:exact.receipt,AGGREGATE:private_html(doc)}
        detail={"native_cost_sensitivity":doc["cost_sensitivity"]["status"],
                "native_cost_scenarios_returned":len(doc["cost_sensitivity"]["scenarios"]),
                "native_nominal_unobserved_slots":doc["coverage"]["unobserved_nominal_slots"],
                "native_exact_recomputation":True}
    body={"schema":REPORT,"mode":decl["mode"],"status":"native_descriptive_receipt_recomputed"
          if detail else "blocked_unequal_exact_date_support","support":support,
          "declared_units":{"strategy":decl["strategy_units"],"benchmark":decl["benchmark_units"],
                            "turnover":decl["turnover_units"]},"basis":decl["strategy_basis"],"clock":decl["clock"],
          "native_diagnostics":detail,"next_action":"Inspect private aggregate report and independent original evidence; no recommendation."
          if detail else "Reconcile independently exported date scopes at source; do not drop rows or impute missing returns.",
          "authorization":dict(AUTH),"limitations":list(LIMITS)}
    files[JSON]=canonical(body)+b"\n"
    files[HTML]=_public_html(body)
    proof={"schema":"quantai-private-separate-return-proof-v1","strategy_source_sha256":strategy_pin,
           "benchmark_source_sha256":benchmark_pin,"declarations_sha256":config_pin,
           "normalized_paired_sha256":normalized_pin,"files":{k:paths._sha(v) for k,v in files.items()},
           "authorization":dict(AUTH)}
    files[PROOF]=canonical(proof)+b"\n"
    _must(paths._read_pin(strategy_path,strategy_pin,native.MAX_BYTES)==raw_s and
          paths._read_pin(benchmark_path,benchmark_pin,native.MAX_BYTES)==raw_b and
          paths._read_pin(config_path,config_pin,MAX_CONFIG)==raw_c,"source changed")
    return files


def _check(d,files):
    paths._directory(d)
    paths._inventory(d,set(files))
    for name,raw in files.items():
        _must(paths.read_bounded(d/name,MAX_OUTPUT)==raw,"integration output mismatch")


def _result(files):
    return {"verified":True,"private_proof_sha256":paths._sha(files[PROOF]),
            "summary_sha256":paths._sha(files[JSON]),"native_receipt_present":NATIVE in files,
            "commercial_release_cleared":False}


def create(directory,*args):
    d=paths._output_path(directory)
    _must(not d.exists() and not d.is_symlink(),"fresh integration output required")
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
    _must(raw==files[PROOF],"proof differs from independent recomposition")
    _check(d,files)
    return _result(files)
