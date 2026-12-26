"""Generated-only completed SDK archive, restoration and hostile containers."""
import io
import json
import zipfile
from pathlib import Path

import pytest

from quantai import sdk_job_archive as archive
from quantai import sdk_local_jobs as jobs
from quantai.paper.model import canonical
from quantai.research.validation_change_control import digest

ROOT = Path(__file__).parent


def generated(root, private=False):
    from runpy import run_path
    make = run_path(str(ROOT / "test_sdk_local_jobs.py"))["make_case"]
    source = root / "input"
    root.mkdir(exist_ok=True)
    path, pin = make(source)
    if not private:
        obj = json.loads(path.read_bytes())
        for row in obj["jobs"]:
            row["output"] = "redacted_only"
        raw = canonical(obj)+b"\n"
        path.write_bytes(raw)
        pin = digest(raw)
    completed = root/"completed"
    result = jobs.run(path, pin, completed)
    return path, pin, completed, result["job_run_sha256"]


@pytest.fixture
def case(tmp_path):
    return generated(tmp_path/"redacted")


def snapshot(path):
    return {p.name: p.read_bytes() for p in sorted(path.iterdir()) if p.is_file()}


def test_deterministic_archive_and_actual_restored_native_replay(case, tmp_path):
    path, manifest_pin, complete, completion_pin = case
    first = tmp_path/"first.zip"
    second = tmp_path/"second.zip"
    a = archive.pack(complete, completion_pin, first)
    b = archive.pack(complete, completion_pin, second)
    assert a == b and first.read_bytes() == second.read_bytes()
    assert a["private_native_present"] is False and a["source_replayed"] is False
    loaded = archive.inspect(first, a["archive_sha256"])
    assert loaded == a
    restored = tmp_path/"restored"
    r = archive.restore(first, a["archive_sha256"], restored)
    assert r["exact_restored_inventory_checked"] and r["public_sharing_cleared"] is False
    assert snapshot(complete) == snapshot(restored)
    assert jobs.verify(path, manifest_pin, restored, completion_pin)["exact_local_recomputation"]
    assert not any(n.endswith("-private-native.json") for n in snapshot(restored))


def test_private_separate_opt_in_pack_inspect_restore(tmp_path):
    path, mp, complete, cp = generated(tmp_path/"private", private=True)
    target = tmp_path/"private.zip"
    with pytest.raises(ValueError):
        archive.pack(complete, cp, target)
    assert not target.exists()
    result = archive.pack(complete, cp, target, allow_private=True)
    assert result["private_native_present"]
    with pytest.raises(ValueError):
        archive.inspect(target, result["archive_sha256"])
    restored = tmp_path/"restored"
    with pytest.raises(ValueError):
        archive.restore(target, result["archive_sha256"], restored)
    assert not restored.exists()
    archive.inspect(target, result["archive_sha256"], allow_private=True)
    archive.restore(target, result["archive_sha256"], restored, allow_private=True)
    assert snapshot(complete) == snapshot(restored)
    assert jobs.verify(path, mp, restored, cp)["exact_local_recomputation"]


def test_immutable_original_and_no_overwrite(case, tmp_path):
    _, _, complete, cp = case
    original = snapshot(complete)
    target = tmp_path/"backup.zip"
    packed = archive.pack(complete, cp, target)
    old = target.read_bytes()
    with pytest.raises(FileExistsError):
        archive.pack(complete, cp, target)
    restored = tmp_path/"restore"
    archive.restore(target, packed["archive_sha256"], restored)
    with pytest.raises(FileExistsError):
        archive.restore(target, packed["archive_sha256"], restored)
    assert snapshot(complete) == original == snapshot(restored)
    assert target.read_bytes() == old


@pytest.mark.parametrize("operation", ["extra", "missing", "tamper", "completion"])
def test_completed_directory_inventory_required(case, operation):
    _, _, complete, cp = case
    if operation == "extra":
        (complete/"extra.json").write_bytes(b"secret")
    elif operation == "missing":
        (complete/"job-0001-native-summary.json").unlink()
    elif operation == "tamper":
        (complete/"job-0001-native-summary.json").write_bytes(b"changed")
    else:
        (complete/jobs.COMPLETE).unlink()
    with pytest.raises((ValueError, OSError)):
        archive.pack_bytes(complete, cp)


def test_wrong_pins(case, tmp_path):
    _, _, complete, cp = case
    with pytest.raises(ValueError):
        archive.pack_bytes(complete, "0"*64)
    target = tmp_path/"backup.zip"
    archive.pack(complete, cp, target)
    with pytest.raises(ValueError):
        archive.restore(target, "0"*64, tmp_path/"restored")
    assert not (tmp_path/"restored").exists()


def changed_zip(raw, action):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as source, zipfile.ZipFile(out, "w") as dest:
        for info in source.infolist():
            data = source.read(info)
            if action == "compression" and info.filename == archive.INDEX:
                info.compress_type = zipfile.ZIP_DEFLATED
            if action == "time" and info.filename == archive.INDEX:
                info.date_time = (2026, 12, 26, 1, 2, 4)
            if action == "symlink" and info.filename == archive.INDEX:
                info.external_attr = 0o120777 << 16
            if action == "changed_index" and info.filename == archive.INDEX:
                data += b" "
            dest.writestr(info, data)
        if action == "path":
            dest.writestr("../outside.json", b"bad")
        if action == "extra":
            dest.writestr("job-9999-native-summary.json", b"bad")
        if action == "duplicate":
            with pytest.warns(UserWarning):
                dest.writestr(archive.INDEX, b"bad")
    return out.getvalue()


@pytest.mark.parametrize("action", ["compression", "time", "symlink", "changed_index", "path", "extra", "duplicate"])
def test_repin_hostile_container_refused(case, tmp_path, action):
    _, _, complete, cp = case
    raw = archive.pack_bytes(complete, cp)
    bad = changed_zip(raw, action)
    target = tmp_path/"bad.zip"
    target.write_bytes(bad)
    with pytest.raises(ValueError):
        archive.restore(target, digest(bad), tmp_path/"restored")
    assert not (tmp_path/"restored").exists()


def test_trailing_bytes_or_noncanonical_byte_order_refused(case, tmp_path):
    _, _, complete, cp = case
    raw = archive.pack_bytes(complete, cp)
    for idx, bad in enumerate((raw + b"junk", b"prefix" + raw)):
        target = tmp_path/f"bad-{idx}.zip"
        target.write_bytes(bad)
        with pytest.raises(ValueError):
            archive.inspect(target, digest(bad))


def test_mismatched_summary_even_repinned_completion_refused(case):
    _, _, complete, _ = case
    name = "job-0001-native-summary.json"
    original = json.loads((complete/name).read_bytes())
    original["receipt_sha256"] = "0"*64
    del original["content_sha256"]
    raw = canonical({**original, "content_sha256": digest(canonical(original))})+b"\n"
    (complete/name).write_bytes(raw)
    body = json.loads((complete/jobs.COMPLETE).read_bytes())
    del body["content_sha256"]
    for item in body["jobs"][0]["artifacts"]:
        if item["file"] == name:
            item["sha256"] = digest(raw)
    completion = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    (complete/jobs.COMPLETE).write_bytes(completion)
    with pytest.raises(ValueError):
        archive.pack_bytes(complete, digest(completion))


def test_unexpected_artifact_role_even_resealed_completion(case):
    _, _, complete, _ = case
    body = json.loads((complete/jobs.COMPLETE).read_bytes())
    del body["content_sha256"]
    body["jobs"][0]["artifacts"][0]["file"] = "private-source.txt"
    completion = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    (complete/jobs.COMPLETE).write_bytes(completion)
    with pytest.raises(ValueError):
        archive.pack_bytes(complete, digest(completion))


def test_fixed_container_time_no_source_clock_rewrite(case):
    _, _, complete, cp = case
    raw = archive.pack_bytes(complete, cp)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert all(i.date_time == archive.STAMP and i.compress_type == zipfile.ZIP_STORED for i in z.infolist())
        index = json.loads(z.read(archive.INDEX))
        assert index["container_timestamp_semantics"] == "fixed_1980_for_determinism_not_evidence_or_capture_time"
        assert index["source_replayed"] is False
        assert z.read(jobs.COMPLETE) == (complete/jobs.COMPLETE).read_bytes()
        assert all(not name.endswith((".txt", ".csv")) for name in z.namelist())
        assert "manifest.json" not in z.namelist()


def test_no_source_replay_or_network_when_archiving(case, monkeypatch, tmp_path):
    import socket
    _, _, complete, cp = case
    def refuse(*args, **kwargs):
        pytest.fail("unexpected source replay or network")
    monkeypatch.setattr(jobs, "compose", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    target = tmp_path/"backup.zip"
    result = archive.pack(complete, cp, target)
    archive.restore(target, result["archive_sha256"], tmp_path/"restored")


def test_forged_redacted_unknown_field_refused_even_repinned(case):
    _, _, complete, _ = case
    name = "job-0006-preflight.json"
    doc = json.loads((complete/name).read_bytes())
    del doc["body_sha256"]
    doc["diagnostics"][0]["known_fields"] = ["SECRET_PRIVATE_FIELD"]
    raw = canonical({**doc, "body_sha256": digest(canonical(doc))})+b"\n"
    (complete/name).write_bytes(raw)
    body = json.loads((complete/jobs.COMPLETE).read_bytes())
    del body["content_sha256"]
    row = body["jobs"][5]
    row["preflight_receipt_sha256"] = digest(raw)
    row["artifacts"][0]["sha256"] = digest(raw)
    completion = canonical({**body, "content_sha256": digest(canonical(body))})+b"\n"
    (complete/jobs.COMPLETE).write_bytes(completion)
    with pytest.raises(ValueError):
        archive.pack_bytes(complete, digest(completion))


def test_reserved_archive_name_refused(case, tmp_path):
    _, _, complete, cp = case
    with pytest.raises(ValueError):
        archive.pack(complete, cp, tmp_path/"CON.zip")
