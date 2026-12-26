"""Bounded same-fixture comparison: reviewed OpenStatz arithmetic expressions, not package execution."""
from __future__ import annotations

import ast
import math
from fractions import Fraction
from html import escape

from quantai.paper.model import canonical, strict_json
from quantai.research import generated_return_journey as journey
from quantai.research import private_validation_project as paths
from quantai.research.external_strategy_validation import write_receipt

REV="b8b0459a8ee55f124112b5e83598d669c8c63409"
PINS={
    "README.md.txt":"21cfde893cb1f802f97dcd31bf33a6b8723c206dca14a72ebc8b63f0f85774dd",
    "NOTICE.txt":"cfc3fe03b8578cdeac72a07897d0f5c1b5dc4a7d17c1eec700b7ef38cbe22ee3",
    "LICENSE.txt.txt":"cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "pyproject.toml.txt":"dd60f7233291fe242772d0aecad6fecec40bb4cfbbe45c8b910bd70f4ed2220c",
    "openstatz-stats.py.txt":"a3b6744fb32b3dca2a56f71c21188995760a03e64944eb0fb65ed2d71405add8",
    "openstatz-utils.py.txt":"9df4169c17a9fd3b36f0ebdc404a83207db8db339b2085977189b495a9cf91d2",
    "openstatz-reports.py.txt":"a254808d91469e896aaeb9e0e63677d19e212dea19ffe8cdce475321ee2a033f",
    "docs-app.md.txt":"5feef638ed339844a2398959f49803d9d8d8ca7c868470dc96640f68ca334ee7",
    "docs-parity.md.txt":"ae076413cb8700bcf44fd1a262d6931a4622e4a0dd59a9681ba765e6986c4ecb",
    "openstatz-app-schemas.py.txt":"558f1f399e435cd43f1c343c9923b5ce9850ce19c13758f109fffde39f543f72",
    "openstatz-app-serializers.py.txt":"2ad876afe7c5d1cf18d239d0df9ac070817dede673914becf857f29ebec3320d",
    "openstatz-app-server.py.txt":"65d45cbf798c8154fb606d3ff59ea8274a2e22812ce50f46e324df882faa556a",
    "openstatz-app-static_report.py.txt":"7b2e287c5105b16a2845425e4f09f9d82afbc59fcf585a3a3fa002b138c18f2e",
}
JSON="openstatz-comparison.json"
HTML="openstatz-comparison.html"
CAP=256*1024
AUTH=dict.fromkeys(("full_competitor_execution","feature_absence_proven","superiority_proven","customer_adoption",
                    "source_rights_for_quantai","commercial_release","external_sharing","valuation","actual_orders"),False)


def must(ok,message):
    if not ok:
        raise ValueError(message)


def source_snapshot(directory):
    directory=paths._output_path(directory)
    paths._directory(directory)
    paths._inventory(directory,set(PINS))
    files={name:paths._read_pin(directory/name,pin,CAP) for name,pin in PINS.items()}
    must(sum(map(len,files.values()))<=512*1024,"public source byte bound")
    return files


def expression(source,name):
    # Security boundary: execute only a single reviewed arithmetic expression, not function
    # initialization, docstring, decorators, imports, annotations or any other vendor statement.
    expected={"comp":"returns.add(1).prod(axis=0) - 1","compsum":"returns.add(1).cumprod(axis=0) - 1"}
    must(name in expected,"only two reviewed arithmetic functions")
    tree=ast.parse(source.decode("utf-8"))
    matches=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    must(len(matches)==1,"expected unique reviewed definition")
    body=matches[0].body
    if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
        body=body[1:]
    must(len(body)==1 and isinstance(body[0],ast.Return),"unexpected arithmetic source body")
    actual=ast.Expression(body[0].value)
    approved=ast.parse(expected[name],mode="eval")
    must(ast.dump(actual,include_attributes=False)==ast.dump(approved,include_attributes=False),"unreviewed expression")
    return compile(ast.fix_missing_locations(actual),"<reviewed public arithmetic expression>","eval")


def evaluate(code, series):
    # Sole approved operands are fresh locally constructed pandas Series of synthetic floats.
    import pandas as pd
    must(type(series) is pd.Series and len(series)==4 and series.dtype.kind=="f"
         and all(math.isfinite(float(x)) for x in series),"fixed synthetic series required")
    return eval(code,{"__builtins__":{}},{"returns":series})


def product(values):
    result=Fraction(1)
    for x in values:
        result*=1+x
    return result-1


def compose(public_source,source,source_pin):
    source_files=source_snapshot(public_source)
    must(journey.verify(source,source_pin)["verified"],"generated QuantAI replay failed")
    marker=strict_json(paths._read_pin(source/journey.COMPLETE,source_pin,journey.CAP))
    files=journey.inventory(source,True)
    must(marker["scope"]=="generated_only_no_actual_buyer"
         and marker["files"]=={n:{"sha256":paths._sha(v),"bytes":len(v)} for n,v in files.items()},
         "generated source inventory mismatch")
    native=strict_json(files["direct/"+journey.direct.NATIVE])
    # No raw source is passed into OpenStatz or written to this report; these are the exact
    # fixed generated values already independently replayed by native QuantAI.
    s=[Fraction(1,100),Fraction(-2,100),Fraction(0),Fraction(3,100)]
    b=[Fraction(2,1000),Fraction(1,1000),Fraction(-5,1000),Fraction(1,100)]
    turnover=[Fraction(1,10),Fraction(2,10),Fraction(0),Fraction(15,100)]
    import pandas as pd
    original=source_files["openstatz-stats.py.txt"]
    comp=expression(original,"comp")
    compsum=expression(original,"compsum")
    observed=[]
    for role,values in (("strategy",s),("benchmark",b)):
        series=pd.Series([float(x) for x in values],dtype=float)
        final=float(evaluate(comp,series))
        cumulative=[float(x) for x in evaluate(compsum,series)]
        oracle=product(values)
        must(abs(final-float(oracle))<=1e-12 and abs(native[role]["total_return"]-final)<=1e-12
             and len(cumulative)==4 and all(abs(x-float(product(values[:i+1])))<=1e-12
                                            for i,x in enumerate(cumulative)),"compounding parity mismatch")
        observed.append({"role":role,"reviewed_expression_total_return":final,
                         "quantai_native_total_return":native[role]["total_return"],
                         "exact_oracle_fraction":[oracle.numerator,oracle.denominator],
                         "all_four_cumulative_points_match_oracle":True})
    costs=[]
    for row in native["cost_sensitivity"]["scenarios"]:
        bp=row["cost_bps"]
        net=[x-Fraction(bp,10000)*t for x,t in zip(s,turnover,strict=True)]
        oracle=product(net)
        must(abs(row["strategy"]["total_return"]-float(oracle))<=1e-12,"cost convention hand oracle")
        costs.append({"basis_points":bp,"quantai_native_total_return":row["strategy"]["total_return"],
                      "exact_oracle_fraction":[oracle.numerator,oracle.denominator]})
    must(native["coverage"]["observations"]==4 and native["coverage"]["unobserved_nominal_slots"]==1
         and abs(native["strategy"]["max_drawdown"]-.02)<=1e-12
         and [x["basis_points"] for x in costs]==[0,5,10,25,50],"generated scope mismatch")
    must(source_snapshot(public_source)==source_files and journey.inventory(source,True)==files,
         "original evidence changed")
    return {
        "schema":"quantai-openstatz-generated-scope-comparison-v1","scope":"generated_same_fixture_partial_expression_only",
        "official_public_revision":REV,"reviewed_public_files":len(PINS),
        "official_license_declaration":"Apache-2.0 with NOTICE attribution to QuantStats",
        "observed_runtime":{"pandas":pd.__version__,"declared_pandas_range":">=1.5.0,<3",
                            "range_met":(1,5)<=tuple(int(x) for x in pd.__version__.split(".")[:2])<(3,0)},
        "method":"Only pinned comp/compsum return expressions on fresh synthetic pandas Series; no OpenStatz import, package install, dashboard, API or source module execution.",
        "returns":observed,"numeric_tolerance_absolute":1e-12,"generated_observations":4,
        "missing_nominal_weekdays":1,"quantai_drawdown_loss_magnitude":native["strategy"]["max_drawdown"],
        "cost_sensitivity":costs,
        "scope_matrix":[
            {"topic":"Portfolio analytics","openstatz":"Official README/docs and static report source show own-data offline interactive tear sheet, risk/seasonality/distribution and comparison features; full UI not exercised.","quantai":"Replayed local generated direct descriptive report and overview; no superiority claim."},
            {"topic":"Shared arithmetic","openstatz":"The two reviewed expression bodies numerically matched exact compounding oracle.","quantai":"Native same generated strategy and benchmark returns matched on fixed support."},
            {"topic":"Drawdown","openstatz":"Source uses negative drawdown with phantom starting baseline; full function not executed.","quantai":"Native positive loss magnitude 0.02 on this synthetic fixture; sign convention differs."},
            {"topic":"Expected support","openstatz":"Inspected AnalyzeRequest exposes shared supplied date axis and benchmark; reports benchmark helper can realign differing schedules. No full behavior test or absence claim.","quantai":"Caller-supplied expected ledger admitted exactly, missing nominal weekday explicitly reported, no imputation."},
            {"topic":"Cost policy","openstatz":"No comparable turnover scenario executed; no claim this feature is absent.","quantai":"Five additive start-NAV turnover sensitivities independently matched hand fraction oracle."},
            {"topic":"Privacy and status","openstatz":"Static HTML source embeds analysis data and inlines assets; not tested for privacy or leakage.","quantai":"Replayed generated categorical local status exchange; private native metrics separately retained."},
            {"topic":"Backup/restore","openstatz":"Not established by reviewed sources or execution; no absence inference.","quantai":"Whole generated journey includes exact redacted archive restore and separately replayed original generated native job."},
            {"topic":"Commercial relevance","openstatz":"No demand, pricing, adoption or security claim assessed; official Apache-2.0 plus attribution.","quantai":"Candidate hypothesis: validation and replay discipline alongside analytics, not an unsupported unique feature or valuation."},
        ],
        "authorization":dict(AUTH),
    }


def render(doc):
    rows="".join(f'<tr><th scope="row">{escape(x["topic"])}</th><td>{escape(x["openstatz"])}</td>'
                 f'<td>{escape(x["quantai"])}</td></tr>' for x in doc["scope_matrix"])
    returns="".join(f'<li>{escape(x["role"])}: {x["reviewed_expression_total_return"]:.9f} vs '
                    f'{x["quantai_native_total_return"]:.9f}</li>' for x in doc["returns"])
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Generated OpenStatz comparison</title>'
            f'<h1>Same synthetic returns, different evidence scopes</h1><p>Private research only; no full competitor '
            f'performance, feature absence, superiority, adoption, valuation or commercial release established.</p><ul>{returns}</ul>'
            f'<table><caption>Observed and source-reviewed scopes</caption><thead><tr><th scope="col">Topic</th>'
            f'<th scope="col">OpenStatz</th><th scope="col">QuantAI</th></tr></thead><tbody>{rows}</tbody></table></html>\n').encode()


def create(public_source,source,source_pin,output):
    output=paths._output_path(output)
    must(not output.is_relative_to(paths._output_path(source)) and not output.is_relative_to(paths._output_path(public_source)),
         "output inside evidence inventory")
    if output.exists() or output.is_symlink():
        raise FileExistsError("fresh comparison destination")
    doc=compose(public_source,source,source_pin)
    files={JSON:canonical(doc)+b"\n",HTML:render(doc)}
    output.mkdir()
    write_receipt(output/HTML,files[HTML])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {"comparison_sha256":paths._sha(files[JSON]),"generated_only":True,"full_competitor_executed":False}


def verify(public_source,source,source_pin,output,expected):
    output=paths._output_path(output)
    raw=paths._read_pin(output/JSON,expected,CAP)
    doc=compose(public_source,source,source_pin)
    files={JSON:canonical(doc)+b"\n",HTML:render(doc)}
    must(raw==files[JSON],"comparison differs from exact recomposition")
    paths._readback(output,files)
    return {"comparison_sha256":expected,"verified":True,"generated_only":True,"full_competitor_executed":False}
