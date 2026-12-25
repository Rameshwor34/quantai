"""Deterministic exact-Git source archive and package source parity regressions."""

import io
import subprocess
import tarfile
import zipfile

import pytest

from quantai.research.package_witness import canonical_source_archive, verify_wheel_source


@pytest.fixture
def source_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src/quantai").mkdir(parents=True)
    (repo / ".gitattributes").write_text("*.py text eol=lf\n", encoding="utf-8")
    (repo / "src/quantai/__init__.py").write_bytes(b"# source\r\nVALUE = 42\r\n")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "-qm", "fixture"], cwd=repo, check=True)
    name = "src/quantai/__init__.py"
    oid = subprocess.check_output(["git", "rev-parse", "HEAD:"+name], cwd=repo, text=True).strip()
    data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=repo)
    return repo, {name: {"oid": oid, "bytes": len(data)}}, data


def test_canonical_archive_avoids_newline_transform(source_repo):
    repo, tree, source = source_repo
    assert b"\r" not in source
    a = canonical_source_archive(repo, tree, 1000000000)
    (repo / "src/quantai/__init__.py").write_bytes(b"dirty change")
    b = canonical_source_archive(repo, tree, 1000000000)
    assert a == b
    with tarfile.open(fileobj=io.BytesIO(a)) as archive:
        assert archive.extractfile("src/quantai/__init__.py").read() == source


def test_wheel_exact_pinned_source_parity(source_repo, tmp_path):
    repo, tree, source = source_repo
    wheel = tmp_path / "toy.whl"
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("quantai/__init__.py", source)
    assert verify_wheel_source(repo, tree, wheel)["exact_git_blob_parity"]
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("quantai/__init__.py", source.replace(b"\n", b"\r\n"))
    with pytest.raises(ValueError, match="bytes differ"):
        verify_wheel_source(repo, tree, wheel)


def test_extra_module_rejected(source_repo, tmp_path):
    repo, tree, source = source_repo
    wheel = tmp_path / "toy.whl"
    with zipfile.ZipFile(wheel, "w") as z:
        z.writestr("quantai/__init__.py", source)
        z.writestr("quantai/extra.py", b"fixture")
    with pytest.raises(ValueError, match="module set"):
        verify_wheel_source(repo, tree, wheel)
