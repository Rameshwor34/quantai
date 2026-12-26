"""Generated local Git docs ancestry controls; prior test evidence is synthetic."""
import json

import pytest
from test_release_test_handoff import chain as make_chain
from test_release_test_handoff import commit, git, write

from quantai.research import docs_only_release_ancestry as a
from quantai.research import release_test_handoff as h
from quantai.research.public_source_package import build_package
from quantai.research.validation_change_control import digest


@pytest.fixture
def historical(tmp_path):
    chain=make_chain.__wrapped__(tmp_path)
    prior=h.review(*chain)
    path=tmp_path/"prior.json"
    h.persist(path,prior)
    return chain,path,digest(prior)


def candidate(historical,tmp_path,head):
    chain,path,pin=historical
    repo,rev,archive,archive_pin,inventory,evidence,pins,platform=chain
    final=tmp_path/"candidate.zip"
    manifest=build_package(repo,head,final)
    return (repo,rev,archive,archive_pin,inventory,head,final,digest(final.read_bytes()),
            manifest["source_inventory_sha256"],evidence,pins,platform,path,pin)


def test_linear_docs_only_two_steps_exact_replay(historical,tmp_path):
    repo=historical[0][0]
    write(repo,"README.md",b"docs updated")
    commit(repo,"readme")
    write(repo,"reports/extension_40_milestones.md",b"milestone text")
    head=commit(repo,"milestones")
    args=candidate(historical,tmp_path,head)
    raw=a.review(*args)
    assert raw==a.review(*args)
    doc=json.loads(raw)
    assert doc["status"]=="docs_only_ancestry_verified_candidate_tests_not_evidenced"
    assert doc["prior_reported_tests_only"]["revision"]==historical[0][1]
    assert doc["prior_reported_tests_only"]["reported_tests"]==28
    assert doc["prior_tests_not_attributed_to_candidate"] and not any(doc["assertions"].values())
    assert len(doc["linear_docs_only_steps"])==2 and doc["full_release_validation_required"]
    out=tmp_path/"review.json"
    a.persist(out,raw)
    assert a.verify(*args,out,digest(raw))["verified"]
    with pytest.raises((OSError,ValueError)):
        a.persist(out,raw)


def test_intervening_non_doc_change_reverted_is_refused(historical,tmp_path):
    repo=historical[0][0]
    p=write(repo,"src/extra.py",b"temporary code")
    commit(repo,"code")
    p.unlink()
    commit(repo,"revert")
    write(repo,"README.md",b"later docs")
    head=commit(repo,"docs")
    with pytest.raises(ValueError,match="non-document"):
        a.review(*candidate(historical,tmp_path,head))


@pytest.mark.parametrize(("path","data"), [
    ("DATASETS.md",b"other documentation"),
    ("reports/whatever.md",b"unreviewed doc path"),
    ("reports/extension_40_milestones.md",b"binary"+bytes([0])),
])
def test_narrow_document_allowlist_and_text(historical,tmp_path,path,data):
    repo=historical[0][0]
    write(repo,path,data)
    head=commit(repo,"candidate")
    with pytest.raises(ValueError):
        a.review(*candidate(historical,tmp_path,head))


def test_readme_delete_refused(historical,tmp_path):
    repo=historical[0][0]
    (repo/"README.md").unlink()
    head=commit(repo,"delete readme")
    with pytest.raises(ValueError):
        a.review(*candidate(historical,tmp_path,head))


def test_doc_mode_change_refused(historical,tmp_path):
    repo=historical[0][0]
    # Change content and mode, retain Git mode even on Windows.
    write(repo,"README.md",b"executable doc")
    git(repo,"add","README.md")
    git(repo,"update-index","--chmod=+x","README.md")
    git(repo,"-c","user.name=Generated fixture","-c","user.email=generated@example.invalid","commit","-m","mode")
    head=git(repo,"rev-parse","HEAD").decode().strip()
    with pytest.raises(ValueError):
        a.review(*candidate(historical,tmp_path,head))


def test_merge_history_refused_even_with_docs_only_endpoints(historical,tmp_path):
    repo=historical[0][0]
    main=git(repo,"branch","--show-current").decode().strip()
    git(repo,"checkout","-b","docs-side")
    write(repo,"reports/extension_40_milestones.md",b"side doc")
    commit(repo,"side")
    git(repo,"checkout",main)
    write(repo,"README.md",b"main docs")
    commit(repo,"main")
    git(repo,"-c","user.name=Generated fixture","-c","user.email=generated@example.invalid",
        "merge","--no-ff","docs-side","-m","merge docs")
    head=git(repo,"rev-parse","HEAD").decode().strip()
    with pytest.raises(ValueError,match="nonlinear|merged"):
        a.review(*candidate(historical,tmp_path,head))


def test_wrong_prior_handoff_or_candidate_pin_refused(historical,tmp_path):
    repo=historical[0][0]
    write(repo,"README.md",b"docs")
    head=commit(repo,"docs")
    args=candidate(historical,tmp_path,head)
    with pytest.raises(ValueError):
        a.review(*args[:-1],"0"*64)
    altered=list(args)
    altered[7]="0"*64
    with pytest.raises(ValueError):
        a.review(*altered)


def test_source_or_test_change_in_candidate_refused(historical,tmp_path):
    repo=historical[0][0]
    write(repo,"tests/test_extra.py",b"new test")
    write(repo,"README.md",b"docs")
    head=commit(repo,"not docs only")
    with pytest.raises(ValueError,match="non-document"):
        a.review(*candidate(historical,tmp_path,head))
