"""Generated browser navigation link graph and source-preservation controls."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research import pilot_demo_navigation as m
from quantai.research import pilot_scope_selector as selector


def fixture(lanes):
    names={m.launch.START}
    required=[]
    if 'return_audit' in lanes:
        names|=m.handoff.RETURN_FILES
        required.append('date_support')
    if 'risk_arithmetic' in lanes:
        names|=m.handoff.RISK_FILES
        required.append('hypothetical_stress')
    files={n:('generated '+n).encode() for n in names}
    if 'return_audit' in lanes:
        files['return-challenges.json']=canonical({'technical_gates_completed':8,'observed_human_evaluations':0,'actual_buyer_acceptance':'not_established'})
    if 'risk_arithmetic' in lanes:
        files['PRIVATE-risk-completion.json']=canonical({'workflow_acceptance':'supported_arithmetic_pass','cross_workflow_account_linkage_asserted':False,'authorization':{'actual_orders':False}})
    body={'schema':'quantai-private-selected-pilot-launch-v1','scope':'generated_only_no_customer','revision':'a'*40,'request_sha256':'b'*64,'scope_sha256':'c'*64,
          'lanes':list(lanes),'required':required,'deferred_optional':['web_customer_workflow'],'source_reverified':True,'selected_native_outputs_replayed':True,
          'retained_original_source_or_customer_data':False,'files':m.handoff.inventory(files),'authorization':dict(selector.AUTH)}
    files[m.launch.COMPLETE]=canonical(body)+b'\n'
    return files,m.paths._sha(files[m.launch.COMPLETE])


@pytest.mark.parametrize('lanes',[('return_audit',),('risk_arithmetic',),('return_audit','risk_arithmetic')])
def test_exact_links_and_selected_scope(lanes):
    files,pin=fixture(lanes)
    html=m.render(files,pin)
    assert html==m.render(dict(reversed(list(files.items()))),pin)
    m.validate_links(html,set(files))
    assert (b'demo/return-overview.html' in html)==('return_audit' in lanes)
    assert (b'demo/risk-stress-review.html' in html)==('risk_arithmetic' in lanes)
    assert b'Customer web workflow' in html and b'No actual buyer' in html
    assert pin.encode() not in html and b'Content-Security-Policy' in html


@pytest.mark.parametrize('replacement',[b'https://example.invalid/',b'../escape',b'demo/unexpected.html'])
def test_external_or_wrong_target_refused(replacement):
    files,pin=fixture(('return_audit',))
    html=m.render(files,pin).replace(b'demo/return-overview.html',replacement)
    with pytest.raises(ValueError):
        m.validate_links(html,set(files))


def test_active_content_refused():
    files,pin=fixture(('return_audit',))
    html=m.render(files,pin).replace(b'</body>',b'<script>1</script></body>')
    with pytest.raises(ValueError):
        m.validate_links(html,set(files))


def test_exact_tree_and_tamper(tmp_path):
    files,pin=fixture(('return_audit',))
    html=m.render(files,pin)
    output=tmp_path/'navigation'
    output.mkdir()
    folder=output/m.DEMO
    folder.mkdir()
    for n,v in files.items():
        (folder/n).write_bytes(v)
    (output/m.INDEX).write_bytes(html)
    m.check_tree(output,files,html)
    (output/m.INDEX).write_bytes(html+b'changed')
    with pytest.raises(ValueError):
        m.check_tree(output,files,html)
    (output/m.INDEX).write_bytes(html)
    (folder/'extra.json').write_bytes(b'extra')
    with pytest.raises(ValueError):
        m.check_tree(output,files,html)


def test_false_return_status_repin_refused():
    files,pin=fixture(('return_audit',))
    files['return-challenges.json']=canonical({'technical_gates_completed':8,'observed_human_evaluations':1,'actual_buyer_acceptance':'not_established'})
    body=m.strict_json(files[m.launch.COMPLETE])
    del files[m.launch.COMPLETE]
    body['files']=m.handoff.inventory(files)
    files[m.launch.COMPLETE]=canonical(body)+b'\n'
    with pytest.raises(ValueError):
        m.render(files,m.paths._sha(files[m.launch.COMPLETE]))


def test_stripped_env_help():
    root=Path(__file__).resolve().parents[1]
    env={k:v for k,v in os.environ.items() if k.upper()!='PYTHONPATH'}
    p=subprocess.run([sys.executable,'-I','-S','-B',str(root/'scripts/build_private_pilot_navigation.py'),'--help'],cwd=root,env=env,capture_output=True,timeout=15,check=False)
    assert p.returncode==0 and b'build' in p.stdout and b'verify' in p.stdout
