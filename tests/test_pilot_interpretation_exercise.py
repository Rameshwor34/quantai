"""Generated-only interpretation cards, negative controls and local output safety."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from quantai.paper.model import canonical
from quantai.research import pilot_interpretation_exercise as m
from quantai.research.generated_evaluator_challenges import GATES


def fixture(lanes):
    names={m.nav.launch.START}
    required=[]
    if 'return_audit' in lanes:
        names|=m.handoff.RETURN_FILES
        required.append('date_support')
    if 'risk_arithmetic' in lanes:
        names|=m.handoff.RISK_FILES
        required.append('hypothetical_stress')
    files={n:('generated '+n).encode() for n in names}
    if 'return_audit' in lanes:
        files['return-parity.json']=canonical({'mode':'generated_fixture','declared_basis':'gross','matched_observations':4,'native_nominal_unobserved_slots':1,'all_native_descriptive_fields_equal':True,'native_parsed_observations_equal':True,'onboarding_preparation_dispatched_native':False,'authorization':{'actual_orders':False},'native_cost_scenario_count':5,'native_cost_sensitivity_status':'available','turnover_declared':True})
        files['return-challenges.json']=canonical({'technical_gates_completed':8,'observed_human_evaluations':0,'actual_buyer_acceptance':'not_established','authorization':{'actual_orders':False},'gates':[{'id':k,'outcome':'passed_generated_technical_control'} for k,v in GATES]})
    if 'risk_arithmetic' in lanes:
        files['risk-nav-receipt.json']=canonical({'status':'validated_local_arithmetic','coverage':{'paired_nav_observations':4,'contiguous_nominal_intervals':3},'normalization':{'return_intervals':3,'exact_endpoint_total_returns':{'strategy':'-19/250'}},'controls':{'initial_nav_anchor_not_return':True}})
        files['risk-ledger-receipt.json']=canonical({'status':'matched_declared_snapshots','cash_conservation':True,'inventory':{'conservation':True,'mismatch_count':0},'coverage':{'fill_count':3}})
        files['risk-stress-review.json']=canonical({'scenario_count':3,'baseline':{'status':'complete_descriptive'},'authorization':{'actual_orders':False},'scenario_reviews':[{'ordinal':i,'currency_price_shock_count':0,'fx_shock_count':0,'instrument_price_overlay_count':0,'status':'complete_descriptive_sensitivity','aggregate_identity_reviewed':True,'attribution_directions':{'total_change_base_minor':d}} for i,d in enumerate(['zero','decrease','increase'],1)]})
    body={'schema':'quantai-private-selected-pilot-launch-v1','scope':'generated_only_no_customer','revision':'a'*40,'request_sha256':'b'*64,'scope_sha256':'c'*64,
          'lanes':list(lanes),'required':required,'deferred_optional':['web_customer_workflow'],'source_reverified':True,'selected_native_outputs_replayed':True,
          'retained_original_source_or_customer_data':False,'files':m.handoff.inventory(files),'authorization':dict(m.handoff.selector.AUTH)}
    files[m.nav.launch.COMPLETE]=canonical(body)+b'\n'
    return files,m.paths._sha(files[m.nav.launch.COMPLETE])


def repin(files,name,field,value):
    d=m.strict_json(files[name])
    d[field]=value
    files[name]=canonical(d)
    body=m.strict_json(files.pop(m.nav.launch.COMPLETE))
    body['files']=m.handoff.inventory(files)
    files[m.nav.launch.COMPLETE]=canonical(body)+b'\n'
    return m.paths._sha(files[m.nav.launch.COMPLETE])


@pytest.mark.parametrize('lanes,count',[(('return_audit',),4),(('risk_arithmetic',),3),(('return_audit','risk_arithmetic'),7)])
def test_selected_cards_and_reveals(lanes,count):
    files,pin=fixture(lanes)
    html,n=m.render(files,pin,'browser-demo')
    assert n==count and html.count(b'<details>')==count
    assert b'No answers are collected' in html and b'<script' not in html and b'<form' not in html
    assert m.render(dict(reversed(list(files.items()))),pin,'browser-demo')==(html,n)
    assert (b'archive_and_restore' in html)==('return_audit' in lanes)
    assert ('−7.6%'.encode() in html)==('risk_arithmetic' in lanes)


@pytest.mark.parametrize('name,field,value',[('return-parity.json','matched_observations',3),('return-challenges.json','observed_human_evaluations',1),('risk-ledger-receipt.json','cash_conservation',False),('risk-stress-review.json','scenario_count',2)])
def test_repinned_false_evidence_refused(name,field,value):
    files,pin=fixture(('return_audit','risk_arithmetic'))
    pin=repin(files,name,field,value)
    with pytest.raises(ValueError):
        m.render(files,pin,'browser-demo')


def test_bad_sibling_name():
    files,pin=fixture(('return_audit',))
    for unsafe in ('../x','https://example.invalid','NUL'):
        with pytest.raises(ValueError):
            m.render(files,pin,unsafe)


def test_create_verify_no_overwrite_and_tamper(tmp_path,monkeypatch):
    navigation=tmp_path/'browser-demo'
    navigation.mkdir()
    html,count=m.render(*fixture(('return_audit',)),'browser-demo')
    monkeypatch.setattr(m,'compose',lambda *a:(html,count))
    output=tmp_path/m.NAME
    args=(tmp_path/'archive.zip','a'*64,'b'*64,navigation,'c'*64,output)
    r=m.create(*args)
    assert m.verify(*args,r['exercise_sha256'])['verified']
    with pytest.raises(FileExistsError):
        m.create(*args)
    output.write_bytes(html+b'tampered')
    with pytest.raises(ValueError):
        m.verify(*args,r['exercise_sha256'])
    with pytest.raises(ValueError):
        m.target(navigation,navigation/m.NAME,False)


def test_stripped_cli():
    root=Path(__file__).resolve().parents[1]
    env={k:v for k,v in os.environ.items() if k.upper()!='PYTHONPATH'}
    p=subprocess.run([sys.executable,'-I','-S','-B',str(root/'scripts/build_pilot_interpretation_exercise.py'),'--help'],cwd=root,env=env,capture_output=True,timeout=15,check=False)
    assert p.returncode==0 and b'--navigation' in p.stdout
