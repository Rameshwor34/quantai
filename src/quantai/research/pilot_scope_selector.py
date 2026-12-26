"""Select the smallest independently demonstrated private pilot lane set, not a sales score."""
from __future__ import annotations

import io
import itertools
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import current_return_trial_bundle as bundle
from quantai.research import design_partner_acceptance as risk
from quantai.research import private_validation_project as paths
from quantai.research import return_trial_support as support
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.npm_lock_audit import git_blob

SCHEMA="quantai-private-pilot-scope-request-v1"
JSON="pilot-scope.json"
GUIDE="pilot-scope.md"
CAP=65536
LANES={
    "return_audit": ("date_support","matched_benchmark","hypothetical_costs","private_backup_reverify"),
    "risk_arithmetic": ("paired_nav","declared_fill_reconciliation","portfolio_valuation","hypothetical_stress"),
}
DEFER={
    "forecast_operational":"Define actual permitted forecast input and labels, validate representative support; a fixture is not deployment evidence.",
    "shared_account_linkage":"Obtain explicitly linked, authorized source identities and a reconciliation contract; existing four fixtures are separate.",
    "web_customer_workflow":"Resolve required runtime/release gates and demonstrate actual consented browser task before expanding scope.",
    "live_execution":"Outside this pilot; no live orders, account credentials or connectivity.",
}
TASKS=set(itertools.chain.from_iterable(LANES.values()))|set(DEFER)
AUTH=dict.fromkeys(("external_sharing","commercial_release","actual_customer_acceptance","legal_clearance","production_approval","actual_orders","valuation"),False)
RISK_EXTRA=("research/design_partner_acceptance","research/equity_curve_intake","research/private_project_html_review","multicurrency/private_stress","multicurrency/stress_review")
RISK_CODE="""import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'src'))
def guard(event,args):
    if event.startswith('socket.') or event in ('subprocess.Popen','os.system'):
        raise PermissionError('network and child launch blocked')
sys.addaudithook(guard)
from quantai.research import design_partner_acceptance as native
from quantai.paper.model import strict_json,canonical
files,raw=native.compose()
body=strict_json(raw)
assert body['mode']=='generated_fixture_rehearsal' and body['workflow_acceptance']=='supported_arithmetic_pass'
assert body['cross_workflow_account_linkage_asserted'] is False and not any(body['authorization'].values())
assert body['status']['paired_nav']=='validated_local_arithmetic'
assert body['status']['executed_ledger']=='matched_declared_snapshots'
assert body['status']['valuation']=='complete_descriptive'
assert body['status']['stress']=='complete_descriptive_sensitivity'
print(canonical({'completion_sha256':native._sha(raw),'statuses':body['status']}).decode())
"""


def must(ok,message):
    if not ok:
        raise ValueError(message)


def request(raw):
    doc=paths._fields(strict_json(raw),{"schema","required","optional"})
    must(doc["schema"]==SCHEMA,"unsupported request schema")
    for name in ("required","optional"):
        ids=doc[name]
        must(type(ids) is list and len(ids)<=len(TASKS) and all(type(x) is str and x in TASKS for x in ids),"unknown or oversized task list")
        must(len(set(ids))==len(ids),"duplicate task")
    must(bool(doc["required"]) and not set(doc["required"])&set(doc["optional"]),"nonempty disjoint requirements needed")
    return doc


def select(doc,available):
    must(set(available)<=set(LANES),"unknown evidence lane")
    required=set(doc["required"])
    optional=set(doc["optional"])
    choices=[]
    for size in range(len(available)+1):
        for chosen in itertools.combinations(sorted(available),size):
            coverage=set(itertools.chain.from_iterable(LANES[k] for k in chosen))
            if required<=coverage:
                choices.append({"lanes":list(chosen),"required_covered":sorted(required),"optional_covered":sorted(coverage&optional),"unneeded_scope":sorted(coverage-required-optional)})
        if choices:
            break
    reachable=set(itertools.chain.from_iterable(LANES[k] for k in available))
    return {"decision":"minimal_generated_internal_scope" if choices else "required_scope_not_demonstrated",
            "minimal_lane_sets":choices,"required_not_demonstrated":sorted(required-reachable),
            "optional_not_in_any_minimal_set":sorted(optional-set(itertools.chain.from_iterable(x['optional_covered'] for x in choices))),
            "deferred_requirements":{k:DEFER[k] for k in sorted((required|optional)&set(DEFER))},
            "unavailable_lane_tasks":sorted((required|optional)-reachable-set(DEFER))}


def return_evidence(repo,revision):
    payload=bundle.payload(repo,revision)
    archive=bundle.archive_bytes(revision,payload)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        members={name:z.read(name) for name in z.namelist()}
    marker,artifacts=support.fresh_reference(members)
    complete=strict_json(artifacts['artifacts/trial-complete.json'])
    challenge=strict_json(artifacts['artifacts/challenges/evaluator-challenges.json'])
    must(marker['completion_sha256']==paths._sha(artifacts['artifacts/trial-complete.json']) and complete['verified'] is True
         and challenge['technical_gates_completed']==8 and challenge['observed_human_evaluations']==0
         and not any(challenge['authorization'].values()),'generated return evidence scope mismatch')
    return {'status':'passed_generated_local','archive_sha256':paths._sha(archive),'completion_sha256':marker['completion_sha256'],
            'technical_controls':8,'archive_source_files':len(bundle.ALLOW),'observed_human_evaluations':0}


def risk_evidence(repo,revision):
    # Exact current source and fixed generated fixture files only; no retained archive or external input.
    files={n:v for n,v in bundle.sources(repo,revision).items() if n.startswith('src/')}
    for mod in RISK_EXTRA:
        name=f'src/quantai/{mod}.py'
        files[name]=git_blob(repo,revision,name)
    for name,pin in risk.DEMO.values():
        raw=git_blob(repo,revision,name)
        must(paths._sha(raw)==pin,'generated fixture differs from reviewed input')
        files[name]=raw
    must(len(files)<=64 and sum(map(len,files.values()))<=bundle.CAP,'risk source closure exceeds bound')
    with tempfile.TemporaryDirectory(prefix='quantai-risk-pilot-') as tmp:
        root=Path(tmp)
        for n,v in files.items():
            p=root/n
            p.parent.mkdir(parents=True,exist_ok=True)
            write_receipt(p,v)
        bundle.buyer._inventory(root,files)
        cp=subprocess.run([sys.executable,'-I','-S','-B','-c',RISK_CODE],cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=60,check=False)
        must(cp.returncode==0 and 0<len(cp.stdout)<=CAP,'fixed generated risk rehearsal did not complete')
        body=strict_json(cp.stdout)
        paths._pin(body['completion_sha256'])
        bundle.buyer._inventory(root,files)
    return {'status':'passed_generated_local','source_inventory_sha256':paths._sha(canonical({n:paths._sha(v) for n,v in sorted(files.items())})),
            'source_and_fixture_files':len(files),'completion_sha256':body['completion_sha256'],'technical_controls':4,
            'cross_workflow_account_linkage':False,'observed_human_evaluations':0}


def compose(repo,revision,request_path,pin):
    raw=paths._read_pin(request_path,pin,CAP)
    doc=request(raw)
    # Always compare the same fixed two lanes before choosing a minimal boundary.
    evidence={'return_audit':return_evidence(repo,revision),'risk_arithmetic':risk_evidence(repo,revision)}
    selection=select(doc,set(evidence))
    must(paths._read_pin(request_path,pin,CAP)==raw,'request changed')
    body={'schema':'quantai-private-pilot-scope-decision-v1','request_sha256':pin,'revision':revision,
          'scope':'generated_internal_only_no_customer','evidence':evidence,'selection':selection,
          'required':sorted(doc['required']),'optional':sorted(doc['optional']),
          'external_gate':'withheld_pending_owner_rights_and_consented_evaluator','root_license_file':'missing_at_reviewed_commit',
          'build_rule':'Extend only for a newly declared required task not demonstrated, after an authorized evaluator and precise acceptance criteria; optional tasks defer.',
          'authorization':dict(AUTH)}
    lines=['# Private pilot boundary','',f"Decision: {selection['decision']}",'',
           'Generated technical demonstrations only; no customer evidence or clearance.', '', '## Smallest internal scope']
    for choice in selection['minimal_lane_sets']:
        lines.append('- '+', '.join(choice['lanes'])+'; required: '+', '.join(choice['required_covered']))
    lines+=['','## Defer / missing requirements',*['- '+x for x in selection['required_not_demonstrated']],
            *['- '+x for x in selection['optional_not_in_any_minimal_set']], '', '## Build or defer',body['build_rule'],'',
            'External evaluation remains blocked pending independent rights and owner review and evaluator consent. No customer data, deployment or trades.']
    return {JSON:canonical(body)+b'\n',GUIDE:('\n'.join(lines)+'\n').encode()}


def create(repo,revision,request_path,pin,output):
    output=paths._output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('fresh output required')
    files=compose(repo,revision,request_path,pin)
    output.mkdir()
    write_receipt(output/GUIDE,files[GUIDE])
    write_receipt(output/JSON,files[JSON])
    paths._readback(output,files)
    return {'scope_sha256':paths._sha(files[JSON]),'selection':strict_json(files[JSON])['selection']['decision']}


def verify(repo,revision,request_path,pin,output,expected):
    output=paths._output_path(output)
    observed=paths._read_pin(output/JSON,expected,CAP)
    files=compose(repo,revision,request_path,pin)
    must(observed==files[JSON],'decision differs from independently recomputed evidence')
    paths._readback(output,files)
    return {'verified':True,'scope_sha256':expected}
