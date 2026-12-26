"""Narrow kit byte identity, source parity and hostile extraction boundaries."""
from __future__ import annotations

import io
import shutil
import subprocess
import warnings
import zipfile
from pathlib import Path

import pytest

from quantai.research import buyer_evaluation_kit as kit
from quantai.research import design_partner_acceptance as native

ROOT = Path(__file__).resolve().parents[1]
REV = "1"*40


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    root=tmp_path_factory.mktemp("kit-git")
    for name in kit.SOURCE_ALLOWLIST:
        out=root/name
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,out)
    (root/"data").mkdir()
    (root/"data"/"restricted.txt").write_bytes(b"never-package")
    subprocess.run(["git","init","-q"],cwd=root,check=True)
    subprocess.run(["git","config","core.autocrlf","false"],cwd=root,check=True)
    subprocess.run(["git","add","."],cwd=root,check=True)
    subprocess.run(["git","-c","user.name=Kit test","-c","user.email=test@example.invalid","-c",
                    "commit.gpgsign=false","commit","-qm","test fixture"],cwd=root,check=True)
    rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root).decode().strip()
    return root,rev


@pytest.fixture(scope="module")
def archive(tmp_path_factory,repo):
    tmp_path=tmp_path_factory.mktemp("kit-archive")
    root,rev=repo
    out=tmp_path/"kit.zip"
    receipt=kit.build(root,rev,out)
    return out,receipt["sha256"],root,rev


def test_two_builds_exact_committed_blobs_and_no_historical_source(tmp_path, repo):
    root,rev=repo
    a,b=tmp_path/"a.zip",tmp_path/"b.zip"
    first,second=kit.build(root,rev,a),kit.build(root,rev,b)
    assert a.read_bytes()==b.read_bytes()
    assert first==second and first["source_file_count"]==37
    assert not first["source_commit_provenance_verified"]
    manifest,files=kit._read(a,first["sha256"])
    assert files==kit.git_sources(root,rev)
    assert not manifest["commercial_clearance"] and not manifest["license_assigned"]
    assert manifest["expected_generated_completion_sha256"] == "eee51d3de0b02fa79cf5e7d9b11fab511637a6a2e1ce2ce985523caf45f37dec"
    assert not manifest["historical_market_data_included"] and not manifest["customer_data_included"]
    assert b"never-package" not in a.read_bytes()
    assert set(files)==kit.SOURCE_ALLOWLIST
    assert kit.verify(a,first["sha256"])["verified"]
    with pytest.raises(FileExistsError):
        kit.build(root,rev,a)


@pytest.fixture(scope="module")
def extracted_original(tmp_path_factory,archive):
    tmp_path=tmp_path_factory.mktemp("kit-extracted")
    path,pin,root,rev=archive
    out=tmp_path/"out"
    result=kit.rehearse(path,pin,root,rev,out)
    return path,pin,root,rev,out,result


@pytest.fixture
def extracted(tmp_path,extracted_original):
    path,pin,root,rev,original,result=extracted_original
    out=tmp_path/"out"
    shutil.copytree(original,out)
    return path,pin,root,rev,out,result


def test_actual_extraction_and_independent_verification(extracted):
    path,pin,root,rev,out,result=extracted
    assert result["source_commit_provenance_verified"] and result["repeat_byte_identical"]
    assert result["stdlib_isolated_run_and_verify_count"]==4 and result["actual_orders"]==0
    assert result["repeat_files"]==7
    # Independent current-runtime native source recomposition, not a Windows libm hash.
    native_files, native_completion = native.compose()
    assert result["generated_completion_sha256"] == native._sha(native_completion)
    assert (out/"artifacts/demo-a"/native.COMPLETE).read_bytes() == native_completion
    assert all((out/"artifacts/demo-b"/name).read_bytes() == blob for name,blob in native_files.items())
    assert kit.verify_rehearsal(path,pin,root,rev,out,result["rehearsal_sha256"])["verified"]
    assert not (out/".git").exists()
    assert not list(out.rglob("__pycache__"))
    with pytest.raises(FileExistsError):
        kit.rehearse(path,pin,root,rev,out)


@pytest.mark.parametrize("mutation",["extra","missing","code","receipt","subdir","marker","resealed"])
def test_extraction_tamper_fails(extracted,mutation):
    path,pin,root,rev,out,result=extracted
    marker=out/kit.REHEARSAL
    expected=result["rehearsal_sha256"]
    if mutation=="extra":
        (out/"extra.txt").write_bytes(b"x")
    elif mutation=="missing":
        (out/kit.NOTICE).unlink()
    elif mutation=="code":
        (out/"src/quantai/__init__.py").write_bytes(b"x")
    elif mutation=="receipt":
        (out/"artifacts/demo-b/stress-review.html").write_bytes(b"x")
    elif mutation=="subdir":
        (out/"empty").mkdir()
    else:
        marker.write_bytes(b"{}")
        if mutation=="resealed":
            expected=kit.sha(b"{}")
    with pytest.raises((ValueError,OSError)):
        kit.verify_rehearsal(path,pin,root,rev,out,expected)


@pytest.mark.parametrize("mutation",["prefix","suffix","extra","missing","duplicate","traversal","metadata","manifest",
                                    "compression","case","notice"])
def test_hostile_zip_rejected_even_with_resealed_outer_pin(tmp_path, mutation):
    files={name:b"synthetic text\n" for name in kit.SOURCE_ALLOWLIST}
    raw=kit.archive_bytes(REV,files)
    if mutation=="prefix":
        modified=b"x"+raw
    elif mutation=="suffix":
        modified=raw+b"x"
    else:
        with zipfile.ZipFile(io.BytesIO(raw)) as original:
            members=[(m,original.read(m)) for m in original.infolist()]
        stream=io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(stream,"w") as z:
                for member,blob in members:
                    if mutation=="missing" and member.filename==kit.NOTICE:
                        continue
                    if mutation=="metadata" and member.filename==kit.NOTICE:
                        member.date_time=(2000,1,1,0,0,0)
                    if mutation=="manifest" and member.filename==kit.MANIFEST:
                        blob=b"{}"
                    if mutation=="notice" and member.filename==kit.NOTICE:
                        blob=b"commercial license assigned"
                    if mutation=="compression" and member.filename==kit.NOTICE:
                        member.compress_type=zipfile.ZIP_DEFLATED
                    if mutation=="case" and member.filename==kit.NOTICE:
                        member.filename=member.filename.lower()
                    z.writestr(member,blob)
                if mutation in {"extra","duplicate","traversal"}:
                    z.writestr({"extra":"data.csv","duplicate":kit.NOTICE,"traversal":"../escape"}[mutation],b"x")
        modified=stream.getvalue()
    out=tmp_path/"hostile.zip"
    out.write_bytes(modified)
    with pytest.raises((ValueError,zipfile.BadZipFile)):
        kit.verify(out,kit.sha(modified))


def test_wrong_archive_pin(archive):
    path,_,_,_=archive
    with pytest.raises(ValueError):
        kit.verify(path,"0"*64)


def test_resealed_changed_code_is_not_trusted_git_provenance(archive,tmp_path,monkeypatch):
    path,pin,root,rev=archive
    _,files=kit._read(path,pin)
    files["src/quantai/__init__.py"]=b'raise RuntimeError("must never execute")\n'
    candidate=tmp_path/"candidate.zip"
    raw=kit.archive_bytes(rev,files)
    candidate.write_bytes(raw)
    assert kit.verify(candidate,kit.sha(raw))["source_commit_provenance_verified"] is False
    out=tmp_path/"danger"
    def forbidden(*args):
        pytest.fail("untrusted archive executed")
    monkeypatch.setattr(kit,"_demo_run",forbidden)
    with pytest.raises(ValueError,match="trusted local commit"):
        kit.rehearse(candidate,kit.sha(raw),root,rev,out)
    assert not out.exists()


def test_partial_rehearsal_no_marker(archive,tmp_path,monkeypatch):
    path,pin,root,rev=archive
    out=tmp_path/"partial"
    def fail(*args):
        raise OSError("injected rehearsal failure")
    monkeypatch.setattr(kit,"_demo_run",fail)
    with pytest.raises(OSError):
        kit.rehearse(path,pin,root,rev,out)
    assert (out/kit.MANIFEST).exists()
    assert not (out/kit.REHEARSAL).exists()
    with pytest.raises(OSError):
        kit.verify_rehearsal(path,pin,root,rev,out,"0"*64)
    with pytest.raises(FileExistsError):
        kit.rehearse(path,pin,root,rev,out)


@pytest.mark.parametrize("change",["missing","extra","oversize","empty"])
def test_package_fixed_allowlist(change):
    f={name:b"x" for name in kit.SOURCE_ALLOWLIST}
    first=next(iter(f))
    if change=="missing":
        del f[first]
    elif change=="extra":
        f["data/source.json"]=b"x"
    elif change=="oversize":
        f[first]=b"x"*(kit.MAX_FILE+1)
    else:
        f[first]=b""
    with pytest.raises(ValueError):
        kit.archive_bytes(REV,f)


def test_root_rights_change_blocks_new_package(tmp_path,repo):
    root,rev=repo
    other=tmp_path/"repo"
    subprocess.run(["git","clone","-q",str(root),str(other)],check=True)
    (other/"LICENSE").write_text("test only",encoding="utf-8")
    subprocess.run(["git","add","LICENSE"],cwd=other,check=True)
    subprocess.run(["git","-c","user.name=Kit test","-c","user.email=test@example.invalid","-c",
                    "commit.gpgsign=false","commit","-qm","rights changed"],cwd=other,check=True)
    new=subprocess.check_output(["git","rev-parse","HEAD"],cwd=other).decode().strip()
    assert new!=rev
    with pytest.raises(ValueError,match="rights"):
        kit.git_sources(other,new)



def test_hand_oracle_rejects_wrong_exact_endpoint(extracted):
    import json

    _,_,_,_,out,_=extracted
    base=out/"artifacts/demo-a"
    outputs={name:(base/name).read_bytes() for name in kit.DEMO_NAMES}
    kit._hand_oracle(outputs)
    n=json.loads(outputs["nav-receipt.json"])
    n["normalization"]["exact_endpoint_total_returns"]["strategy"]="0"
    outputs["nav-receipt.json"]=kit.canonical(n)+b"\n"
    with pytest.raises(ValueError,match="oracle"):
        kit._hand_oracle(outputs)


def test_equal_tampered_repeats_do_not_replace_independent_reference(extracted):
    path,pin,root,rev,out,result=extracted
    for leg in ("demo-a","demo-b"):
        (out/"artifacts"/leg/"nav-receipt.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        kit.verify_rehearsal(path,pin,root,rev,out,result["rehearsal_sha256"])
