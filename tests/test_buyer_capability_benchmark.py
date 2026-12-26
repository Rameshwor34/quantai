"""Benchmark aggregation and evidence/observation boundaries.

Native kit verification has its own integration tests; this suite isolates
measurement boundaries with a deterministic stand-in proof. A real generated
kit measurement is separately exercised through the CLI.
"""
from __future__ import annotations

import json

import pytest

from quantai.research import buyer_capability_benchmark as bench

B=bench.buyer
PIN="1"*64
REV="2"*40
DEMO="3"*64
MANIFEST=b"synthetic demonstration rehearsal"
REHEARSAL=B.sha(MANIFEST)


@pytest.fixture
def case(tmp_path,monkeypatch):
    args=(tmp_path/"kit.zip",PIN,tmp_path/"repo",REV)
    proof={"verified":True,"archive_sha256":PIN,"revision":REV,"source_commit_provenance_verified":True,
           "repeat_byte_identical":True,"repeat_files":7,"stdlib_isolated_run_and_verify_count":4,
           "commercial_release_cleared":False,"actual_orders":0,"rehearsal_sha256":REHEARSAL,
           "generated_completion_sha256":DEMO,
           "output_commitments":{k:{"bytes":10,"sha256":DEMO} for k in B.DEMO_NAMES}}
    monkeypatch.setattr(bench,"_admit",lambda *args:(100,200))

    def rehearse(archive,pin,repo,revision,directory):
        assert (archive,pin,repo,revision)==args
        directory.mkdir()
        (directory/B.REHEARSAL).write_bytes(MANIFEST)
        return dict(proof)

    def verify(archive,pin,repo,revision,directory,expected):
        assert (archive,pin,repo,revision)==args
        assert expected==REHEARSAL
        if (directory/B.REHEARSAL).read_bytes()!=MANIFEST:
            raise ValueError("native rehearsal tamper")
        return dict(proof)

    monkeypatch.setattr(B,"rehearse",rehearse)
    monkeypatch.setattr(B,"verify_rehearsal",verify)
    return tmp_path,args,proof


def test_exact_summary_oracles():
    assert bench._phase_summary([3,1,2])=={"count":3,"min_ns":1,"median_ns_exact":"2","max_ns":3}
    assert bench._phase_summary([1,2,4,7])["median_ns_exact"]=="3"
    assert bench._phase_summary([1,2,3,4])["median_ns_exact"]=="5/2"
    assert bench._phase_summary([None,None,None]) is None
    with pytest.raises(ValueError):
        bench._phase_summary([1,None,2])


def test_repeated_stable_receipt_excludes_noisy_observations(case):
    p,args,_=case
    a,b=p/"run-a",p/"run-b"
    x=bench.run(*args,a,parent_cpu=False)
    y=bench.run(*args,b,parent_cpu=True)
    assert x==y
    assert (a/bench.COMPLETE).read_bytes()==(b/bench.COMPLETE).read_bytes()
    stable=json.loads((a/bench.COMPLETE).read_bytes())
    assert not any(stable["authorization"].values())
    assert stable["logical_retained_bytes"]=={
        "input_archive":100,"each_extracted_source_tree":200,"each_native_receipt_set":70,
        "each_rehearsal_manifest":len(MANIFEST),"each_trial_tree":340+len(MANIFEST),
        "all_trial_trees":3*(340+len(MANIFEST)),
    }
    raw=(a/bench.COMPLETE).read_bytes()
    for forbidden in (b"elapsed_wall_ns",b"python_version",b"min_ns",b"observations_sha256",b"cpu_time"):
        assert forbidden not in raw
    oa=json.loads((a/bench.OBSERVATIONS).read_bytes())
    ob=json.loads((b/bench.OBSERVATIONS).read_bytes())
    assert oa["summary"]["rehearse"]["harness_parent_cpu_ns"] is None
    assert ob["summary"]["rehearse"]["harness_parent_cpu_ns"]["count"]==3
    assert not any(v is not None for v in ob["unsupported_measurements"].values())
    assert bench.verify(*args,a,x["capability_receipt_sha256"])["observation_structure_and_summary_verified"]
    assert bench.verify(*args,b,y["capability_receipt_sha256"])["verified"]
    with pytest.raises(FileExistsError):
        bench.run(*args,a)


@pytest.mark.parametrize("count",[0,2,6,100,True,3.5])
def test_repetition_bound(case,count):
    p,args,_=case
    with pytest.raises(ValueError):
        bench.run(*args,p/"run",count)
    assert not (p/"run").exists()


@pytest.mark.parametrize("mutation",[
    lambda o:o.update(capability_receipt_sha256="0"*64),
    lambda o:o.update(clock="wall-clock"),
    lambda o:o["environment"].update(hostname="private"),
    lambda o:o["environment"].update(python_version=[True,12,0]),
    lambda o:o["unsupported_measurements"].update(peak_rss_bytes=0),
    lambda o:o["trials"][0].update(trial="wrong"),
    lambda o:o["trials"][0]["rehearse"].update(elapsed_wall_ns=0),
    lambda o:o["trials"][0]["rehearse"].update(elapsed_wall_ns=True),
    lambda o:o["trials"][0]["rehearse"].update(harness_parent_cpu_ns=1),
    lambda o:o["summary"]["rehearse"]["elapsed_wall_ns"].update(count=4),
    lambda o:o["summary"]["rehearse"]["elapsed_wall_ns"].update(max_ns=0),
    lambda o:o["summary"]["rehearse"]["elapsed_wall_ns"].update(median_ns_exact="0"),
])
def test_observation_contract_tamper(case,mutation):
    p,args,_=case
    out=p/"run"
    pin=bench.run(*args,out)["capability_receipt_sha256"]
    f=out/bench.OBSERVATIONS
    body=json.loads(f.read_bytes())
    mutation(body)
    f.write_bytes(bench.canonical(body)+b"\n")
    with pytest.raises(ValueError):
        bench.verify(*args,out,pin)


def test_consistent_noisy_observation_change_not_authenticated(case):
    p,args,_=case
    out=p/"run"
    pin=bench.run(*args,out)["capability_receipt_sha256"]
    f=out/bench.OBSERVATIONS
    data=json.loads(f.read_bytes())
    for trial in data["trials"]:
        trial["rehearse"]["elapsed_wall_ns"]=123
    data["summary"]["rehearse"]["elapsed_wall_ns"]=bench._phase_summary([123,123,123])
    f.write_bytes(bench.canonical(data)+b"\n")
    result=bench.verify(*args,out,pin)
    assert result["observation_structure_and_summary_verified"]
    assert result["operational_observation_authenticity_verified"] is False
    assert B.sha((out/bench.COMPLETE).read_bytes())==pin


@pytest.mark.parametrize("mutation",["extra","missing","native","stable","resealed","observations","trial"])
def test_stable_and_inventory_tamper(case,mutation):
    p,args,_=case
    out=p/"run"
    pin=bench.run(*args,out)["capability_receipt_sha256"]
    if mutation=="extra":
        (out/"unexpected").write_bytes(b"x")
    elif mutation=="missing":
        (out/bench.COMPLETE).unlink()
    elif mutation=="native":
        (out/"trial-01"/B.REHEARSAL).write_bytes(b"x")
    elif mutation=="observations":
        (out/bench.OBSERVATIONS).unlink()
    elif mutation=="trial":
        (out/"trial-03"/B.REHEARSAL).unlink()
    else:
        body=json.loads((out/bench.COMPLETE).read_bytes())
        body["logical_retained_bytes"]["each_trial_tree"]=0
        data=bench.canonical(body)+b"\n"
        (out/bench.COMPLETE).write_bytes(data)
        if mutation=="resealed":
            pin=B.sha(data)
    with pytest.raises((ValueError,OSError,KeyError)):
        bench.verify(*args,out,pin)


def test_different_native_trial_rejected(case,monkeypatch):
    p,args,proof=case
    verify=B.verify_rehearsal

    def different(*call):
        result=verify(*call)
        if call[-2].name=="trial-02":
            result["output_commitments"]={**proof["output_commitments"]}
            result["output_commitments"]["nav-receipt.json"]={"bytes":11,"sha256":DEMO}
        return result
    monkeypatch.setattr(B,"verify_rehearsal",different)
    out=p/"run"
    with pytest.raises(ValueError):
        bench.run(*args,out)
    assert not (out/bench.COMPLETE).exists()


def test_partial_observation_write_failure(case,monkeypatch):
    p,args,_=case
    original=bench.write_receipt
    def fail(path,raw):
        if path.name==bench.COMPLETE:
            raise OSError("injected")
        original(path,raw)
    monkeypatch.setattr(bench,"write_receipt",fail)
    out=p/"run"
    with pytest.raises(OSError):
        bench.run(*args,out)
    assert (out/bench.OBSERVATIONS).exists()
    assert not (out/bench.COMPLETE).exists()
    with pytest.raises(OSError):
        bench.verify(*args,out,"0"*64)
