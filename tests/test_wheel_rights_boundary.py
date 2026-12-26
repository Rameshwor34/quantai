"""Generated wheel metadata/source binding tests; no real rights claims."""
import base64
import csv
import hashlib
import io
import json
import zipfile

import pytest
from test_release_test_handoff import chain as make_chain
from test_release_test_handoff import commit, write

from quantai.research import package_witness as pw
from quantai.research import wheel_rights_boundary as b
from quantai.research.release_preflight import _batch_blobs, _git, inspect_tree
from quantai.research.validation_change_control import digest

META=b"Metadata-Version: 2.4\nName: quantai\nVersion: 0.1.0\nRequires-Python: >=3.12\nLicense: MIT\n"
PROJECT={"name":"quantai","version":"0.1.0","requires-python":">=3.12","license":{"text":"MIT"}}
PREFIX="quantai-0.1.0.dist-info/"


def archive(meta=META,extras=None):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        z.writestr(PREFIX+"METADATA",meta)
        for k,v in (extras or {}).items():
            z.writestr(PREFIX+k,v)
    return out.getvalue()


def test_missing_root_is_not_grant():
    result=b._metadata(archive(),PROJECT,{"root_file_commitments":{}})
    assert result["source_declaration_consistency"]=="exact_legacy_text_label_match"
    assert result["license_field_status"]=="legacy_license_label_only"
    assert result["packaged_notice_commitments"]=={}
    assert result["recognized_label"]["recognized_labels"]==["MIT"]


def test_notice_exact_bytes_and_unknown_pointer():
    root={"LICENSE":{"sha256":digest(b"generated root material"),"bytes":23},
          "NOTICE":{"sha256":digest(b"notice"),"bytes":6}}
    result=b._metadata(archive(META+b"License-File: LICENSE\nLicense-File: private/path.txt\n",
                        {"licenses/LICENSE":b"changed","licenses/NOTICE":b"notice","COPYING":b"generated"}),PROJECT,
                        {"root_file_commitments":root})
    assert result["root_license_notice_exact_matches"]==["NOTICE"]
    assert result["root_license_notice_byte_mismatches"]==["LICENSE"]
    assert result["packaged_files_without_root_match"]==["COPYING"]
    assert result["unresolved_license_file_header_count"]==1
    assert b"private/path.txt" not in b.canonical(result)


@pytest.mark.parametrize("meta,extras",[
    (META+b"License: GPL-3.0-only\n",{}),
    (META+b"Name: duplicate\n",{}),
    (META+b"License-File: LICENSE\nLicense-File: LICENSE\n",{}),
    (META,{"LICENSE":b"a","licenses/LICENSE":b"b"}),
])
def test_ambiguous_headers_or_notice_refused(meta,extras):
    with pytest.raises(ValueError):
        b._metadata(archive(meta,extras),PROJECT,{"root_file_commitments":{}})


def test_mismatched_source_label_is_review_only():
    result=b._metadata(archive(META.replace(b"MIT",b"UNKNOWN_PRIVATE_LABEL")),PROJECT,{"root_file_commitments":{}})
    assert result["source_declaration_consistency"]=="license_metadata_declaration_mismatch_review"
    assert b"UNKNOWN_PRIVATE_LABEL" not in b.canonical(result)


def test_exact_generated_wheel_and_candidate(tmp_path):
    repo,*_=make_chain.__wrapped__(tmp_path)
    write(repo,"pyproject.toml",b'[project]\nname="quantai"\nversion="0.1.0"\nrequires-python=">=3.12"\nlicense={text="MIT"}\n')
    write(repo,"apps/web/package.json",b'{"name":"quantai-web","private":true}')
    write(repo,"src/quantai/__init__.py",b"# generated fixture\n")
    revision=commit(repo,"generated wheel source")
    tree=inspect_tree(repo,revision)
    blobs=_batch_blobs(repo,{k:v for k,v in tree.items() if k.startswith("src/quantai/") and k.endswith(".py")})
    files={k.removeprefix("src/"):v for k,v in blobs.items()}
    files[PREFIX+"METADATA"]=META
    files[PREFIX+"WHEEL"]=b"Wheel-Version: 1.0\n"
    record=io.StringIO()
    csv.writer(record).writerows([(k,"sha256="+base64.urlsafe_b64encode(hashlib.sha256(v).digest()).decode().rstrip("="),
                                 str(len(v))) for k,v in files.items()]+[(PREFIX+"RECORD","","")])
    wheel=tmp_path/"generated.whl"
    with zipfile.ZipFile(wheel,"w") as z:
        for k,v in files.items():
            z.writestr(k,v)
        z.writestr(PREFIX+"RECORD",record.getvalue())
    epoch=int(_git(repo,"show","-s","--format=%ct",revision))
    native={"schema":"quantai-local-package-witness-v2","revision":revision,"wheel":pw.verify_wheel(wheel),
            "source_module_parity":pw.verify_wheel_source(repo,tree,wheel),"source_date_epoch":epoch,
            "tracked_source_files":len(tree),"source_archive_sha256":digest(pw.canonical_source_archive(repo,tree,epoch)),
            "dependency_lock_sha256":digest(_git(repo,"show",f"{revision}:requirements.lock"))}
    receipt=tmp_path/"generated-package-receipt.json"
    receipt.write_bytes(b.canonical(native))
    write(repo,"LICENSE",b"generated placeholder not a legal grant")
    candidate=commit(repo,"generated candidate only")
    args=(repo,revision,wheel,digest(wheel.read_bytes()),receipt,digest(receipt.read_bytes()))
    result=b.review(*args,candidate_revision=candidate)
    doc=json.loads(result)
    assert doc["historical_source"]["root_license_filename_status"]=="missing_root_license_file"
    assert doc["separate_source_only_candidate"]["root_license_filename_status"]=="present_unreviewed"
    assert doc["separate_source_only_candidate"]["candidate_wheel_status"]=="not_supplied_not_verified"
    assert not any(doc["assertions"].values())
    assert result==b.review(*args,candidate_revision=candidate)
    dest=tmp_path/"boundary.json"
    b.persist(dest,result)
    assert b.verify(*args,dest,digest(result),candidate_revision=candidate)["verified"]
    with pytest.raises((OSError,ValueError)):
        b.persist(dest,result)
    with pytest.raises(ValueError):
        b.review(repo,revision,wheel,"f"*64,receipt,args[-1])
