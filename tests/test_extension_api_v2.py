"""End-to-end discovery and snapshot comparison API tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quantai_api.main import app
from quantai_api.store import WebStore

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public/data"
LEFT = "cr-buy_and_hold-kfold-c00-s42"
RIGHT = "cr-buy_and_hold-kfold-c05-s42"


@pytest.fixture
def client():
    app.state.store = WebStore(PUBLIC)
    try:
        with TestClient(app) as c:
            yield c
    finally:
        del app.state.store


def test_all_catalogue_pages(client):
    rows = []
    offset = 0
    while offset is not None:
        response = client.get("/api/runs", params={"limit": 73, "offset": offset})
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 288
        rows.extend(data["items"])
        offset = data["next_offset"]
    ids = [r["run_id"] for r in rows]
    assert len(ids) == len(set(ids)) == 288
    assert ids == sorted(ids)
    assert set(ids) == {r["run_id"] for r in WebStore(PUBLIC).runs_index()}


def test_catalogue_filter_and_alias(client):
    response = client.get("/runs", params={
        "universe": "crypto", "model": "ridge", "splitter": "purged_walk_forward",
        "cost_bps": 5, "seed": 42,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["run_id"] == "cr-ridge-pwf-c05-s42"
    assert data["items"][0]["summary"]["net_sharpe"] is not None
    assert client.get("/runs?offset=10000").json()["items"] == []


@pytest.mark.parametrize("query", [
    "limit=101", "limit=0", "offset=-1", "seed=99", "cost_bps=1", "model=unknown",
])
def test_catalogue_bad_filters(client, query):
    assert client.get("/runs?" + query).status_code == 422


def test_compare_stored_metrics_and_dates(client):
    response = client.get("/api/runs/compare", params={"left": LEFT, "right": RIGHT})
    assert response.status_code == 200
    data = response.json()
    a, b = (WebStore(PUBLIC).get_run(k) for k in (LEFT, RIGHT))
    assert data["basis"]["published_dates"] == a["equity"]["dates"] == b["equity"]["dates"]
    assert data["configuration_differences"] == ["cost_bps"]
    assert data["basis"]["published_date_count"] < data["basis"]["n_days"]
    for name, values in data["metrics"].items():
        assert values["left"] == a["metrics"][name]
        assert values["right"] == b["metrics"][name]
        assert values["right_minus_left"] == b["metrics"][name] - a["metrics"][name]
    reverse = client.get("/runs/compare", params={"left": RIGHT, "right": LEFT}).json()
    assert reverse["metrics"]["net_sharpe"]["right_minus_left"] == -data["metrics"]["net_sharpe"]["right_minus_left"]
    assert "not paired inference" in data["interpretation"]


def test_all_public_runs_comparable_within_universe(client):
    index = WebStore(PUBLIC).runs_index()
    # All 288 published cases must have usable metadata and matching dates
    # within their own universe, not just a hand-picked comparison.
    reference = {}
    for row in index:
        universe = row["config"]["universe"]
        reference.setdefault(universe, row["run_id"])
        result = client.get("/runs/compare", params={"left": reference[universe], "right": row["run_id"]})
        assert result.status_code == 200, (row["run_id"], result.text)


def test_cross_universe_rejected_and_missing(client):
    reference = next(r["run_id"] for r in WebStore(PUBLIC).runs_index() if r["config"]["universe"] == "equities")
    assert client.get("/runs/compare", params={"left": LEFT, "right": reference}).status_code == 409
    assert client.get("/runs/compare", params={"left": LEFT, "right": "does-not-exist"}).status_code == 404


@pytest.mark.parametrize("mutation, status", [
    # A divergent equity/drawdown grid is corrupt before cross-run comparison.
    ("interior_date", 503), ("unknown_metric", 503), ("vintage", 409),
    ("date_order", 503), ("missing_config", 503), ("missing_vintage", 503),
])
def test_comparison_failure_cases(tmp_path, mutation, status):
    store = WebStore(PUBLIC)
    left, right = store.get_run(LEFT), store.get_run(RIGHT)
    if mutation == "interior_date":
        right["equity"]["dates"][1] = "2022-07-26"
    elif mutation == "unknown_metric":
        right["metrics"]["cagr"] = True
    elif mutation == "vintage":
        right["meta"]["git_commit"] = "different"
    elif mutation == "missing_vintage":
        del right["meta"]["git_commit"]
    elif mutation == "date_order":
        right["equity"]["dates"][1] = right["equity"]["dates"][0]
    else:
        del right["config"]["seed"]
    (tmp_path / "runs").mkdir()
    index = {"runs": [
        {"run_id": r["run_id"], "config": store.get_run(r["run_id"])["config"]} for r in (left, right)
    ], "protocol": {}}
    (tmp_path / "index.json").write_text(json.dumps(index), encoding="utf8")
    for run in (left, right):
        (tmp_path / "runs" / (run["run_id"] + ".json")).write_text(json.dumps(run), encoding="utf8")
    app.state.store = WebStore(tmp_path)
    try:
        with TestClient(app) as c:
            assert c.get("/runs/compare", params={"left": LEFT, "right": RIGHT}).status_code == status
    finally:
        del app.state.store


def test_provenance_separates_metadata_from_validation(client):
    result = client.get("/evidence/provenance").json()
    idx = WebStore(PUBLIC).index()
    manifest = WebStore(PUBLIC).manifest_summary()
    assert result["catalogue_git_commit"] == idx["git_commit"]
    assert result["catalogue_generated_at"] == idx["generated_at"]
    assert result["evidence_status"] == idx["evidence_status"]
    assert len(result["datasets"]) == len(manifest["datasets"])
    assert result["manifest_generated_at"] == manifest["generated_at"]
    assert any(d.get("synthetic") is True for d in result["datasets"])
    assert "not a new validation" in result["assurance"]


def test_returns_catalogue_reconciles_source_dimensions(client):
    data = client.get("/portfolio/returns-sets").json()
    store = WebStore(PUBLIC)
    assert data["total"] == 3
    for item in data["items"]:
        frame = store.returns_set(item["id"])
        assert item["n_obs"] == len(frame)
        assert item["assets"] == list(frame.columns)
        assert item["start"] == frame.index[0].date().isoformat()
        assert item["end"] == frame.index[-1].date().isoformat()
        assert item["n_assets"] == len(frame.columns)


@pytest.mark.parametrize("path", [
    "/runs", "/runs/" + LEFT, "/btcx/metrics", "/hypotheses", "/readings",
    "/portfolio/returns-sets", "/evidence/provenance", "/capabilities",
    "/runs/compare?left=" + LEFT + "&right=" + RIGHT,
])
def test_conditional_cache_validates_exact_representation(client, path):
    first = client.get(path)
    assert first.status_code == 200
    tag = first.headers["etag"]
    assert tag == '"' + hashlib.sha256(first.content).hexdigest() + '"'
    assert first.headers["cache-control"] == "public, no-cache"
    for offered in (tag, "*", '"unrelated", W/' + tag):
        same = client.get(path, headers={"If-None-Match": offered})
        assert same.status_code == 304
        assert same.content == b""
        assert same.headers["etag"] == tag
    assert client.get(path, headers={"If-None-Match": '"unrelated"'}).status_code == 200


def test_etag_changes_with_artifact_and_error_not_cached(tmp_path):
    source = tmp_path / "readings.json"
    source.write_text('{"value":1}', encoding="utf8")
    app.state.store = WebStore(tmp_path)
    try:
        with TestClient(app) as c:
            tag = c.get("/readings").headers["etag"]
            source.write_text('{"value":20}', encoding="utf8")
            reply = c.get("/readings", headers={"If-None-Match": tag})
            assert reply.status_code == 200 and reply.headers["etag"] != tag
            source.write_text('{"value":NaN}', encoding="utf8")
            reply = c.get("/readings", headers={"If-None-Match": "*"})
            assert reply.status_code == 503 and "etag" not in reply.headers
    finally:
        del app.state.store


def test_capabilities_disclose_scope_and_limits(client):
    data = client.get("/api/capabilities").json()
    assert data["api_version"]
    assert data["training"] is data["live_trading"] is data["live_market_data"] is False
    assert data["limits"] == {"request_bytes": 16 * 1024, "catalogue_page_size": 100}
    assert "ETag" in client.get("/runs", headers={"Origin": "http://localhost:8001"}).headers[
        "access-control-expose-headers"
    ].split(", ")
