"""Marker-aware dependency inventory and metadata drift regression tests."""

import importlib.metadata
from types import SimpleNamespace

import pytest
from packaging.markers import default_environment
from packaging.requirements import Requirement

from quantai.research.dependency_audit import audit_lock, compare_pin, parse_exact_lock


def test_platform_markers_and_local_tags():
    env = {**default_environment(), "sys_platform": "win32"}
    active, inactive = parse_exact_lock("torch==2.2\nlinuxonly==1; sys_platform == 'linux'\n", env)
    assert set(active) == {"torch"} and inactive == ["linuxonly"]
    assert compare_pin(active["torch"], "2.2+cpu") == "compatible_local_or_normalized"
    assert compare_pin(active["torch"], "2.3+cpu") == "version_drift"
    assert compare_pin(active["torch"], None) == "missing"
    assert compare_pin(Requirement("torch==2.2"), "2.2.0") == "exact"


@pytest.mark.parametrize("text", [
    "a>=1",
    "a==1.*",
    "a[extra]==1",
    "a @ https://example.invalid/a.whl",
    "--index-url https://example.invalid",
    "a==1\na==2",
])
def test_invalid_lock(text):
    with pytest.raises(ValueError):
        parse_exact_lock(text, default_environment())


def test_inventory_reports_drift_and_metadata_edges(tmp_path):
    lock = tmp_path / "requirements.lock"
    project = tmp_path / "pyproject.toml"
    lock.write_text("a==1\nb==2\nc==3\n", encoding="utf-8")
    project.write_text('[project]\nname="fixture"\nversion="0"\ndependencies=["a>=1"]\n[project.optional-dependencies]\ndev=["c>=3"]\n',
                       encoding="utf-8")
    records = {
        "a": SimpleNamespace(version="1", requires=["b>=2", "x>=1; sys_platform == 'never'"]),
        "b": SimpleNamespace(version="2.1", requires=["c>=3", "d>=1"]),
    }

    def get(name):
        if name not in records:
            raise importlib.metadata.PackageNotFoundError(name)
        return records[name]

    r = audit_lock(lock, project, get_distribution=get)
    assert r["component_counts"] == {"exact": 1, "missing": 1, "version_drift": 1}
    assert {e["kind"] for e in r["issues"]} == {"missing", "version_drift", "metadata_missing",
                                                "metadata_missing_lock", "direct_unsatisfied"}
    assert r == audit_lock(lock, project, get_distribution=get)
    assert not any(e["to"] == "x" for e in r["active_default_metadata_edges"])
