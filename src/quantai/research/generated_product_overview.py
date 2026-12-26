"""Standalone accessible local presentation of independently replayed generated return evidence."""
from __future__ import annotations

import math

from quantai.paper.model import strict_json
from quantai.research import generated_return_journey as journey
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

REPORT_CAP = 64 * 1024

CSS = """
:root{color-scheme:light;--ink:#142536;--muted:#405568;--navy:#112b45;--teal:#006b69;--line:#c1d0d8;--paper:#fff;--panel:#f2f6f8}
*{box-sizing:border-box}body{margin:0;background:var(--panel);color:var(--ink);font-family:system-ui,Segoe UI,sans-serif;line-height:1.6}
a{color:#075985;text-decoration:underline;text-underline-offset:.2em}a:focus-visible,summary:focus-visible{outline:3px solid #005ca8;outline-offset:4px}
.skip{position:absolute;left:.6rem;top:-5rem;padding:.7rem;background:#fff;color:#112b45}.skip:focus{top:.5rem}
header{background:var(--navy);color:white;padding:clamp(1.2rem,5vw,3.6rem) 1.1rem}header p{max-width:64ch}
.wrap{max-width:1080px;margin:auto}header h1{line-height:1.12;font-size:clamp(2rem,5vw,3.8rem);margin:.3rem 0 .9rem}
.eyebrow{letter-spacing:.12em;font-size:.78rem;font-weight:700;text-transform:uppercase}
.badge{display:inline-block;border:1px solid #8ccac6;color:#e3ffff;border-radius:999px;padding:.2rem .65rem;font-weight:650;font-size:.86rem}
nav{padding:.8rem 1.1rem;background:#fff;border-bottom:1px solid var(--line)}nav ul{display:flex;flex-wrap:wrap;gap:.6rem 1.4rem;margin:0;padding:0;list-style:none}
main{padding:1rem 1.1rem 2.8rem}section{margin:1.4rem 0 2rem}h2{font-size:1.65rem;line-height:1.25;margin:.3rem 0 .7rem}h3{font-size:1.12rem;margin:.2rem 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:.8rem}
.card,.panel,details{background:#fff;border:1px solid var(--line);border-radius:12px;padding:1.05rem;min-width:0}
.card strong{font-size:1.7rem;line-height:1.25;display:block;color:var(--teal);font-variant-numeric:tabular-nums}
.meta{color:var(--muted);font-size:.94rem}.callout{border-left:5px solid #ac5400;background:#fff4df;padding:1rem;border-radius:6px}
.steps{list-style:none;counter-reset:step;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:.7rem}
.steps li{counter-increment:step;background:white;border:1px solid var(--line);border-radius:10px;padding:.9rem}
.steps li h3:before{content:counter(step,decimal-leading-zero) " / ";color:var(--teal)}.steps li p{margin:.3rem 0}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}caption{text-align:left;font-weight:650;margin-bottom:.45rem}
th,td{text-align:left;padding:.55rem .4rem;border-bottom:1px solid var(--line)}th{color:var(--navy)}td:nth-child(2),th:nth-child(2){text-align:right}
summary{cursor:pointer;font-weight:700;color:var(--navy)}details+details{margin-top:.6rem}footer{border-top:1px solid var(--line);padding:1.3rem 1.1rem;color:var(--muted)}
code{overflow-wrap:anywhere;font-size:.9em}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#e8eef2;border-radius:6px;padding:.7rem}
@media print{header{background:white;color:#142536;padding:1rem}header .badge{color:#142536;border-color:#405568}nav,.skip{display:none}body{background:white}.card,.panel,details,.steps li{break-inside:avoid}}
"""


def _number(value):
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError("finite generated metric required")
    return f"{value*100:.6f}%"


def snapshot(source, expected):
    source = paths._output_path(source)
    # Native journey verify reconstructs source and every output in fresh scratch.
    result = journey.verify(source, expected)
    marker = strict_json(paths._read_pin(source/journey.COMPLETE, expected, journey.CAP))
    files = journey.inventory(source, True)
    actual = {n:{"sha256":paths._sha(raw), "bytes":len(raw)} for n,raw in files.items()}
    journey.must(result["verified"] and marker["scope"]=="generated_only_no_actual_buyer"
                 and marker["eight_steps_completed"] is True and not any(marker["authorization"].values())
                 and actual==marker["files"], "generated snapshot differs from verified inventory")
    native = strict_json(files["direct/"+journey.direct.NATIVE])
    parity = strict_json(files["parity/"+journey.parity.JSON])
    completion = strict_json(files["job/"+journey.jobs.COMPLETE])
    job = completion["jobs"][0]
    status = journey.exchange.import_rows(
        files["status/"+journey.exchange.CSV], actual["status/"+journey.exchange.CSV]["sha256"],
        files["status/"+journey.exchange.CONTRACT], actual["status/"+journey.exchange.CONTRACT]["sha256"],
    )
    journey.must(
        native["scope"]=="descriptive_only" and parity["native_receipt_bytes_equal"] is True
        and parity["all_native_descriptive_fields_equal"] is True
        and parity["onboarding_preparation_dispatched_native"] is False
        and completion["job_count"]==1 and job["status"]=="native_descriptive_receipt_completed"
        and len(status)==1 and status[0].status==job["status"] and not status[0].private_native_retained
        and marker["native_receipt_sha256"]==actual["direct/"+journey.direct.NATIVE]["sha256"]
        and marker["job_completion_sha256"]==actual["job/"+journey.jobs.COMPLETE]["sha256"]
        and files["job/"+journey.jobs.COMPLETE]==files["restored/"+journey.jobs.COMPLETE],
        "generated evidence scope mismatch")
    return native, len(files)


def render(source, expected):
    n, count = snapshot(source, expected)
    coverage = n["coverage"]
    costs = n["cost_sensitivity"]["scenarios"]
    journey.must(coverage["observations"]==4 and coverage["unobserved_nominal_slots"]==1
                 and [x["cost_bps"] for x in costs]==[0,5,10,25,50], "unexpected generated support")
    rows = "".join(f'<tr><th scope="row">{x["cost_bps"]}</th><td>{_number(x["strategy"]["total_return"])}</td></tr>'
                   for x in costs)
    steps = [
        ("Declare the inputs","Separate strategy and benchmark daily simple fractions; caller-declared expected ledger, common USD, gross basis, no external flows declared."),
        ("Check reported results","Direct independent arithmetic; aggregate return, drawdown and matched benchmark support."),
        ("Compare the two routes","Exact parsed observations, descriptive metrics and native receipt bytes agree on this canonical synthetic fixture."),
        ("Prepare without scoring","Ledger admission creates a bounded native job specification. Preparation itself does not dispatch scoring."),
        ("Run and reverify","Explicit local SDK dispatch, exact native receipt identity and original-source replay."),
        ("Inspect categorical status","One private status row and schema contract; no financial values or raw source exported by the exchange."),
        ("Back up and restore","Exact redacted job archive, restored inventory and separate source replay. Not a backup of original exports."),
        ("Verify the whole journey","Separate fresh same-runtime generated recomposition checked against the independently supplied completion pin."),
    ]
    step_html = "".join(f"<li><h3>{title}</h3><p>{detail}</p></li>" for title,detail in steps)
    # All dynamic text comes from explicitly verified generated numeric fields; no raw input,
    # source paths, date labels or private source/completion digests are embedded.
    return (f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>QuantAI | Generated private evaluation</title><style>{CSS}</style></head>
<body><a class="skip" href="#main">Skip to content</a>
<header><div class="wrap"><span class="badge">Private local preview · generated data only</span>
<p class="eyebrow">QuantAI / Independent return validation</p><h1>From two return exports<br>to reproducible evidence</h1>
<p>A concrete offline walkthrough for a prospective quant research evaluator. No accounts, vendor feeds,
external transmission or actual customer data are used in this exercise.</p></div></header>
<nav aria-label="Report sections"><ul class="wrap"><li><a href="#overview">Evidence</a></li>
<li><a href="#workflow">Workflow</a></li><li><a href="#costs">Cost example</a></li><li><a href="#evaluate">How to evaluate</a></li>
<li><a href="#limits">Limitations</a></li></ul></nav>
<main id="main" class="wrap">
<section id="overview" aria-labelledby="overview-title"><p class="eyebrow">01 / Evidence</p><h2 id="overview-title">What this trial actually demonstrated</h2>
<div class="cards"><article class="card"><h3>Paired observations</h3><strong>{coverage["observations"]}</strong><p class="meta">One nominal weekday omitted. Not a verified holiday.</p></article>
<article class="card"><h3>Generated strategy compounded return</h3><strong>{_number(n["strategy"]["total_return"])}</strong><p class="meta">Not a result from a market or strategy deployment.</p></article>
<article class="card"><h3>Generated benchmark compounded return</h3><strong>{_number(n["benchmark"]["total_return"])}</strong><p class="meta">Matched declared daily support.</p></article>
<article class="card"><h3>Generated maximum drawdown</h3><strong>{_number(n["strategy"]["max_drawdown"])}</strong><p class="meta">Observed synthetic path only.</p></article></div>
<p class="callout"><strong>Scope:</strong> These synthetic figures are descriptive arithmetic, not evidence of alpha or future performance.
Native source replay verified a {count}-file local inventory; this presentation itself exports neither raw rows nor private commitments.</p></section>
<section id="workflow" aria-labelledby="workflow-title"><p class="eyebrow">02 / Workflow</p><h2 id="workflow-title">Eight concrete actions</h2>
<ol class="steps">{step_html}</ol></section>
<section id="costs" aria-labelledby="costs-title"><p class="eyebrow">03 / Example</p><h2 id="costs-title">Explicit cost sensitivity, not execution simulation</h2>
<div class="panel"><table><caption>Generated compounded strategy return after hypothetical cost per one-way turnover</caption>
<thead><tr><th scope="col">Cost (basis points)</th><th scope="col">Compounded return</th></tr></thead><tbody>{rows}</tbody></table>
<p class="meta">Costs are applied additively to each daily return using start-NAV turnover. The benchmark is unchanged.
No actual spread, fees, market impact or liquidity is established.</p></div></section>
<section id="evaluate" aria-labelledby="evaluate-title"><p class="eyebrow">04 / Evaluation</p><h2 id="evaluate-title">What a reviewer can do locally</h2>
<details open><summary>Run the generated trial and independently verify it</summary>
<pre><code>python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey</code></pre>
<p>Retain the printed completion pin separately; inspect the generated journey and native output. Then run:</p>
<pre><code>python scripts/demo_generated_return_journey.py --output-dir artifacts/generated-return-journey --verify-completion-sha256 YOUR_SAVED_PIN</code></pre></details>
<details><summary>Test a meaningful acceptance condition</summary><p>Confirm both routes agree, then on a disposable copy change one generated input or status record.
Verification should refuse rather than silently accept a changed source. Do not edit the original record.</p></details>
<details><summary>Propose an authorized pilot</summary><p>Define one bounded evaluation task, independently supplied originals, expected dates, fees, flows and source authorization.
Record actual reviewer completion and errors only after consent. No measured buyer timing or savings exists here.</p></details></section>
<section id="limits" aria-labelledby="limits-title"><p class="eyebrow">05 / Boundaries</p><h2 id="limits-title">What this does not establish</h2>
<div class="panel"><ul><li>Actual independent investment validation, provenance, information availability, training leakage or real-world performance.</li>
<li>Buyer adoption, willingness to pay, time savings, revenue or valuation.</li><li>Rights clearance, software license grant, production readiness or permission to share externally.</li>
<li>Live trading, transaction authorization or execution.</li></ul><p><strong>Do not send, publish or upload this private local preview.</strong></p></div></section>
</main><footer><div class="wrap">QuantAI · Local generated software demonstration · No external resources loaded</div></footer></body></html>
''').encode()


def _target(output, source, exists):
    target = paths._checked_local_path(output, exists=exists)
    journey.must(target.suffix==".html" and paths.DIRECTORY.fullmatch(target.stem) is not None
                 and not paths.DEVICE.fullmatch(target.stem), "safe HTML basename required")
    journey.must(not target.is_relative_to(paths._output_path(source)), "output must stay outside evidence inventory")
    if target.is_relative_to(paths.ROOT):
        rel = target.relative_to(paths.ROOT)
        journey.must(len(rel.parts)>=2 and rel.parts[0]=="artifacts", "local output must remain in ignored artifacts")
    return target


def create(source, expected, output):
    target = _target(output, source, False)
    if target.exists() or target.is_symlink():
        raise FileExistsError("fresh standalone presentation required")
    data = render(source, expected)
    journey.must(len(data)<=REPORT_CAP, "presentation size bound")
    write_receipt(target, data)
    journey.must(paths.read_bounded(target, REPORT_CAP)==data, "presentation readback mismatch")
    return {"report_sha256":paths._sha(data), "generated_only":True, "external_sharing_cleared":False}


def verify(source, expected, output, report_pin):
    target = _target(output, source, True)
    raw = paths._read_pin(target, report_pin, REPORT_CAP)
    journey.must(raw==render(source, expected), "presentation differs from exact generated source replay")
    return {"report_sha256":report_pin, "verified":True, "generated_only":True, "external_sharing_cleared":False}
