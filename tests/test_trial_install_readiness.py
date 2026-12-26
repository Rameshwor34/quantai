import json
from pathlib import Path

import pytest

from quantai.research import trial_install_readiness as r


def observation():
    return {"schema": r.SCHEMA, "revision": "a"*40, "archive_sha256": "b"*64,
            "python_version": "3.12.10", "python_final_release": True,
            "stdlib_probe": "isolated_stdlib_imports_pass", "extraction": "fresh_exact_extraction",
            "disk": "meets_heuristic_floor", "memory": "meets_heuristic_floor", "optional_full_stack": None}


def test_ready_not_execution():
    body = r.summarize(observation())
    assert body["generated_trial_preflight"] == "heuristic_gates_met_not_execution"
    assert body["local_start_command"] == "python -I -S -B START_TRIAL.py"
    assert not any(body["authorization"].values())


@pytest.mark.parametrize("key,value", [
    ("python_version", "3.11.18"), ("python_final_release", False),
    ("stdlib_probe", "isolated_stdlib_imports_failed"), ("stdlib_probe", "isolated_stdlib_probe_unavailable"),
    ("extraction", "missing_or_unsafe_extraction"), ("extraction", "prior_artifacts_present_use_fresh_extraction"),
    ("extraction", "extracted_tree_missing_changed_or_unexpected"), ("disk", "below_heuristic_floor"),
    ("disk", "unavailable"), ("memory", "below_heuristic_floor"), ("memory", "unavailable")])
def test_any_blocker_withholds_command(key, value):
    obs = observation()
    obs[key] = value
    b = r.summarize(obs)
    assert b["generated_trial_preflight"] == "blocked"
    assert b["local_start_command"] is None and b["actions"] and not any(b["authorization"].values())


@pytest.mark.parametrize("value", [None, -1, True, 1.5])
def test_capacity_unknown(value):
    assert r._capacity(value, 1) == "unavailable"


def test_threshold_exact():
    assert r._capacity(r.DISK_FLOOR-1, r.DISK_FLOOR) == "below_heuristic_floor"
    assert r._capacity(r.DISK_FLOOR, r.DISK_FLOOR) == "meets_heuristic_floor"


def test_missing_full_stack_not_generated_blocker():
    b = observation()
    b["optional_full_stack"] = {"node_version": None, "next_engine_minimum": "18.17.0",
                                "node_engine_status": "unavailable_or_unsupported_engine_range",
                                "python_direct": {"numpy": "missing"}, "npm_direct": {"react": "missing"}}
    out = r.summarize(b)
    assert out["generated_trial_preflight"] == "heuristic_gates_met_not_execution"
    assert out["optional_full_stack"]["python_direct"]["numpy"] == "missing"


def test_inconsistent_node_rejected():
    b = observation()
    b["optional_full_stack"] = {"node_version": "18.16.0", "next_engine_minimum": "18.17.0",
                                "node_engine_status": "declared_minimum_met",
                                "python_direct": {"numpy": "missing"}, "npm_direct": {"react": "missing"}}
    with pytest.raises(ValueError):
        r.summarize(b)


@pytest.mark.parametrize("field,value", [("extra", "private"), ("python_final_release", 1),
                                        ("python_version", "3.12+user"), ("archive_sha256", "x"),
                                        ("revision", "main"), ("memory", 123456789)])
def test_strict_observation(field, value):
    b = observation()
    b[field] = value
    with pytest.raises(ValueError):
        r.summarize(b)


def test_extraction_fresh_and_prior_private_not_read(tmp_path):
    root = tmp_path/"root"
    root.mkdir()
    (root/"START_TRIAL.py").write_bytes(b"x")
    files = {"START_TRIAL.py": b"x"}
    assert r._extraction(root, files) == "fresh_exact_extraction"
    (root/"START_TRIAL.py").write_bytes(b"y")
    assert r._extraction(root, files) == "extracted_tree_missing_changed_or_unexpected"
    (root/"artifacts").mkdir()
    (root/"artifacts/private.txt").write_bytes(b"private never read")
    assert r._extraction(root, files) == "prior_artifacts_present_use_fresh_extraction"
    assert r._extraction(tmp_path/"missing", files) == "missing_or_unsafe_extraction"


def test_exact_recorded_replay_no_observation_rerun(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "observe", lambda *args: observation())
    a = tmp_path/"a"
    b = tmp_path/"b"
    first = r.create(a)
    assert first == r.create(b)
    monkeypatch.setattr(r, "observe", lambda *args: pytest.fail("must not recapture"))
    verified = r.verify(a, first["observation_sha256"], first["readiness_sha256"])
    assert verified["current_host_reobserved"] is False
    with pytest.raises(ValueError):
        r.create(a)
    assert "archive_sha256" not in json.loads((a/r.REPORT).read_bytes())
    (a/r.HTML).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        r.verify(a, first["observation_sha256"], first["readiness_sha256"])
    with pytest.raises(ValueError):
        r.verify(b, "0"*64, first["readiness_sha256"])


def test_optional_metadata_safe_paths(tmp_path):
    project = b'{"dependencies":{"react":"18"}}'
    lock = b'{"packages":{"node_modules/react":{"version":"18.3.1"}}}'
    assert r._node_direct(tmp_path, project, lock) == {"react": "missing"}
    p = tmp_path/"apps/web/node_modules/react/package.json"
    p.parent.mkdir(parents=True)
    p.write_text('{"version":"18.3.1"}')
    assert r._node_direct(tmp_path, project, lock) == {"react": "exact_lock_version"}
    p.write_text('{"version":"19.0.0"}')
    assert r._node_direct(tmp_path, project, lock) == {"react": "lock_version_mismatch"}


def test_no_raw_capacity_or_paths_in_report():
    raw = r._files(observation())[r.REPORT]
    assert b"hostname" in raw  # limitation, never actual value
    assert b"archive_sha256" not in raw and b"revision" not in raw
    assert b"free_bytes" not in raw and b"C:\\" not in raw


def test_wrong_source_archive(tmp_path):
    invalid = tmp_path/"x.zip"
    invalid.write_bytes(b"not zip")
    with pytest.raises(ValueError):
        r._read_archive(invalid, "0"*64, Path.cwd(), "a"*40)


def test_full_stack_replay_canonical_order(tmp_path, monkeypatch):
    obs = observation()
    obs["optional_full_stack"] = {"node_version": "24.17.0", "next_engine_minimum": "18.17.0",
        "node_engine_status": "declared_minimum_met", "python_direct": {"zlib": "missing", "numpy": "missing"},
        "npm_direct": {"react": "missing", "echarts": "missing"}}
    monkeypatch.setattr(r, "observe", lambda *args: obs)
    output = tmp_path/"probe"
    result = r.create(output)
    assert r.verify(output, result["observation_sha256"], result["readiness_sha256"])["verified"]
