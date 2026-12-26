"""Current rights indicators do not trust legacy prefix or blank license files."""
import json
import zipfile

import pytest
from test_extension_public_source_package_v25 import REV, fixture
from test_extension_release_v6 import commit, put
from test_extension_release_v6 import tree as make_tree

from quantai.research.public_source_package import (
    MANIFEST,
    _open_verified,
    sha,
    verify_package,
    write_package,
)
from quantai.research.release_preflight import release_preflight
from quantai.research.root_license_indicator import MAX_ROOT_TEXT, review_root_license


@pytest.mark.parametrize(("name","raw","legacy","current","status"),[
    ("LICENSED_FEATURES.md",b"not license text",True,False,"no_conventional_root_license_candidate"),
    ("LICENSE-README.md",b"not license text",True,False,"no_conventional_root_license_candidate"),
    ("docs/LICENSE",b"nested notice",False,False,"no_conventional_root_license_candidate"),
    ("LICENSE",b"",True,False,"conventional_root_candidates_without_admitted_nonblank_text"),
    ("LICENSE.txt",b" \n\t",True,False,"conventional_root_candidates_without_admitted_nonblank_text"),
    ("COPYING",b"\x00binary",True,False,"conventional_root_candidates_without_admitted_nonblank_text"),
    ("licence.md",b"unreviewed placeholder",False,True,"conventional_root_text_candidates_present_unreviewed"),
    ("LICENSE.md",b"unreviewed placeholder",True,True,"conventional_root_text_candidates_present_unreviewed"),
])
def test_archive_legacy_prefix_preserved_but_current_indicator_correct(tmp_path,name,raw,legacy,current,status):
    files,modes=fixture()
    files[name]=raw
    modes[name]=0o100644
    path=tmp_path/"source.zip"
    manifest=write_package(path,REV,files,modes)
    # The historical archive v1 field and content checksum stay unchanged.
    assert manifest["license_file_present"] is legacy
    pin=sha(path.read_bytes())
    restored,_=_open_verified(path,pin)
    assert restored==manifest
    with zipfile.ZipFile(path) as z:
        assert json.loads(z.read(MANIFEST))==manifest
    observed=verify_package(path,pin)
    assert observed["legacy_manifest_license_prefix_indicator"] is legacy
    assert observed["license_file_present"] is current
    assert observed["root_license_indicator"]["root_license_filename_status"]==status
    assert not any(observed["root_license_indicator"]["authorization"].values())
    assert not observed["commercial_distribution_authorized"]
    assert b"unreviewed placeholder" not in json.dumps(observed).encode()


def test_oversize_candidate_not_read_and_lookalike_not_read():
    rows={"LICENSE":{"bytes":MAX_ROOT_TEXT+1},"LICENSED_FEATURES.md":{"bytes":4}}
    def refuse(name):
        raise AssertionError(name)
    result=review_root_license(rows,refuse)
    assert result["candidate_files"]["LICENSE"]["content_status"]=="oversized_not_read"
    assert result["nonconventional_root_lookalike_filenames"]==["LICENSED_FEATURES.md"]
    assert not result["root_text_candidate_present"]


@pytest.mark.parametrize(("name","raw","present"),[
    ("LICENSED_FEATURES.md",b"generated",False),
    ("LICENSE.txt",b" \n",False),
    ("licence.md",b"generated unreviewed",True),
])
def test_repository_preflight_same_status_and_always_warns(tmp_path,name,raw,present):
    repo,_=make_tree.__wrapped__(tmp_path)
    put(repo,name,raw)
    rev=commit(repo)
    result=release_preflight(repo,rev)
    assert result["license_file_present"] is present
    assert not result["commercial_distribution_authorized"] and not result["legal_clearance"]
    assert any("does not verify ownership" in x for x in result["release_warnings"])
    assert any("Data-source and derived-material rights" in x for x in result["release_warnings"])
    # A working-tree modification cannot make a frozen source review green.
    put(repo,name,b"changed checkout")
    assert result==release_preflight(repo,rev)
