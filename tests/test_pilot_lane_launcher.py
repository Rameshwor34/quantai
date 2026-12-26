"""Generated launch requires exact selected scope and complete output integrity."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.research import pilot_lane_launcher as m

REV='a'*40
PIN='b'*64


def doc(required):
    request={'required':required,'optional':['web_customer_workflow']}
    return {'schema':'quantai-private-pilot-scope-decision-v1','scope':'generated_internal_only_no_customer','revision':REV,'request_sha256':PIN,'authorization':m.selector.AUTH,
            'required':required,'evidence':{k:{} for k in m.selector.LANES},'selection':m.selector.select(request,set(m.selector.LANES))}


@pytest.mark.parametrize('lanes',[(),('risk_arithmetic',),('return_audit','risk_arithmetic'),('return_audit','return_audit'),('x',),('risk_arithmetic','return_audit')])
def test_refuse_scope_escalation(lanes):
    with pytest.raises(ValueError):
        m.admit(doc(['date_support']),lanes,REV,PIN)


def test_one_and_two_lane_selection():
    assert m.admit(doc(['date_support']),('return_audit',),REV,PIN)['decision']=='minimal_generated_internal_scope'
    # Canonical order is lexicographic.
    assert m.admit(doc(['date_support','hypothetical_stress']),('return_audit','risk_arithmetic'),REV,PIN)


def test_scope_withheld_and_wrong_revision():
    with pytest.raises(ValueError):
        m.admit(doc(['live_execution']),('return_audit',),REV,PIN)
    with pytest.raises(ValueError):
        m.admit(doc(['date_support']),('return_audit',),'c'*40,PIN)


def test_scope_cannot_claim_external_permission():
    d=doc(['date_support'])
    d['authorization']={**d['authorization'],'external_sharing':True}
    with pytest.raises(ValueError):
        m.admit(d,('return_audit',),REV,PIN)


def test_return_only_replay_and_output_tamper(tmp_path,monkeypatch):
    scope=tmp_path/'scope'
    scope.mkdir()
    raw=json.dumps(doc(['date_support'])).encode()
    (scope/m.selector.JSON).write_bytes(raw)
    pin=m.paths._sha(raw)
    calls=[]
    monkeypatch.setattr(m.selector,'verify',lambda *a:{'verified':True})
    monkeypatch.setattr(m,'return_files',lambda *a:calls.append('return') or {'return-overview.html':b'generated'})
    monkeypatch.setattr(m,'risk_files',lambda *a:pytest.fail('unselected output executed'))
    output=tmp_path/'output'
    args=(Path('.'),REV,tmp_path/'request.json',PIN,scope,pin,('return_audit',),output)
    result=m.create(*args)
    assert m.verify(*args,result['launch_sha256'])['verified'] and calls==['return','return']
    assert not any(json.loads((output/m.COMPLETE).read_bytes())['authorization'].values())
    with pytest.raises(FileExistsError):
        m.create(*args)
    (output/'return-overview.html').write_bytes(b'changed')
    with pytest.raises(ValueError):
        m.verify(*args,result['launch_sha256'])


def test_refuse_invalid_scope_pin_and_partial(tmp_path):
    scope=tmp_path/'scope'
    scope.mkdir()
    (scope/m.selector.JSON).write_bytes(json.dumps(doc(['date_support'])).encode())
    output=tmp_path/'output'
    args=(Path('.'),REV,tmp_path/'request.json',PIN,scope,'0'*64,('return_audit',),output)
    with pytest.raises(ValueError):
        m.create(*args)
    assert not output.exists()
    output.mkdir()
    with pytest.raises((OSError,ValueError)):
        m.verify(*args,'0'*64)


def test_risk_malformed_receipt_refusal(monkeypatch):
    monkeypatch.setattr(m,'risk_blob',lambda *a:{'completion':'e30=','files':{}})
    with pytest.raises(ValueError):
        m.risk_files(Path('.'),REV,{'completion_sha256':'0'*64})


def test_clean_checkout_cli_help():
    root=Path(__file__).resolve().parents[1]
    env={k:v for k,v in os.environ.items() if k.upper()!='PYTHONPATH'}
    p=subprocess.run([sys.executable,'-I','-S','-B',str(root/'scripts/launch_selected_private_pilot.py'),'--help'],cwd=root,env=env,capture_output=True,timeout=15,check=False)
    assert p.returncode==0 and b'--scope-sha256' in p.stdout
