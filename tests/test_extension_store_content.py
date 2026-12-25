"""Exact content cache and bounded filesystem artifact admission."""
from __future__ import annotations

import json
import os
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api import main
from quantai_api import store as storage
from quantai_api.store import StoreDataError, WebStore


@pytest.fixture
def fresh_cache(monkeypatch):
    monkeypatch.setattr(storage, "_CACHE", OrderedDict())
    monkeypatch.setattr(storage, "_CACHE_SOURCE_BYTES", 0)
    monkeypatch.setattr(storage, "_CACHE_OBJECT_BYTES", 0)


@pytest.fixture
def client(tmp_path):
    previous = getattr(main.app.state, "store", None)
    had = hasattr(main.app.state, "store")
    main.app.state.store = WebStore(tmp_path)
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        if had:
            main.app.state.store = previous
        else:
            del main.app.state.store


def test_same_size_restored_mtime_cannot_return_stale_etag(client, tmp_path, fresh_cache):
    path = tmp_path/"btcx_metrics.json"
    path.write_bytes(b'{"x":1}')
    old = client.get("/btcx/metrics")
    assert old.status_code == 200
    stamped = path.stat()
    path.write_bytes(b'{"x":2}')
    os.utime(path, ns=(stamped.st_atime_ns, stamped.st_mtime_ns))
    changed = client.get("/btcx/metrics", headers={"If-None-Match":old.headers["etag"]})
    assert changed.status_code == 200 and changed.json() == {"x":2}
    assert changed.headers["etag"] != old.headers["etag"]
    path.write_bytes(b'{"x":N}')
    os.utime(path, ns=(stamped.st_atime_ns, stamped.st_mtime_ns))
    failed = client.get("/btcx/metrics", headers={"If-None-Match":changed.headers["etag"]})
    assert failed.status_code == 503 and "etag" not in failed.headers


def test_same_bytes_parse_once_across_paths_and_copy_isolated(tmp_path, monkeypatch, fresh_cache):
    for name in ("btcx_metrics.json","readings.json"):
        (tmp_path/name).write_bytes(b'{"x":[1]}')
    original = storage.json.loads
    calls = []
    def counting(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(storage.json, "loads", counting)
    web = WebStore(tmp_path)
    first = web.btcx_metrics()
    first["x"].append(2)
    assert web.readings() == {"x":[1]}
    assert len(calls) == 1 and len(storage._CACHE) == 1
    assert all(isinstance(key[0],bytes) and len(key[0]) == 32 for key in storage._CACHE)


def test_weighted_lru_eviction(monkeypatch, fresh_cache):
    monkeypatch.setattr(storage, "MAX_CACHE_ENTRIES", 2)
    monkeypatch.setattr(storage, "MAX_CACHE_SOURCE_BYTES", 14)
    monkeypatch.setattr(storage, "MAX_CACHE_OBJECT_BYTES", 10000)
    for val in (1,2,1,3):
        storage._parse_artifact(json.dumps({"x":val},separators=(",",":")).encode())
    assert len(storage._CACHE) == 2 and storage._CACHE_SOURCE_BYTES == 14
    assert storage._CACHE_OBJECT_BYTES <= 10000
    monkeypatch.setattr(storage, "MAX_CACHE_OBJECT_BYTES", 1)
    assert storage._parse_artifact(b'{"x":4}') == {"x":4}
    assert len(storage._CACHE) == 2  # oversized object isn't admitted


@pytest.mark.parametrize("raw", [
    b'{"x":NaN}', b'{"x":1e999}', b'{"x":1,"x":2}', b'{"x":"\\ud800"}',
    b'{"\\udfff":0}', b'{"x":'+b'1'*129+b'}',
    b'{"x":'+b'['*65+b'0'+b']'*65+b'}',
    b'{"x":"'+b'a'*65537+b'"}',
])
def test_invalid_artifact_structure_fails_closed(client, tmp_path, raw):
    (tmp_path/"readings.json").write_bytes(raw)
    result = client.get("/readings")
    assert result.status_code == 503 and "etag" not in result.headers


def test_node_limit(monkeypatch, fresh_cache):
    monkeypatch.setattr(storage, "MAX_ARTIFACT_NODES", 5)
    with pytest.raises(StoreDataError, match="structure"):
        storage._parse_artifact(b'{"x":[1,2,3,4,5]}')
    assert not storage._CACHE


def test_descriptor_identity_mismatch_during_open(tmp_path, monkeypatch, fresh_cache):
    path = tmp_path/"readings.json"
    path.write_bytes(b'{"x":1}')
    original = storage.os.open
    def changed(target, flags, *args, **kwargs):
        if Path(target) == path:
            path.write_bytes(b'{"x":10000}')
        return original(target, flags, *args, **kwargs)
    monkeypatch.setattr(storage.os,"open",changed)
    with pytest.raises(StoreDataError, match="changed before read"):
        WebStore(tmp_path).readings()
    assert not storage._CACHE


def test_links_rejected_and_optional_absence(tmp_path, client):
    assert client.get("/readings").status_code == 404
    target = tmp_path/"target.json"
    target.write_bytes(b'{"x":1}')
    try:
        (tmp_path/"readings.json").symlink_to(target)
    except OSError:
        pytest.skip("local environment does not permit symlinks")
    assert client.get("/readings").status_code == 503


def test_return_directory_nonregular_rejected(client,tmp_path):
    (tmp_path/"returns").write_text("unexpected")
    assert client.get("/portfolio/returns-sets").status_code == 503


def test_concurrent_same_content_cache_bound(tmp_path, fresh_cache):
    (tmp_path/"readings.json").write_bytes(b'{"x":[1]}')
    web = WebStore(tmp_path)
    def read(i):
        result = web.readings()
        result["x"].append(i)
        return result
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert len(list(pool.map(read,range(12)))) == 12
    assert web.readings() == {"x":[1]} and len(storage._CACHE) == 1


def test_checked_in_snapshots_valid_and_stable():
    root = Path(__file__).resolve().parents[1]/"apps/web/public/data"
    web = WebStore(root)
    assert web.index()["runs"] and len(web.returns_sets()) == 3
    for name in web.returns_sets():
        frame,digest = web.synthetic_panel(name)
        assert len(frame) > 100 and digest == storage.SYNTHETIC_PANEL_SHA256[name]
    previous = getattr(main.app.state,"store",None)
    had = hasattr(main.app.state,"store")
    main.app.state.store = web
    try:
        with TestClient(main.app) as client:
            first = client.get("/runs?limit=2")
            assert first.status_code == 200
            assert first.headers["etag"] == '"c3e6da78a4c3239e1a5fac5efb2b952ba77d2209d607e380d0aaade0f02a2b23"'
            assert client.get("/api/runs?limit=2").content == first.content
            assert client.get("/runs?limit=2",headers={"If-None-Match":first.headers["etag"]}).status_code == 304
            assert client.get("/health/dependencies").status_code == 200
            assert json.loads(client.post("/runs",json={"universe":"crypto","model":"ridge"}).content)["run_id"]
    finally:
        if had:
            main.app.state.store = previous
        else:
            del main.app.state.store

def test_approved_synthetic_panel_mutation_same_metadata_rejected(client,tmp_path):
    public = Path(__file__).resolve().parents[1]/"apps/web/public/data/returns"
    directory = tmp_path/"returns"
    directory.mkdir()
    for name in storage.SYNTHETIC_PANEL_SHA256:
        (directory/(name+".json")).write_bytes((public/(name+".json")).read_bytes())
    assert client.get("/health/dependencies").status_code == 200
    path = directory/"crypto_majors.json"
    initial = path.stat()
    original = path.read_bytes()
    changed = original.replace(b"crypto_majors",b"crypto_majorx",1)
    assert changed != original and len(changed) == len(original)
    path.write_bytes(changed)
    os.utime(path,ns=(initial.st_atime_ns,initial.st_mtime_ns))
    response = client.get("/health/dependencies")
    assert response.status_code == 503
    assert response.json()["approved_synthetic_panels"]["crypto_majors"] is False
    calculation = client.post("/portfolio/forecast",json={"returns_set":"crypto_majors"})
    assert calculation.status_code == 503 and "etag" not in calculation.headers
