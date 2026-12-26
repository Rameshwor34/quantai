"""Actual local generated Git commits; conservative scope and stale-baseline controls."""
import json
import subprocess

import pytest

from quantai.research import release_diff_impact as i
from quantai.research.evidence_bundle import FIXED_DOCS
from quantai.research.validation_change_control import digest


def git(repo,*args):
    return subprocess.run(["git",*args],cwd=repo,check=True,capture_output=True,timeout=20).stdout


def write(repo,name,raw=b"generated test"):
    path=repo/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw)
    return path


def commit(repo,label):
    git(repo,"add","-A")
    git(repo,"-c","user.name=Generated test","-c","user.email=generated@example.invalid","commit","-m",label)
    return git(repo,"rev-parse","HEAD").decode().strip()


@pytest.fixture
def repository(tmp_path):
    repo=tmp_path/"repo"
    repo.mkdir()
    git(repo,"init","-q")
    git(repo,"config","core.autocrlf","false")
    for name in FIXED_DOCS:
        write(repo,name,b"generated source fixture")
    for name in ("src/quantai/research/external_forecast_validation.py",
                 "src/quantai/research/local_evidence_dossier_v2.py",
                 "src/quantai/research/forecast_numerical_portability.py",
                 "tests/test_external_forecast_validation.py","tests/test_sdk_local_jobs.py",
                 "scripts/mode.py","tests/test_old.py"):
        write(repo,name)
    base=commit(repo,"base")
    return repo,base


def test_actual_committed_forecast_and_producer_impact(repository):
    repo,base=repository
    write(repo,"src/quantai/research/external_forecast_validation.py",b"corrected generated")
    write(repo,"src/quantai/research/local_evidence_dossier_v2.py",b"explicit current producer change")
    write(repo,"tests/test_forecast_log_loss_portability.py",b"generated regression")
    head=commit(repo,"repair")
    raw=i.review(repo,base,head)
    assert raw==i.review(repo,base,head)
    d=json.loads(raw)
    assert d["changed_path_count"]==3 and d["full_release_validation_required"]
    assert not any(d["assertions"].values())
    assert set(d["priority_test_groups"])=={"forecast_numerics","native_sdk_api","generated_ci","producer_evidence"}
    assert "tests/test_forecast_log_loss_portability.py" in d["priority_python_test_paths_present"]
    assert "tests/test_generated_validation_api.py" in d["priority_test_paths_absent_in_candidate"]
    rows={r["path"]:r for r in d["changes"]}
    fc=rows["src/quantai/research/external_forecast_validation.py"]
    assert fc["before"]["sha256"]==digest(b"generated test")
    assert fc["after"]["sha256"]==digest(b"corrected generated")
    assert fc["kind"]=="content_modified"
    rel={r["dependent"]:r for r in d["pin_relationship_reviews"]}
    assert rel["src/quantai/research/local_evidence_dossier_v2.py"]["dependent_changed"]
    assert not rel["src/quantai/research/forecast_numerical_portability.py"]["dependent_changed"]
    assert all(r["explicit_review_required"] for r in rel.values())


def test_docs_only_is_not_release_clearance(repository):
    repo,base=repository
    write(repo,"reports/guide.md",b"generated documentation")
    head=commit(repo,"doc")
    d=json.loads(i.review(repo,base,head))
    assert d["status"]=="documentation_claim_review_only"
    assert d["priority_test_groups"]==[]
    assert d["full_release_validation_required"] and not d["assertions"]["release_authorized"]


def test_executable_bit_and_rename_delete_add(repository):
    repo,base=repository
    git(repo,"update-index","--chmod=+x","scripts/mode.py")
    # Explicit index-only mode commit; do not run add -A which may reset on Windows.
    git(repo,"-c","user.name=Generated test","-c","user.email=generated@example.invalid","commit","-m","mode")
    mode=git(repo,"rev-parse","HEAD").decode().strip()
    d=json.loads(i.review(repo,base,mode))
    assert d["changes"][0]["kind"]=="mode_only"
    assert d["changes"][0]["before"]["sha256"]==d["changes"][0]["after"]["sha256"]
    git(repo,"mv","tests/test_old.py","tests/test_new.py")
    git(repo,"-c","user.name=Generated test","-c","user.email=generated@example.invalid","commit","-m","move")
    head=git(repo,"rev-parse","HEAD").decode().strip()
    result=json.loads(i.review(repo,mode,head))
    assert {row["kind"] for row in result["changes"]}=={"added","deleted"}
    assert result["deleted_test_paths"]==["tests/test_old.py"]


def test_unknown_dependency_and_frozen_relationships(repository):
    repo,base=repository
    write(repo,"requirements.lock",b"new generated lock")
    write(repo,"tests/fixtures/generated_sdk_acceptance_recipe_v1.json",b"synthetic change")
    write(repo,"unknown.new",b"unknown source")
    head=commit(repo,"mixed")
    d=json.loads(i.review(repo,base,head))
    assert "dependency_or_runtime" in d["categories"] and "unclassified_review" in d["categories"]
    assert "frozen_generated_inputs_or_expectations" in d["categories"]
    assert set(d["priority_test_groups"])==set(i.GROUPS)
    assert not d["assertions"]["baseline_refresh_authorized"]
    assert any(r["relationship"]=="historical_source_replay_not_automatically_updated"
               for r in d["pin_relationship_reviews"])


def test_no_changes_and_dirty_worktree_excluded(repository):
    repo,base=repository
    raw=i.review(repo,base,base)
    write(repo,"src/quantai/research/external_forecast_validation.py",b"uncommitted")
    write(repo,"untracked.txt",b"not in committed tree")
    assert i.review(repo,base,base)==raw
    d=json.loads(raw)
    assert d["status"]=="no_committed_changes" and not d["assertions"]["working_tree_validated"]


def test_reverse_ancestry_abbreviated_or_missing_revision_refuse(repository):
    repo,base=repository
    write(repo,"README.md",b"new doc")
    head=commit(repo,"doc")
    for a,b in ((head,base),(base[:7],head),(base,"0"*40)):
        with pytest.raises((ValueError,subprocess.CalledProcessError)):
            i.review(repo,a,b)


def test_bounds_refuse_not_partially_review(repository,monkeypatch):
    repo,base=repository
    write(repo,"README.md",b"changed")
    head=commit(repo,"doc")
    monkeypatch.setattr(i,"MAX_CHANGED_BYTES",1)
    with pytest.raises(ValueError,match="full suite"):
        i.review(repo,base,head)


def test_raw_tree_refuses_and_receipt_exact_replay(repository,tmp_path):
    repo,base=repository
    write(repo,"reports/guide.md",b"doc")
    head=commit(repo,"doc")
    raw=i.review(repo,base,head)
    out=tmp_path/"review.json"
    i.persist(out,raw)
    assert i.verify(repo,base,head,out,digest(raw))["verified"]
    with pytest.raises((OSError,ValueError)):
        i.persist(out,raw)
    with pytest.raises(ValueError):
        i.verify(repo,base,head,out,"0"*64)
    write(repo,"data/raw.csv",b"not allowed")
    unsafe=commit(repo,"unsafe")
    with pytest.raises(ValueError):
        i.review(repo,head,unsafe)
