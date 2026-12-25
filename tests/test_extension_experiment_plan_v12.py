"""Allowlisted local experiment plan and atomic resume witnesses."""
import json
import subprocess
import sys

import pytest

from quantai.research import experiment_plan as ep
from quantai.validate.prospective_contract import run_family


def test_m447_allowlist_and_no_arbitrary_commands():
    with pytest.raises(ValueError,match="allowlisted"):
        ep.create_plan(("powershell",))
    with pytest.raises(ValueError,match="subset"):
        ep.create_plan(("prospective_fixture",),skip=("execution_study",))
    plan=ep.create_plan(("execution_study","prospective_fixture"))
    assert [r["name"] for r in plan["profiles"]]==["prospective_fixture","execution_study"]
    assert not plan["policy"]["network"] and not plan["policy"]["registered_holdout"]
    assert all(r["argv"]==[] for r in plan["profiles"])
    assert plan["profiles"][1]["inputs"]


def test_m448_deterministic_identity_and_plan_tamper(tmp_path):
    names=("prospective_fixture","execution_study")
    assert ep.create_plan(names)==ep.create_plan(names[::-1])
    directory=tmp_path/"experiment-plan-id"
    first=ep.run_experiment(directory,names,max_new_units=0)
    assert first["pending"]==list(names)
    with pytest.raises(ValueError,match="identity changed"):
        ep.run_experiment(directory,("prospective_fixture",),max_new_units=0)
    p=directory/"plan.json"
    value=json.loads(p.read_bytes())
    value["profiles"][0]["argv"]=["rm"]
    p.write_bytes(ep._canonical(value))
    with pytest.raises(ValueError,match="plan receipt"):
        ep.verify_experiment(directory)


def test_m449_child_guard_blocks_network_write_and_shell(tmp_path):
    script=tmp_path/"guard.py"
    script.write_text("""import socket, subprocess
checks=[]
for action in (lambda:socket.socket(), lambda:open('guard-output','w'), lambda:subprocess.Popen(['echo','x'])):
    try:
        action()
        checks.append(False)
    except PermissionError:
        checks.append(True)
print(checks)
""",encoding="utf-8")
    result=subprocess.run([sys.executable,"-I","-B","-c",ep.WRAPPER,str(script)],
                          cwd=tmp_path,capture_output=True,text=True,timeout=15)
    assert result.returncode==0 and result.stdout.strip()=="[True, True, True]"
    assert not (tmp_path/"guard-output").exists()


def test_m450_atomic_statuses_and_terminal_failures(tmp_path,monkeypatch):
    names=tuple(ep.PROFILES)
    plan=tmp_path/"experiment-plan-status"
    payload=run_family()
    calls=[]
    def fake(profile):
        name=profile["name"]
        calls.append(name)
        if profile["skip"]:
            return {"status":"skipped","reason":"predeclared_skip","payload":None}
        if name=="prospective_fixture":
            return {"status":"completed","reason":None,"payload":payload}
        return {"status":"failed","reason":"timeout","payload":None,"returncode":1}
    monkeypatch.setattr(ep,"_execute",fake)
    one=ep.run_experiment(plan,names,skip=("execution_study",),max_new_units=1)
    assert one["counts"]["completed"]==1 and len(one["pending"])==2
    two=ep.run_experiment(plan,names,skip=("execution_study",))
    assert two["complete"] and not two["all_executed_successfully"]
    assert two["counts"]=={"completed":1,"failed":1,"skipped":1}
    assert ep.run_experiment(plan,names,skip=("execution_study",))==two
    assert calls==list(names)
    file=plan/"unit-econometric_control.json"
    file.write_bytes(file.read_bytes().replace(b'timeout',b'changed'))
    with pytest.raises(ValueError,match="checksum"):
        ep.verify_experiment(plan)


def test_m451_actual_bounded_profile_resume_parity(tmp_path):
    names=("prospective_fixture","execution_study")
    a,b=tmp_path/"experiment-plan-a",tmp_path/"experiment-plan-b"
    first=ep.run_experiment(a,names,skip=("execution_study",),max_new_units=1)
    assert first["counts"]["completed"]==1
    resumed=ep.run_experiment(a,names,skip=("execution_study",))
    full=ep.run_experiment(b,names,skip=("execution_study",))
    assert resumed==full
    assert resumed["counts"]=={"completed":1,"failed":0,"skipped":1}
    assert (a/"unit-prospective_fixture.json").read_bytes()==(b/"unit-prospective_fixture.json").read_bytes()


def test_m452_independent_plan_pin_and_destination(tmp_path):
    path=tmp_path/"experiment-plan-verify"
    r=ep.run_experiment(path,("prospective_fixture",),skip=("prospective_fixture",))
    assert ep.verify_experiment(path,expected_plan_sha256=r["plan_sha256"])==r
    with pytest.raises(ValueError,match="pinned"):
        ep.verify_experiment(path,expected_plan_sha256="0"*64)
    with pytest.raises(ValueError,match="explicitly named"):
        ep.run_experiment(tmp_path/"anything",("prospective_fixture",))
