"""Three native independent-quant workflow acceptance gates, local and descriptive."""
from __future__ import annotations

from html import escape
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import executed_fill_intake as ledger
from quantai.research import external_forecast_validation as forecast
from quantai.research import external_strategy_validation as strategy
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

ROOT=Path(__file__).absolute().parents[3]
PROTOCOL="quantai-independent-quant-pilot-protocol-v1"
OBSERVATIONS="quantai-independent-quant-pilot-observations-v1"
RECEIPT="quantai-independent-quant-pilot-scorecard-v1"
JSON="pilot-scorecard.json"
HTML="pilot-scorecard.html"
MAX_MANIFEST=32*1024
MAX_OUTPUT=64*1024
MAX_NATIVE=1024*1024
MAX_ELAPSED=14_400_000
KINDS={"strategy":strategy.MAX_BYTES,"forecast":forecast.MAX_BYTES,"ledger":ledger.MAX_SOURCE_BYTES}
LABELS={"strategy":"Independent paired return validation","forecast":"Independent probabilistic forecast diagnostics",
        "ledger":"Reported executed-fill reconciliation"}
MODES={"generated_exercise":"generated_no_human","authorized_local_observer":"observer_declared_authorized_unverified"}
AUTH=dict.fromkeys(("customer_adoption","actual_human_independently_verified","customer_savings","market_performance",
                    "production_approval","commercial_release","external_sharing","actual_orders","valuation"),False)
LIMITS=[
    "No actual customer traction, pricing, valuation, performance or time-savings claim.",
    "Native source arithmetic and receipt identity only; externally asserted sources, clocks, labels, rights and complete execution history are not independently authenticated.",
    "Eligibility, privacy, rights, completion and elapsed times are observer declarations, not independently verified.",
    "Unconfirmed rights/privacy/observer consent or task eligibility withhold source access; unknown time never proves a time gate.",
    "Generated exercises contain assigned or absent times, never observed human elapsed time.",
    "Thresholds are explicit local task acceptance bounds, not statistically sufficient performance or production requirements.",
    "Scorecard is categorical, no pooled score, no raw identifiers, financial amounts, probabilities, dates or elapsed times exported.",
    "No live orders, broker connections, external communication or paid services.",
]


def _must(condition,message):
    if not condition:
        raise ValueError(message)


def _integer(value,lo,hi):
    return paths._integer(value,lo,hi)


def _options(kind,value):
    if kind=="strategy":
        d=paths._fields(value,{"basis","clock"})
        _must(d["basis"] in ("gross","net") and d["clock"] in ("business_daily","calendar_daily"),"explicit return options required")
    elif kind=="forecast":
        d=paths._fields(value,{"horizon_minutes","as_of_utc","block_length_issue_clusters"})
        _integer(d["horizon_minutes"],1,forecast.MAX_HORIZON_MINUTES)
        _integer(d["block_length_issue_clusters"],1,forecast.MAX_BLOCK_LENGTH)
        forecast.parse_utc(d["as_of_utc"])
    else:
        d=paths._fields(value,set())
    return d


def _criteria(kind,value):
    if kind=="strategy":
        d=paths._fields(value,{"minimum_observations","max_unobserved_nominal_slots","require_cost_sensitivity"})
        _integer(d["minimum_observations"],2,strategy.MAX_ROWS)
        _integer(d["max_unobserved_nominal_slots"],0,100000)
        _must(type(d["require_cost_sensitivity"]) is bool,"explicit cost gate required")
    elif kind=="forecast":
        d=paths._fields(value,{"minimum_joint_labels","minimum_joint_coverage_bps","minimum_issue_clusters",
                              "require_descriptive_uncertainty"})
        _integer(d["minimum_joint_labels"],1,forecast.MAX_ROWS)
        _integer(d["minimum_joint_coverage_bps"],0,10000)
        _integer(d["minimum_issue_clusters"],1,forecast.MAX_ROWS)
        _must(type(d["require_descriptive_uncertainty"]) is bool,"explicit uncertainty gate required")
    else:
        d=paths._fields(value,{"minimum_fills"})
        _integer(d["minimum_fills"],1,ledger.MAX_FILLS)
    return d


def parse_protocol(raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_MANIFEST,"bounded protocol required")
    body=paths._fields(paths._checked_json(raw),{"schema","mode","tasks"})
    _must(body["schema"]==PROTOCOL and type(body["mode"]) is str and body["mode"] in MODES,
          "explicit generated or authorized local mode required")
    tasks=paths._fields(body["tasks"],set(KINDS))
    names=set()
    pins=set()
    for kind,item in tasks.items():
        row=paths._fields(item,{"source_file","source_sha256","options","criteria","max_elapsed_ms"})
        name=paths._filename(row["source_file"],{"json"} if kind=="ledger" else {"txt","csv"})
        pin=paths._pin(row["source_sha256"])
        _must(name.casefold() not in names and pin not in pins,"duplicate source file or digest")
        names.add(name.casefold())
        pins.add(pin)
        _options(kind,row["options"])
        _criteria(kind,row["criteria"])
        _integer(row["max_elapsed_ms"],1,MAX_ELAPSED)
    return body


def parse_observations(raw,protocol_raw):
    _must(type(raw) is bytes and 0<len(raw)<=MAX_MANIFEST,"bounded observer declaration required")
    protocol=parse_protocol(protocol_raw)
    body=paths._fields(paths._checked_json(raw),{"schema","protocol_sha256","mode","observer_mode","rights_gate",
                                                  "privacy_gate","observer_consent_gate","tasks"})
    mode=protocol["mode"]
    _must(body["schema"]==OBSERVATIONS and body["protocol_sha256"]==paths._sha(protocol_raw) and body["mode"]==mode
          and body["observer_mode"]==MODES[mode],"observer mode/protocol mismatch")
    if mode=="generated_exercise":
        _must(body["rights_gate"]==body["privacy_gate"]==body["observer_consent_gate"]=="generated_only_no_human","generated gate mismatch")
    else:
        allowed=("declared_authorized_local","unknown","not_authorized")
        _must(body["rights_gate"] in allowed and body["privacy_gate"] in allowed,"explicit local rights/privacy gates required")
        _must(body["observer_consent_gate"] in ("declared_voluntary_observer_consent","unknown","not_authorized"),
              "explicit observer consent gate required")
    tasks=paths._fields(body["tasks"],set(KINDS))
    names={x["source_file"].casefold() for x in protocol["tasks"].values()}
    pins={x["source_sha256"] for x in protocol["tasks"].values()}
    for row in tasks.values():
        row=paths._fields(row,{"eligibility","status","elapsed_ms","receipt_file","receipt_sha256"})
        _must(row["eligibility"] in ("eligible_declared","unknown","ineligible")
              and row["status"] in ("completed","blocked","not_attempted"),"explicit task eligibility/status required")
        if row["status"]=="completed":
            name=paths._filename(row["receipt_file"],{"json"})
            pin=paths._pin(row["receipt_sha256"])
            _must(name.casefold() not in names and pin not in pins,"duplicate or aliased native receipt")
            names.add(name.casefold())
            pins.add(pin)
        else:
            _must(row["receipt_file"] is None and row["receipt_sha256"] is None,"uncompleted task cannot claim receipt")
        if row["status"]=="not_attempted":
            _must(row["elapsed_ms"] is None,"not attempted must not claim elapsed time")
        elif row["elapsed_ms"] is not None:
            _integer(row["elapsed_ms"],1,MAX_ELAPSED)
    return protocol,body


def _native_receipt(kind,source,options):
    if kind=="strategy":
        return strategy.receipt_bytes(source,**options)
    if kind=="forecast":
        return forecast.receipt_bytes(source,horizon_minutes=options["horizon_minutes"],as_of=options["as_of_utc"],
                                      block_length=options["block_length_issue_clusters"])
    return ledger.receipt_bytes(source,expected_source_sha256=paths._sha(source))


def _verify(kind,receipt,source,pin,options):
    if kind=="strategy":
        check=strategy.verify_against_source(receipt,source,expected_sha256=pin,**options)
    elif kind=="forecast":
        check=forecast.verify_against_source(receipt,source,expected_sha256=pin,horizon_minutes=options["horizon_minutes"],
                                              as_of=options["as_of_utc"],block_length=options["block_length_issue_clusters"])
    else:
        check=ledger.verify_receipt(receipt,source,expected_source_sha256=paths._sha(source),expected_receipt_sha256=pin)
    _must(check.get("verified") is True and check.get("receipt_sha256")==pin,"native receipt recomputation failed")
    return strict_json(receipt)


def _task_checks(kind,native,criteria):
    cover=native["coverage"]
    if kind=="strategy":
        _must(native["scope"]=="descriptive_only" and native["provenance"]["independent_validation"]=="not_established",
              "strategy source scope mismatch")
        return {"minimum_paired_observations":cover["observations"]>=criteria["minimum_observations"],
                "nominal_missingness_bound":cover["unobserved_nominal_slots"]<=criteria["max_unobserved_nominal_slots"],
                "cost_sensitivity_requirement":not criteria["require_cost_sensitivity"]
                                               or native["cost_sensitivity"]["status"]=="available"}
    if kind=="forecast":
        _must(native["scope"]=="descriptive_only"
              and native["provenance"]["timing_and_labels"]=="externally_asserted_not_independently_verified",
              "forecast source scope mismatch")
        joint=cover["eligible_label_support"]["joint"]
        eligible=cover["label_observed_by_cutoff"]
        return {"minimum_joint_labels":joint>=criteria["minimum_joint_labels"],
                "joint_coverage_bound":eligible>0 and joint*10000>=eligible*criteria["minimum_joint_coverage_bps"],
                "minimum_issue_clusters":cover["issue_cluster_count"]>=criteria["minimum_issue_clusters"],
                "uncertainty_requirement":not criteria["require_descriptive_uncertainty"]
                                           or native["uncertainty"]["status"]=="descriptive_percentile_only"}
    _must(native["scope"]=="private_offline_exact_arithmetic_only","ledger source scope mismatch")
    return {"minimum_reported_fills":cover["fill_count"]>=criteria["minimum_fills"],
            "matched_declared_snapshots":native["status"]=="matched_declared_snapshots",
            "cash_and_inventory_conservation":native["cash_conservation"] is True and native["inventory"]["conservation"] is True}


def compose(protocol_file,protocol_pin,observations_file,observations_pin):
    protocol_file=paths._manifest_path(protocol_file)
    observations_file=paths._manifest_path(observations_file)
    _must(protocol_file.parent==observations_file.parent and protocol_file!=observations_file,
          "protocol/observer/source files must have one local sibling directory")
    b=paths._read_pin(protocol_file,protocol_pin,MAX_MANIFEST)
    o=paths._read_pin(observations_file,observations_pin,MAX_MANIFEST)
    protocol,observations=parse_observations(o,b)
    parent=protocol_file.parent
    reserved={protocol_file.name.casefold(),observations_file.name.casefold()}
    all_names={row["source_file"].casefold() for row in protocol["tasks"].values()}
    all_names|={row["receipt_file"].casefold() for row in observations["tasks"].values() if row["receipt_file"] is not None}
    _must(not (reserved & all_names),"source or receipt aliases protocol/observation")
    generated=protocol["mode"]=="generated_exercise"
    permission=generated or (observations["rights_gate"]==observations["privacy_gate"]=="declared_authorized_local"
                             and observations["observer_consent_gate"]=="declared_voluntary_observer_consent")
    results={}
    acquired=[]
    for kind in KINDS:
        plan=protocol["tasks"][kind]
        obs=observations["tasks"][kind]
        checks=None
        if not permission:
            technical="not_proven_rights_privacy_or_consent"
        elif obs["eligibility"]!="eligible_declared":
            technical="not_proven_eligibility" if obs["eligibility"]=="unknown" else "ineligible_declared"
        elif obs["status"]!="completed":
            technical="not_proven_uncompleted"
        else:
            sp,rp=parent/plan["source_file"],parent/obs["receipt_file"]
            src=paths._read_pin(sp,plan["source_sha256"],KINDS[kind])
            rec=paths._read_pin(rp,obs["receipt_sha256"],MAX_NATIVE)
            native=_verify(kind,rec,src,obs["receipt_sha256"],plan["options"])
            checks=_task_checks(kind,native,plan["criteria"])
            technical="native_criteria_met" if all(checks.values()) else "native_criteria_not_met"
            acquired.extend(((sp,plan["source_sha256"],KINDS[kind],src),(rp,obs["receipt_sha256"],MAX_NATIVE,rec)))
        # Assigned synthetic time is never evidence of a measured human budget.
        if not permission or obs["eligibility"]!="eligible_declared" or obs["status"]!="completed":
            timing="not_proven_unadmitted_or_uncompleted"
        elif obs["elapsed_ms"] is None:
            timing="not_proven_missing_elapsed"
        elif generated:
            timing="synthetic_assigned_within_budget_not_human" if obs["elapsed_ms"]<=plan["max_elapsed_ms"] else "synthetic_assigned_over_budget_not_human"
        else:
            timing="observer_declared_within_budget" if obs["elapsed_ms"]<=plan["max_elapsed_ms"] else "observer_declared_over_budget"
        actual_gate=("observer_declared_criteria_met_not_independently_authenticated"
                     if not generated and technical=="native_criteria_met" and timing=="observer_declared_within_budget" else
                     "not_established")
        results[kind]={"label":LABELS[kind],"technical_status":technical,"checks":checks,
                       "time_status":timing,"local_pilot_task_acceptance":actual_gate}
    for path,pin,limit,old in acquired:
        _must(paths._read_pin(path,pin,limit)==old,"native evidence changed")
    _must(paths._read_pin(protocol_file,protocol_pin,MAX_MANIFEST)==b and
          paths._read_pin(observations_file,observations_pin,MAX_MANIFEST)==o,"protocol/observation changed")
    body={"schema":RECEIPT,"mode":protocol["mode"],"scope":"three_independent_local_tasks_no_buyer_traction",
          "task_results":results,"privacy_rights_status":"generated_only_no_human" if generated else
          "observer_declared_allowed_unverified" if permission else "not_proven",
          "actual_buyer_acceptance":"not_established","authorization":dict(AUTH),"limitations":LIMITS}
    html=_html(body)
    body["protocol_sha256"]=protocol_pin
    body["observer_manifest_sha256"]=observations_pin
    body["html_sha256"]=paths._sha(html)
    receipt=canonical({**body,"content_sha256":paths._sha(canonical(body))})+b"\n"
    _must(all(0<len(v)<=MAX_OUTPUT for v in (html,receipt)),"scorecard output bound exceeded")
    return {HTML:html,JSON:receipt}


def _html(body):
    out=['<!doctype html><html lang="en"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
         '<title>Independent quant pilot scorecard</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#173246;background:#eef3f7}',
         'main{max-width:900px;margin:auto;padding:20px}section,header{background:white;padding:16px;margin-bottom:12px;border:1px solid #c4d2dd}',
         '.warn{background:#fff0d7;padding:10px}</style></head><body><main><header><h1>Independent quant pilot scorecard</h1>',
         '<p class="warn">Local only. Actual buyer acceptance and commercial clearance are not established.</p>',
         '<p>Mode: '+escape(body["mode"].replace("_"," "))+'</p></header>']
    for row in body["task_results"].values():
        out.extend(['<section><h2>'+escape(row["label"])+'</h2><p>Technical: '+escape(row["technical_status"].replace("_"," ")),
                    '<br>Time gate: '+escape(row["time_status"].replace("_"," "))+
                    '<br>Local task acceptance: '+escape(row["local_pilot_task_acceptance"].replace("_"," "))+'</p>'])
        if row["checks"] is not None:
            out.append('<ul>')
            out.extend('<li>'+escape(k.replace("_"," "))+': '+("met" if v else "not met")+'</li>' for k,v in row["checks"].items())
            out.append('</ul>')
        out.append('</section>')
    out.extend(['<section><h2>Scope</h2><ul>',*('<li>'+escape(s)+'</li>' for s in body["limitations"]),
                '</ul></section></main></body></html>\n'])
    return ''.join(out).encode("utf-8")


def _check(directory,files):
    paths._directory(directory)
    paths._inventory(directory,set(files))
    for name,blob in files.items():
        _must(paths.read_bounded(directory/name,MAX_OUTPUT)==blob,"scorecard readback mismatch")


def _result(files):
    return {"verified":True,"scorecard_sha256":paths._sha(files[JSON]),"html_sha256":paths._sha(files[HTML]),
            "actual_buyer_acceptance_established":False,"commercial_release_cleared":False}


def create(directory,protocol_file,protocol_pin,observations_file,observations_pin):
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh scorecard directory required")
    files=compose(protocol_file,protocol_pin,observations_file,observations_pin)
    directory.mkdir()
    write_receipt(directory/HTML,files[HTML])
    _check(directory,{HTML:files[HTML]})
    write_receipt(directory/JSON,files[JSON])
    _check(directory,files)
    return _result(files)


def verify(directory,expected,protocol_file,protocol_pin,observations_file,observations_pin):
    directory=paths._output_path(directory)
    paths._directory(directory)
    observed=paths._read_pin(directory/JSON,expected,MAX_OUTPUT)
    files=compose(protocol_file,protocol_pin,observations_file,observations_pin)
    _must(observed==files[JSON],"scorecard differs from recomposition")
    _check(directory,files)
    return _result(files)


def prepare_demo(directory):
    """Fresh generated-only packet; independently pin outputs before review."""
    directory=paths._output_path(directory)
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("fresh demo packet directory required")
    sources={
        "strategy":b"date,strategy_return,benchmark_return,turnover\n2024-01-02,0.02,0.01,0.5\n2024-01-03,-0.01,0,1\n",
        "forecast":paths.read_bounded(ROOT/"tests/fixtures/external_forecasts_synthetic.txt",forecast.MAX_BYTES),
        "ledger":paths.read_bounded(ROOT/"tests/fixtures/executed_fill_ledger_synthetic.json",ledger.MAX_SOURCE_BYTES),
    }
    options={"strategy":{"basis":"gross","clock":"business_daily"},
             "forecast":{"horizon_minutes":60,"as_of_utc":"2024-01-17T02:00:00Z","block_length_issue_clusters":3},
             "ledger":{}}
    criteria={"strategy":{"minimum_observations":2,"max_unobserved_nominal_slots":0,"require_cost_sensitivity":True},
              "forecast":{"minimum_joint_labels":25,"minimum_joint_coverage_bps":8000,"minimum_issue_clusters":10,
                          "require_descriptive_uncertainty":False},
              "ledger":{"minimum_fills":3}}
    names={k:k+(".json" if k=="ledger" else ".txt") for k in KINDS}
    p={"schema":PROTOCOL,"mode":"generated_exercise","tasks":{
        k:{"source_file":names[k],"source_sha256":paths._sha(v),"options":options[k],"criteria":criteria[k],
           "max_elapsed_ms":60000} for k,v in sources.items()}}
    p_raw=canonical(p)+b"\n"
    directory.mkdir()
    for k,v in sources.items():
        write_receipt(directory/names[k],v)
    write_receipt(directory/"protocol.json",p_raw)
    receipts={k:_native_receipt(k,v,options[k]) for k,v in sources.items()}
    o={"schema":OBSERVATIONS,"protocol_sha256":paths._sha(p_raw),"mode":"generated_exercise",
       "observer_mode":MODES["generated_exercise"],"rights_gate":"generated_only_no_human",
       "privacy_gate":"generated_only_no_human","observer_consent_gate":"generated_only_no_human","tasks":{}}
    for kind,raw in receipts.items():
        name=kind+"-receipt.json"
        write_receipt(directory/name,raw)
        o["tasks"][kind]={"eligibility":"eligible_declared","status":"completed",
                          "elapsed_ms":None if kind=="forecast" else 30000,
                          "receipt_file":name,"receipt_sha256":paths._sha(raw)}
    o_raw=canonical(o)+b"\n"
    write_receipt(directory/"observations.json",o_raw)
    return {"synthetic_only":True,"protocol_sha256":paths._sha(p_raw),"observations_sha256":paths._sha(o_raw)}
