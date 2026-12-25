"""Deterministic documentation bundle identity and fail-closed verification."""

import io
import json
import subprocess
import zipfile

import pytest

from quantai.research.evidence_bundle import (
    FIXED_DOCS,
    build_bundle,
    digest,
    milestone_catalog,
    verify_bundle,
)


def commit(repo):
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "fixture"], cwd=repo, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()


def register(n, pending=None):
    return "\n".join(f"| M{k:02} | deliverable {k} | {'**Pending**' if k == pending else 'value'} |"
                     for k in range(n-39, n+1)).encode("utf-8")


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for name in FIXED_DOCS:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps({"snapshot_sha256": "a"*64}) if name.endswith(".json") else "documentation"
        p.write_text(data, encoding="utf-8")
    (tmp_path / "reports/extension_40_milestones.md").write_bytes(register(40, pending=40))
    (tmp_path / "ignored-sensitive.csv").write_text("not allowed")
    revision = commit(tmp_path)
    return tmp_path, revision


def test_deterministic_git_pinned_archive(repo):
    p, revision = repo
    first = build_bundle(p, revision)
    (p / "README.md").write_text("dirty working tree ignored")
    second = build_bundle(p, revision)
    assert first == second
    result = verify_bundle(first, expected_sha256=digest(first))
    assert result["documented_milestones"] == 39
    assert result["pending_milestones"] == [40]
    assert result["independently_pinned"]
    with zipfile.ZipFile(io.BytesIO(first)) as z:
        assert "ignored-sensitive.csv" not in z.namelist()
        assert z.read("README.md") == b"documentation"


def test_external_digest_mismatch(repo):
    p, revision = repo
    with pytest.raises(ValueError, match="pinned"):
        verify_bundle(build_bundle(p, revision), expected_sha256="0"*64)


def test_unexpected_archive_member_rejected(repo):
    p, revision = repo
    stream = io.BytesIO(build_bundle(p, revision))
    with zipfile.ZipFile(stream, "a") as z:
        z.writestr("../escape", "not allowed")
    with pytest.raises(ValueError, match="unexpected"):
        verify_bundle(stream.getvalue())


def test_duplicate_archive_member_rejected(repo):
    p, revision = repo
    stream = io.BytesIO(build_bundle(p, revision))
    with zipfile.ZipFile(stream, "a") as z, pytest.warns(UserWarning, match="Duplicate"):
        z.writestr("README.md", "not allowed")
    with pytest.raises(ValueError, match="duplicate"):
        verify_bundle(stream.getvalue())


def test_manifest_tamper_rejected(repo):
    p, revision = repo
    source = io.BytesIO(build_bundle(p, revision))
    target = io.BytesIO()
    with zipfile.ZipFile(source) as original, zipfile.ZipFile(target, "w") as new:
        for item in original.infolist():
            payload = original.read(item.filename)
            new.writestr(item, b"modified" if item.filename == "README.md" else payload)
    with pytest.raises(ValueError, match="manifest"):
        verify_bundle(target.getvalue())


@pytest.mark.parametrize("files", [
    {"reports/extension_80_milestones.md": register(80)},
    {"reports/extension_40_milestones.md": register(40) + b"\n| M40 | duplicate | value |"},
    {"reports/extension_40_milestones.md": b"| M01 | one | value |"},
])
def test_invalid_catalogue(files):
    with pytest.raises(ValueError):
        milestone_catalog(files)
