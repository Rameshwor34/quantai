"""Cross-artifact research evidence integrity and optimistic read coherence."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main
from quantai_api.store import StoreDataError, WebStore

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"
LEFT = "cr-buy_and_hold-kfold-c00-s42"
RIGHT = "cr-buy_and_hold-kfold-c05-s42"


def write(path, data):
    path.write_text(json.dumps(data),encoding="utf-8")


@pytest.fixture
def bundle(tmp_path):
    index = json.loads((PUBLIC/"index.json").read_text(encoding="utf-8"))
    index["runs"] = [r for r in index["runs"] if r["run_id"] in (LEFT,RIGHT)]
    index["n_runs"] = 2
    write(tmp_path/"index.json",index)
    (tmp_path/"runs").mkdir()
    for name in (LEFT,RIGHT):
        (tmp_path/"runs"/(name+".json")).write_bytes((PUBLIC/"runs"/(name+".json")).read_bytes())
    (tmp_path/"returns").mkdir()
    for path in (PUBLIC/"returns").glob("*.json"):
        (tmp_path/"returns"/path.name).write_bytes(path.read_bytes())
    return tmp_path


@pytest.fixture
def client(bundle):
    previous = getattr(main.app.state,"store",None)
    had = hasattr(main.app.state,"store")
    main.app.state.store = WebStore(bundle)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        if had:
            main.app.state.store = previous
        else:
            del main.app.state.store


@pytest.mark.parametrize("key,value", [("dsr",1.1),("dsr_pass",1),("max_drawdown",-1),("net_sharpe",True),("n_obs",2.5)])
def test_catalogue_summary_invalid_before_cache(client,bundle,key,value):
    path = bundle/"index.json"
    index = json.loads(path.read_text())
    index["runs"][0][key] = value
    write(path,index)
    res = client.get("/runs")
    assert res.status_code == 503 and "etag" not in res.headers


@pytest.mark.parametrize("part,key,value", [
    ("metrics","net_sharpe",123.0),("dsr","dsr",.5),("dsr","pass",True),("meta","n_days",2),
    ("metrics","n_obs",2),("dsr","n_obs",2),("meta","eval_start","2020-01-01"),
    ("equity","net",[1.0]),("drawdown","net",[0.0]),("equity","gross",["bad"]),
])
def test_inconsistent_run_blocks_get_and_lookup(client,bundle,part,key,value):
    path = bundle/"runs"/(LEFT+".json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw[part][key] = value
    write(path,raw)
    res = client.get("/runs/"+LEFT)
    assert res.status_code == 503 and "etag" not in res.headers
    assert client.post("/runs",json=raw["config"]).status_code == 503


def test_no_asserted_global_vintage_equality(client,bundle):
    index = json.loads((bundle/"index.json").read_text())
    run = client.get("/runs/"+LEFT)
    assert run.status_code == 200
    assert index["git_commit"] != run.json()["meta"]["git_commit"]


def test_consistent_old_etag_invalidated_by_summary_mismatch(client,bundle):
    ref = client.get("/runs/"+LEFT)
    assert ref.status_code == 200
    path = bundle/"index.json"
    index = json.loads(path.read_text())
    row = next(row for row in index["runs"] if row["run_id"] == LEFT)
    row["net_sharpe"] += 1
    write(path,index)
    result = client.get("/runs/"+LEFT,headers={"If-None-Match":ref.headers["etag"]})
    assert result.status_code == 503 and "etag" not in result.headers


def test_pair_uses_one_catalogue_and_detects_mutation_before_response(client,bundle,monkeypatch):
    web = main.app.state.store
    original = web._run
    calls = []
    def changing(row):
        result = original(row)
        calls.append(row["run_id"])
        if len(calls) == 1:
            path = bundle/"index.json"
            data = json.loads(path.read_text())
            data["protocol"]["trials_logged"] += 1
            write(path,data)
        return result
    monkeypatch.setattr(web,"_run",changing)
    result = client.get("/runs/compare",params={"left":LEFT,"right":RIGHT})
    assert result.status_code == 503 and "etag" not in result.headers
    assert calls == [LEFT,RIGHT]
    monkeypatch.setattr(web,"_run",original)
    recovered = client.get("/runs/compare",params={"left":LEFT,"right":RIGHT})
    assert recovered.status_code == 200


def test_selected_artifact_mutation_detected(client,bundle,monkeypatch):
    web = main.app.state.store
    original = web._run
    def changing(row):
        result = original(row)
        path = bundle/"runs"/(row["run_id"]+".json")
        changed = copy.deepcopy(result)
        changed["metrics"]["var_95"] += 0.01
        write(path,changed)
        return result
    monkeypatch.setattr(web,"_run",changing)
    assert client.get("/runs/"+LEFT).status_code == 503


@pytest.mark.parametrize("key,value",[("n_obs",1),("assets",["wrong"]),("periods_per_year",252),("start","2000-01-01")])
def test_risk_descriptor_mismatch_blocks_research(client,bundle,key,value):
    path = bundle/"index.json"
    idx = json.loads(path.read_text())
    desc = next(row for row in idx["risk"]["sets"] if row["id"]=="crypto_majors")
    desc[key] = value
    write(path,idx)
    assert client.get("/portfolio/returns-sets").status_code == 503
    assert client.post("/portfolio/forecast",json={"returns_set":"crypto_majors"}).status_code == 503
    readiness = client.get("/health/dependencies")
    assert readiness.status_code == 503 and not readiness.json()["approved_synthetic_panels"]["crypto_majors"]


def test_standalone_returns_legacy_optional_metadata(tmp_path):
    (tmp_path/"returns").mkdir()
    (tmp_path/"returns"/"crypto_majors.json").write_bytes((PUBLIC/"returns"/"crypto_majors.json").read_bytes())
    assert WebStore(tmp_path).synthetic_panel("crypto_majors")[0].shape[0] == 1008


def test_read_set_bound_and_reset(bundle):
    web = WebStore(bundle)
    with pytest.raises(StoreDataError,match="read set"):
        with web.coherent_read():
            for i in range(9):
                web._cached(f"absent{i}.json")
    assert web.get_run(LEFT)["run_id"] == LEFT


def test_catalogue_and_run_legacy_minimal_payload(tmp_path):
    cfg = {"universe":"crypto","model":"ridge","splitter":"pwf","cost_bps":5,"seed":42}
    (tmp_path/"runs").mkdir()
    write(tmp_path/"index.json",{"runs":[{"run_id":"minimal","config":cfg}],"protocol":{}})
    write(tmp_path/"runs"/"minimal.json",{"run_id":"minimal","metrics":{},"config":cfg})
    assert WebStore(tmp_path).get_run("minimal")["metrics"] == {}


def test_return_catalogue_detects_cross_panel_index_change(client,bundle,monkeypatch):
    web = main.app.state.store
    original = web.returns_set
    calls = []
    def changing(name):
        frame = original(name)
        calls.append(name)
        if len(calls) == 1:
            path = bundle/"index.json"
            index = json.loads(path.read_text())
            index["protocol"]["trials_logged"] += 1
            write(path,index)
        return frame
    monkeypatch.setattr(web,"returns_set",changing)
    response = client.get("/portfolio/returns-sets")
    assert response.status_code == 503 and "etag" not in response.headers
    assert len(calls) == 1  # second panel detects the changed shared index before returning
