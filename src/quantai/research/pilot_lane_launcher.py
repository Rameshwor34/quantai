"""Launch selected generated-only pilot lane and keep exact useful local outputs."""
from __future__ import annotations

import base64
import io
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from quantai.paper.model import canonical, strict_json
from quantai.research import current_return_trial_bundle as bundle
from quantai.research import design_partner_acceptance as risk
from quantai.research import pilot_scope_selector as selector
from quantai.research import private_validation_project as paths
from quantai.research import return_trial_support as support
from quantai.research.external_strategy_validation import write_receipt
from quantai.research.npm_lock_audit import git_blob

COMPLETE='launch-complete.json'
START='START_HERE.md'
CAP=2*1024*1024
RETURN_EXPORT={
    'artifacts/overview.html':'return-overview.html',
    'artifacts/challenges/evaluator-challenges.html':'return-challenges.html',
    'artifacts/challenges/evaluator-challenges.json':'return-challenges.json',
    'artifacts/journey/direct/integration-summary.html':'return-integration.html',
    'artifacts/journey/parity/workflow-parity.json':'return-parity.json',
    'artifacts/journey/backup.zip':'return-generated-job-backup.zip',
    'artifacts/journey/PRIVATE-journey-complete.json':'PRIVATE-return-journey-reference.json',
    'artifacts/trial-complete.json':'PRIVATE-return-trial-reference.json',
}
RISK_FILES={'nav-receipt.json','ledger-receipt.json','portfolio-receipt.json','stress-receipt.json','stress-review.json','stress-review.html'}
# Same fixed reviewed risk child contract, adding only base64 output encoding.
RISK_EXPORT=selector.RISK_CODE.rsplit('print(',1)[0]+"""import base64
print(canonical({'completion':base64.b64encode(raw).decode(),'files':{n:base64.b64encode(v).decode() for n,v in files.items()}}).decode())
"""


def must(ok,message):
    if not ok:
        raise ValueError(message)


def admit(doc,lanes,revision,request_pin):
    must(doc['schema']=='quantai-private-pilot-scope-decision-v1' and doc['scope']=='generated_internal_only_no_customer'
         and doc['revision']==revision and doc['request_sha256']==request_pin and not any(doc['authorization'].values()),'scope decision identity mismatch')
    must(type(lanes) is tuple and bool(lanes) and all(type(x) is str and x in selector.LANES for x in lanes)
         and tuple(sorted(set(lanes)))==lanes,'explicit uniquely sorted supported lanes required')
    selection=doc['selection']
    must(selection['decision']=='minimal_generated_internal_scope' and not selection['required_not_demonstrated']
         and list(lanes) in [x['lanes'] for x in selection['minimal_lane_sets']], 'selected lanes not an exact minimal admitted scope')
    return selection


def return_files(repo,revision,expected):
    archive=bundle.archive_bytes(revision,bundle.payload(repo,revision))
    must(paths._sha(archive)==expected['archive_sha256'],'return source archive commitment changed')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        members={n:z.read(n) for n in z.namelist()}
    first,artifacts=support.fresh_reference(members)
    must(first['completion_sha256']==expected['completion_sha256'] and paths._sha(artifacts['artifacts/trial-complete.json'])==expected['completion_sha256'], 'return replay differs from scope evidence')
    complete=strict_json(artifacts['artifacts/trial-complete.json'])
    must(complete['verified'] is True and complete['scope']=='generated_only_no_buyer','unexpected return scope')
    must(set(RETURN_EXPORT)<=set(artifacts),'return presentation missing')
    return {name:artifacts[source] for source,name in RETURN_EXPORT.items()}


def risk_blob(repo,revision,expected):
    files={n:v for n,v in bundle.sources(repo,revision).items() if n.startswith('src/')}
    for mod in selector.RISK_EXTRA:
        n=f'src/quantai/{mod}.py'
        files[n]=git_blob(repo,revision,n)
    for n,pin in risk.DEMO.values():
        data=git_blob(repo,revision,n)
        must(paths._sha(data)==pin,'fixed risk source fixture differs')
        files[n]=data
    must(len(files)==expected['source_and_fixture_files'] and len(files)<=64 and sum(map(len,files.values()))<=CAP
         and paths._sha(canonical({n:paths._sha(v) for n,v in sorted(files.items())}))==expected['source_inventory_sha256'], 'risk source inventory differs')
    with tempfile.TemporaryDirectory(prefix='quantai-pilot-launch-risk-') as tmp:
        root=Path(tmp)
        for n,v in files.items():
            p=root/n
            p.parent.mkdir(parents=True,exist_ok=True)
            write_receipt(p,v)
        bundle.buyer._inventory(root,files)
        cp=subprocess.run([sys.executable,'-I','-S','-B','-c',RISK_EXPORT],cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=60,check=False)
        must(cp.returncode==0 and 0<len(cp.stdout)<=CAP,'fixed risk output replay failed')
        bundle.buyer._inventory(root,files)
    return strict_json(cp.stdout)


def risk_files(repo,revision,expected):
    obj=paths._fields(risk_blob(repo,revision,expected),{'completion','files'})
    raw=base64.b64decode(obj['completion'],validate=True)
    must(paths._sha(raw)==expected['completion_sha256'],'risk completion differs from selected evidence')
    manifest=strict_json(raw)
    must(manifest['mode']=='generated_fixture_rehearsal' and manifest['workflow_acceptance']=='supported_arithmetic_pass'
         and manifest['cross_workflow_account_linkage_asserted'] is False and not any(manifest['authorization'].values()),'risk receipt scope differs')
    provided=paths._fields(obj['files'],RISK_FILES)
    files={n:base64.b64decode(v,validate=True) for n,v in provided.items()}
    must(set(manifest['files'])==RISK_FILES and manifest['files']=={n:{'sha256':paths._sha(v),'bytes':len(v)} for n,v in files.items()},'risk native receipt commitments differ')
    return {**{'risk-'+n:v for n,v in files.items()},'PRIVATE-risk-completion.json':raw}


def compose(repo,revision,request,request_pin,scope_dir,scope_pin,lanes):
    scope_dir=paths._output_path(scope_dir)
    raw=paths._read_pin(scope_dir/selector.JSON,scope_pin,selector.CAP)
    doc=strict_json(raw)
    selection=admit(doc,lanes,revision,request_pin)
    must(selector.verify(repo,revision,request,request_pin,scope_dir,scope_pin)['verified'],'scope independent verification failed')
    files={}
    if 'return_audit' in lanes:
        files.update(return_files(repo,revision,doc['evidence']['return_audit']))
    if 'risk_arithmetic' in lanes:
        files.update(risk_files(repo,revision,doc['evidence']['risk_arithmetic']))
    must(paths._read_pin(scope_dir/selector.JSON,scope_pin,selector.CAP)==raw,'scope changed during launch')
    lines=['# Open the selected generated pilot','', 'Private locally generated examples only. No customer data, distribution or commercial rights.','']
    if 'return_audit' in lanes:
        lines+=['- Open [Return overview](return-overview.html), then [technical controls](return-challenges.html) and [integration example](return-integration.html).','- The generated backup is a private example; the launcher already independently replays and verifies the original generated workflow. The exported reference manifests document the original full native tree, not this subset.']
    if 'risk_arithmetic' in lanes:
        lines+=['- Open [hypothetical stress review](risk-stress-review.html). Other native JSON receipts show separate generated NAV, fill, valuation and stress arithmetic; they are not linked accounts.']
    lines+=['','Optional requirements deferred: '+(', '.join(selection['optional_not_in_any_minimal_set']) or 'none'),'', 'Do not import actual sources into this launcher. Rights and consent must be reviewed separately.']
    files[START]=('\n'.join(lines)+'\n').encode()
    must(len(files)<=16 and sum(map(len,files.values()))<=CAP and all(0<len(v)<=paths.MAX_RECEIPT_BYTES for v in files.values()),'launch output bound exceeded')
    body={'schema':'quantai-private-selected-pilot-launch-v1','scope':'generated_only_no_customer','revision':revision,'request_sha256':request_pin,'scope_sha256':scope_pin,
          'lanes':list(lanes),'required':doc['required'],'deferred_optional':selection['optional_not_in_any_minimal_set'],
          'source_reverified':True,'selected_native_outputs_replayed':True,'retained_original_source_or_customer_data':False,
          'files':{n:{'bytes':len(v),'sha256':paths._sha(v)} for n,v in sorted(files.items())},'authorization':dict(selector.AUTH)}
    files[COMPLETE]=canonical(body)+b'\n'
    return files


def create(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,output):
    output=paths._output_path(output)
    must(not output.is_relative_to(paths._output_path(scope_dir)),'output inside source scope prohibited')
    if output.exists() or output.is_symlink():
        raise FileExistsError('fresh output required')
    files=compose(repo,revision,request,request_pin,scope_dir,scope_pin,lanes)
    output.mkdir()
    for n in sorted(set(files)-{COMPLETE}):
        write_receipt(output/n,files[n])
    write_receipt(output/COMPLETE,files[COMPLETE])
    paths._readback(output,files)
    return {'launch_sha256':paths._sha(files[COMPLETE]),'selected_lanes':list(lanes),'output_files':len(files),'external_sharing':False}


def verify(repo,revision,request,request_pin,scope_dir,scope_pin,lanes,output,expected):
    output=paths._output_path(output)
    observed=paths._read_pin(output/COMPLETE,expected,selector.CAP)
    files=compose(repo,revision,request,request_pin,scope_dir,scope_pin,lanes)
    must(observed==files[COMPLETE],'launch differs from independent replay')
    paths._readback(output,files)
    return {'verified':True,'launch_sha256':expected}
