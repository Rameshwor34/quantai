import json

import pytest

from quantai.paper.model import canonical
from quantai.research import trial_evaluation_summary as s


def readiness(block=False):
    return {"criteria": {"disk_headroom": not block}, "optional_full_stack": None,
            "generated_trial_preflight": "blocked" if block else "heuristic_gates_met_not_execution",
            "actions": ["choose fresh extraction"] if block else [],
            "optional_full_stack_action": "not_checked_not_required"}


def saved(directory, native="a"*64, archive="b"*64, runtime="windows", blocked=False):
    body = s._body(readiness(blocked), {"python": "3.12.10", "platform_family": runtime})
    public = {s.JSON: canonical(body)+b"\n", s.HTML: s._render(body)}
    proof = {"schema": s.PROOF_SCHEMA, "archive_sha256": archive, "revision": "c"*40,
             "native_completion_sha256": native, "scorecard_sha256": native,
             "trial_completion_sha256": "d"*64, "observation_sha256": "e"*64, "readiness_sha256": "f"*64,
             "retained_trial_file_count": len(s.NAMES), "summary": body,
             "files": {k: s.paths._sha(raw) for k,raw in public.items()}, "authorization": dict(s.AUTH)}
    raw = canonical(proof)+b"\n"
    directory.mkdir()
    for name, blob in {**public, s.PROOF: raw}.items():
        (directory/name).write_bytes(blob)
    return s.paths._sha(raw)


def test_install_blocker_does_not_erase_verified_technical_demo():
    body = s._body(readiness(True), {"python": "3.12.10", "platform_family": "windows"})
    assert body["recorded_installation"] == "blocked"
    assert body["technical_execution"] == "generated_trial_exact_same_runtime_replay_verified"
    assert body["recorded_installation_actions"]
    assert not any(body["authorization"].values())


def test_actual_human_and_probe_link_not_claimed():
    body = s._body(readiness(), {"python": "3.12.10", "platform_family": "linux"})
    assert body["host_probe_authenticated_to_execution"] is False
    assert body["authorization"]["customer_acceptance"] is False
    assert body["archive_historical_runtime_digest_required"] is False


def test_compare_compatible_runtime_distinct_digests(tmp_path):
    a,b = tmp_path/"a",tmp_path/"b"
    pa = saved(a, runtime="windows")
    pb = saved(b, native="9"*64, runtime="linux")
    body = s.compare_recorded(a, pa, b, pb)
    assert body["same_generated_technical_oracles"] is True
    assert body["same_verification_runtime_descriptor"] is False
    assert body["native_digest_equality_observed_not_required"] is False
    assert body["scorecard_digest_equality_observed_not_required"] is False
    assert body["underlying_runs_replayed_during_comparison"] is False
    assert body["independent_execution_count_authenticated"] is False


def test_same_receipts_not_proof_independent_history(tmp_path):
    a,b = tmp_path/"a",tmp_path/"b"
    pa,pb = saved(a),saved(b)
    body = s.compare_recorded(a, pa, b, pb)
    assert body["same_verification_runtime_descriptor"] is True
    assert body["native_digest_equality_observed_not_required"] is True
    assert body["independent_execution_count_authenticated"] is False


def test_mismatched_archive(tmp_path):
    a,b = tmp_path/"a",tmp_path/"b"
    pa,pb = saved(a),saved(b, archive="1"*64)
    with pytest.raises(ValueError):
        s.compare_recorded(a, pa, b, pb)


@pytest.mark.parametrize("name", [s.JSON, s.HTML, s.PROOF])
def test_missing_or_tampered_packet(tmp_path, name):
    a = tmp_path/"a"
    p = saved(a)
    (a/name).write_bytes(b"changed")
    with pytest.raises(ValueError):
        s._saved(a, p)


def test_extra_output(tmp_path):
    a = tmp_path/"a"
    p = saved(a)
    (a/"extra.txt").write_bytes(b"unexpected")
    with pytest.raises(ValueError):
        s._saved(a, p)


def test_forged_authorization_rejected_even_new_pin(tmp_path):
    a = tmp_path/"a"
    saved(a)
    p = json.loads((a/s.PROOF).read_bytes())
    p["authorization"]["commercial_release"] = True
    raw = canonical(p)+b"\n"
    (a/s.PROOF).write_bytes(raw)
    with pytest.raises(ValueError):
        s._saved(a, s.paths._sha(raw))


def test_summary_no_private_commitments():
    out = canonical(s._body(readiness(), {"python": "3.12.10", "platform_family": "linux"}))
    assert b"archive_sha256" not in out and b"trial_completion_sha256" not in out


def test_exact_create_verify_and_no_overwrite(tmp_path, monkeypatch):
    origin = tmp_path/"origin"
    saved(origin)
    files = {name:(origin/name).read_bytes() for name in (s.JSON,s.HTML,s.PROOF)}
    monkeypatch.setattr(s, "compose", lambda *args: files)
    a,b = tmp_path/"a",tmp_path/"b"
    first = s.create(a)
    assert first == s.create(b)
    assert s.verify(a, first["private_proof_sha256"]) == first
    with pytest.raises(ValueError):
        s.create(a)
    with pytest.raises(ValueError):
        s.verify(a, "0"*64)


def test_failed_input_does_not_create_summary(tmp_path, monkeypatch):
    def fail(*args):
        raise ValueError("mismatch")
    monkeypatch.setattr(s, "compose", fail)
    a = tmp_path/"a"
    with pytest.raises(ValueError):
        s.create(a)
    assert not a.exists()


def test_partial_retained_trial_inventory_rejected(tmp_path):
    root = tmp_path/"root"
    root.mkdir()
    (root/"file.txt").write_bytes(b"ok")
    with pytest.raises(ValueError):
        s.buyer._inventory(root, {"file.txt": b"ok", **dict.fromkeys(s.NAMES, b"expected")})


def test_mismatch_probe_archive_prevents_replay(tmp_path, monkeypatch):
    trial = tmp_path/"trial"
    trial.mkdir()
    ready = tmp_path/"ready"
    ready.mkdir()
    marker = trial/(s.TRIAL+"trial-complete.json")
    marker.parent.mkdir(parents=True)
    marker.write_bytes(b"generated")
    obs = canonical({"archive_sha256": "7"*64, "revision": "a"*40})
    (ready/s.install.OBS).write_bytes(obs)
    monkeypatch.setattr(s.install, "_read_archive", lambda *args: {})
    monkeypatch.setattr(s.install, "verify", lambda *args: {})
    monkeypatch.setattr(s, "_trusted_replay", lambda *args: pytest.fail("must not replay a mismatched probe"))
    with pytest.raises(ValueError):
        s.compose(tmp_path, "a"*40, tmp_path/"x.zip", "8"*64, trial, s.paths._sha(b"generated"),
                  ready, s.paths._sha(obs), "0"*64)


def test_recorded_wrong_revision_rejected(tmp_path):
    a,b = tmp_path/"a",tmp_path/"b"
    pa = saved(a)
    saved(b)
    proof = json.loads((b/s.PROOF).read_bytes())
    proof["revision"] = "8"*40
    raw = canonical(proof)+b"\n"
    (b/s.PROOF).write_bytes(raw)
    with pytest.raises(ValueError):
        s.compare_recorded(a, pa, b, s.paths._sha(raw))


def test_false_authorization_cannot_be_integer_zero(tmp_path):
    a = tmp_path/"a"
    saved(a)
    p = json.loads((a/s.PROOF).read_bytes())
    p["authorization"]["commercial_release"] = 0
    raw = canonical(p)+b"\n"
    (a/s.PROOF).write_bytes(raw)
    with pytest.raises(ValueError):
        s._saved(a, s.paths._sha(raw))


def test_wrong_retained_trial_marker(tmp_path, monkeypatch):
    trial = tmp_path/"trial"
    trial.mkdir()
    ready = tmp_path/"ready"
    ready.mkdir()
    marker = trial/(s.TRIAL+"trial-complete.json")
    marker.parent.mkdir(parents=True)
    marker.write_bytes(b"changed")
    obs = canonical({"archive_sha256": "8"*64, "revision": "a"*40})
    (ready/s.install.OBS).write_bytes(obs)
    report = canonical(readiness())
    (ready/s.install.REPORT).write_bytes(report)
    monkeypatch.setattr(s.install, "_read_archive", lambda *args: {})
    monkeypatch.setattr(s.install, "verify", lambda *args: {})
    monkeypatch.setattr(s, "_trusted_replay", lambda *args: ({s.TRIAL+"trial-complete.json": b"expected"}, {}))
    with pytest.raises(ValueError, match="compatible-runtime replay"):
        s.compose(tmp_path, "a"*40, tmp_path/"x.zip", "8"*64, trial, s.paths._sha(b"changed"),
                  ready, s.paths._sha(obs), s.paths._sha(report))
