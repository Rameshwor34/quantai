"""Exact minimal coverage and private generated boundary controls."""
import json
from pathlib import Path

import pytest

from quantai.research import pilot_scope_selector as m


def raw(required,optional):
    return json.dumps({'schema':m.SCHEMA,'required':required,'optional':optional}).encode()


def test_minimal_return():
    d=m.request(raw(['date_support'],['portfolio_valuation']))
    x=m.select(d,set(m.LANES))
    assert x['minimal_lane_sets'][0]['lanes']==['return_audit']
    assert x['optional_not_in_any_minimal_set']==['portfolio_valuation']


def test_two_lanes_only_if_required():
    x=m.select(m.request(raw(['date_support','hypothetical_stress'],[])),set(m.LANES))
    assert x['minimal_lane_sets'][0]['lanes']==['return_audit','risk_arithmetic']


def test_no_false_account_linkage():
    x=m.select(m.request(raw(['shared_account_linkage'],['date_support'])),set(m.LANES))
    assert not x['minimal_lane_sets'] and x['required_not_demonstrated']==['shared_account_linkage']
    assert 'shared_account_linkage' in x['deferred_requirements']


def test_unavailable_lane_not_inferred():
    x=m.select(m.request(raw(['paired_nav'],[])),{'return_audit'})
    assert x['unavailable_lane_tasks']==['paired_nav'] and not x['minimal_lane_sets']


@pytest.mark.parametrize('required,optional', [([],[]),(['date_support'],['date_support']),(['date_support','date_support'],[]),(['bogus'],[]),([True],[]),('date_support',[])])
def test_invalid_requirements(required,optional):
    with pytest.raises(ValueError):
        m.request(raw(required,optional))


def test_unknown_field():
    with pytest.raises(ValueError):
        m.request(b'{"schema":"quantai-private-pilot-scope-request-v1","required":["paired_nav"],"optional":[],"customer":"x"}')


def test_strict_pin_and_no_overwrite(tmp_path,monkeypatch):
    monkeypatch.setattr(m,'return_evidence',lambda *args:{'status':'passed_generated_local'})
    monkeypatch.setattr(m,'risk_evidence',lambda *args:{'status':'passed_generated_local'})
    p=tmp_path/'request.json'
    p.write_bytes(raw(['paired_nav'],['live_execution']))
    pin=m.paths._sha(p.read_bytes())
    out=tmp_path/'out'
    args=(Path('.'),'a'*40,p,pin,out)
    result=m.create(*args)
    assert m.verify(*args,result['scope_sha256'])['verified']
    doc=json.loads((out/m.JSON).read_text())
    assert not any(doc['authorization'].values())
    assert doc['selection']['minimal_lane_sets'][0]['lanes']==['risk_arithmetic']
    with pytest.raises(FileExistsError):
        m.create(*args)
    (out/m.GUIDE).write_bytes(b'tampered')
    with pytest.raises(ValueError):
        m.verify(*args,result['scope_sha256'])
    with pytest.raises(ValueError):
        m.compose(Path('.'),'a'*40,p,'0'*64)

def test_cli_help_uses_checkout_source_without_pythonpath():
    import os
    import subprocess
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parents[1]
    env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPATH"}
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(repo/"scripts/select_private_pilot_scope.py"), "--help"],
        cwd=repo, env=env, capture_output=True, timeout=40, check=False,
    )
    assert result.returncode == 0
    assert b"usage:" in result.stdout.lower()
