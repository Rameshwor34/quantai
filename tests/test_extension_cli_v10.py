"""Read-only packaged CLI dispatch constraints and local doctor witness."""

import json

import pytest

from quantai.cli import doctor, main


def test_doctor_metadata_only(capsys):
    assert main(["doctor"]) == 0
    value = json.loads(capsys.readouterr().out)
    assert value["schema"] == "quantai-doctor-v1"
    assert "no network" in value["scope"]
    assert "torch" in value["dependency_versions"]
    assert value["quantai_version"] == doctor()["quantai_version"]


def test_version_and_help(capsys):
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0 and "quantai " in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        main(["--help"])
    assert e.value.code == 0
    assert "plan only" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [
    ["run"], ["trade"], ["verify-replay"], ["plan-replay", "--data", "real"],
    ["audit-deps"], ["compare-campaign", "a", "b", "--market", "unknown"],
])
def test_no_unsafe_or_implicit_action(argv):
    with pytest.raises(SystemExit) as e:
        main(argv)
    assert e.value.code == 2


def test_dependency_audit_requires_explicit_files(tmp_path, capsys):
    lock, project = tmp_path / "lock", tmp_path / "project"
    # Deliberately uninstalled fictitious dependency; report must fail-closed in strict mode.
    lock.write_text("quantai-fixture-not-real==1.0\n")
    project.write_text('[project]\nname="fixture"\nversion="1"\ndependencies=["quantai-fixture-not-real"]\n[project.optional-dependencies]\ndev=[]\n')
    assert main(["audit-deps", "--lock", str(lock), "--project", str(project), "--require-exact"]) == 1
    value = json.loads(capsys.readouterr().out)
    assert value["component_counts"]["missing"] == 1
