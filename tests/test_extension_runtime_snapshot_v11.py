"""Observed dependency snapshot admission and local no-overwrite regressions."""

import importlib.metadata

import pytest

from quantai.research.runtime_snapshot import (
    make_runtime_snapshot,
    verify_runtime_snapshot,
    write_runtime_snapshot,
)


@pytest.fixture
def source(tmp_path):
    lock = tmp_path/"requirements.lock"
    project = tmp_path/"pyproject.toml"
    installed = importlib.metadata.version("packaging")
    lock.write_text(f"packaging=={installed}\n", encoding="utf-8")
    project.write_text('[project]\nname="fixture"\nversion="0"\ndependencies=["packaging>=1"]\n[project.optional-dependencies]\ndev=[]\n',
                       encoding="utf-8")
    return lock, project


def test_deterministic_observed_host_files(source,tmp_path):
    lock,project=source
    a,b=tmp_path/"a",tmp_path/"b"
    first=write_runtime_snapshot(lock,project,a)
    second=write_runtime_snapshot(lock,project,b)
    assert first == second and first["pin_count"]==1
    assert (a/"requirements-observed.txt").read_bytes()==(b/"requirements-observed.txt").read_bytes()
    assert verify_runtime_snapshot(a,expected_receipt_sha256=first["receipt_sha256"])==first
    with pytest.raises(FileExistsError):
        write_runtime_snapshot(lock,project,a)


def test_tampered_observed_requirements(source,tmp_path):
    lock,project=source
    p=tmp_path/"a"
    write_runtime_snapshot(lock,project,p)
    with (p/"requirements-observed.txt").open("ab") as f:
        f.write(b"not-allowed==1\n")
    with pytest.raises(ValueError,match="receipt/version"):
        verify_runtime_snapshot(p)


def test_missing_metadata_no_snapshot(source,tmp_path):
    lock,project=source
    lock.write_text("quantai-fixture-nonexistent==1\n")
    with pytest.raises(ValueError,match="incomplete or unsatisfied"):
        write_runtime_snapshot(lock,project,tmp_path/"missing")
    assert not (tmp_path/"missing").exists()


def test_version_drift_is_observed_not_silenced(source):
    lock,project=source
    lock.write_text("packaging==1.0\n")
    payload, receipt=make_runtime_snapshot(lock,project)
    assert receipt["version_counts"]=={"version_drift":1}
    assert b"packaging==1.0\n" not in payload
    assert receipt["lock_drift"][0]["pinned"]=="1.0"
    assert "not a portable" in receipt["scope"]


def test_receipt_pin_rejected(source,tmp_path):
    p=tmp_path/"a"
    write_runtime_snapshot(*source,p)
    with pytest.raises(ValueError,match="digest mismatch"):
        verify_runtime_snapshot(p,expected_receipt_sha256="0"*64)
