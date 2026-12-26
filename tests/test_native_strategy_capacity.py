import json
import subprocess

import pytest

from quantai.paper.model import canonical
from quantai.research import native_strategy_capacity as c


def synthetic_worker(rows,case):
    if rows==0:
        return {"rows":0,"process_peak_rss_bytes":None}
    return {"rows":rows,"stable":case,"fixture_and_request_ns":10,"first_native_ns":20,
            "first_sdk_after_native_ns":30,"first_verify_after_sdk_ns":40,
            "warm":[{"native_ns":11,"sdk_ns":12,"verify_ns":13} for _ in range(c.WARM)],
            "sdk_tracemalloc_peak_bytes":300,"process_peak_rss_bytes":None}


@pytest.fixture
def declared(monkeypatch):
    # Assigned measurements are structural test controls, not observations.
    doc=c.stable()
    cases={x["rows"]:x for x in doc["cases"]}|{0:None}
    monkeypatch.setattr(c,"invoke",lambda n:{"parent_child_wall_ns":100,"worker":synthetic_worker(n,cases[n])})
    return doc


@pytest.mark.parametrize("n",c.SIZES)
def test_actual_native_size_and_replay(n):
    raw=c.fixture(n)
    assert len(raw)<=c.native.MAX_BYTES
    assert len(raw.splitlines())==n+1
    assert c.stable_case(n)["native_sdk_exact_replay"]


def test_native_max_plus_one_and_byte_limits():
    assert c.limits_control()["one_extra_row_refused"]
    assert c.limits_control()["one_extra_byte_refused"]
    for n in (True,1,4097,100000):
        with pytest.raises(ValueError):
            c.fixture(n)


def test_actual_small_worker_measures_and_replays():
    row=c.worker(4)
    c.validate_worker(row,4,c.stable_case(4))
    assert len(row["warm"])==3 and row["sdk_tracemalloc_peak_bytes"]>0
    assert row["process_peak_rss_bytes"] is None or row["process_peak_rss_bytes"]>0


def test_import_only_worker():
    row=c.worker(0)
    c.validate_worker(row,0,None)
    assert set(row)=={"rows","process_peak_rss_bytes"}


def test_exact_stable_separate_assigned_measurements(declared,tmp_path):
    a,b=tmp_path/"a",tmp_path/"b"
    result=c.create(a)
    assert c.create(b)==result
    assert c.verify(a,result["stable_sha256"],result["observations_sha256"])["verified"]
    raw=json.loads((a/c.OBS).read_bytes())
    assert raw["summaries"][0]["warm_sdk_ns"]["count"]==9
    assert raw["summaries"][-1]["rows"]==0 and raw["summaries"][-1]["process_peak_rss_bytes"] is None
    assert not any(raw["authorization"].values())
    assert not c.verify(a,result["stable_sha256"],result["observations_sha256"])["historical_timing_authenticity_verified"]
    with pytest.raises(FileExistsError):
        c.create(a)


def test_new_timing_does_not_change_stable(declared,tmp_path,monkeypatch):
    a,b=tmp_path/"a",tmp_path/"b"
    result=c.create(a)
    original=c.invoke

    def different(n):
        v=original(n)
        v["parent_child_wall_ns"]=111
        return v

    monkeypatch.setattr(c,"invoke",different)
    r=c.create(b)
    assert r["stable_sha256"]==result["stable_sha256"]
    assert r["observations_sha256"]!=result["observations_sha256"]


@pytest.mark.parametrize("field,value",[("rows",False),("first_native_ns",0),("process_peak_rss_bytes",-1),
                                          ("sdk_tracemalloc_peak_bytes",0),("warm",[])])
def test_worker_invalid_observation(declared,field,value):
    case=declared["cases"][0]
    row=synthetic_worker(4,case)
    row[field]=value
    with pytest.raises(ValueError):
        c.validate_worker(row,4,case)


def test_repin_malformed_summary_refuses(declared,tmp_path):
    root=tmp_path/"out"
    result=c.create(root)
    raw=json.loads((root/c.OBS).read_bytes())
    raw["summaries"][0]["warm_sdk_ns"]["median"]=999
    changed=canonical(raw)+b"\n"
    (root/c.OBS).write_bytes(changed)
    with pytest.raises(ValueError):
        c.verify(root,result["stable_sha256"],c.paths._sha(changed))


def test_subprocess_failure_refused(monkeypatch):
    def fail(*a,**kw):
        raise subprocess.TimeoutExpired("generated worker",120)
    monkeypatch.setattr(c.subprocess,"run",fail)
    with pytest.raises(ValueError,match="worker failed or timed out"):
        c.invoke(4)


def test_wrong_pin_and_extra_inventory(declared,tmp_path):
    root=tmp_path/"out"
    result=c.create(root)
    with pytest.raises(ValueError):
        c.verify(root,"0"*64,result["observations_sha256"])
    (root/"extra.txt").write_bytes(b"extra")
    with pytest.raises(ValueError):
        c.verify(root,result["stable_sha256"],result["observations_sha256"])
