import io
import json
import zipfile
from pathlib import Path

import pytest

from quantai.research import current_return_trial_bundle as c

REV="a"*40


@pytest.fixture
def generated(tmp_path,monkeypatch):
    allowed=frozenset({"src/quantai/__init__.py","reports/synthetic-guide.md"})
    monkeypatch.setattr(c,"ALLOW",allowed)
    files={"src/quantai/__init__.py":b"# synthetic module\n","reports/synthetic-guide.md":b"# synthetic guide\n",
           c.START:c.START_BYTES,c.README:c.README_BYTES}
    monkeypatch.setattr(c,"payload",lambda repo,rev:files)
    return tmp_path,files


def test_deterministic_archive_and_exact_extract(generated):
    root,files=generated
    a,b=root/"a.zip",root/"b.zip"
    first=c.build(root,REV,a)
    assert c.build(root,REV,b)==first
    assert a.read_bytes()==b.read_bytes()
    assert c.verify(root,REV,a,first["archive_sha256"])["verified"]
    out=root/"extracted"
    assert c.extract(root,REV,a,first["archive_sha256"],out)["verified"]
    with zipfile.ZipFile(a) as z:
        assert set(z.namelist())==set(files)|{c.MANIFEST}
        doc=json.loads(z.read(c.MANIFEST))
        assert not any(doc["authorization"].values())
        assert doc["scope"]=="generated_only_stdlib_trial"
    assert (out/c.START).read_bytes()==c.START_BYTES
    with pytest.raises(FileExistsError):
        c.build(root,REV,a)
    with pytest.raises(FileExistsError):
        c.extract(root,REV,a,first["archive_sha256"],out)


def test_wrong_pin_and_resealed_noncanonical_archive_refusal(generated):
    root,_=generated
    a=root/"a.zip"
    first=c.build(root,REV,a)
    with pytest.raises(ValueError):
        c.verify(root,REV,a,"0"*64)
    changed=a.read_bytes()+b"x"
    bad=root/"bad.zip"
    bad.write_bytes(changed)
    dest=root/"never"
    with pytest.raises(ValueError):
        c.extract(root,REV,bad,c.sha(changed),dest)
    assert not dest.exists()
    assert c.verify(root,REV,a,first["archive_sha256"])["verified"]


@pytest.mark.parametrize("mutation",["extra","missing","launcher","credential","wrong_revision"])
def test_invalid_payload_refused(generated,mutation):
    _,files=generated
    files=dict(files)
    rev=REV
    if mutation=="extra":
        files["raw/customer.csv"]=b"fake"
    elif mutation=="missing":
        del files["src/quantai/__init__.py"]
    elif mutation=="launcher":
        files[c.START]+=b"changed"
    elif mutation=="credential":
        files["src/quantai/__init__.py"]=b"-----BEGIN PRIVATE KEY-----"
    else:
        rev="main"
    with pytest.raises(ValueError):
        c.archive_bytes(rev,files)


def test_manifest_runtime_checks_extra_and_tamper(generated):
    root,files=generated
    archive=c.archive_bytes(REV,files)
    extraction=root/"extract"
    extraction.mkdir()
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for n in z.namelist():
            path=extraction/n
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(z.read(n))
    namespace={"__file__":str(extraction/c.START),"__name__":"test_launcher"}
    exec(compile(c.START_BYTES,"<fixed launcher>","exec"),namespace)
    assert namespace["manifest_check"]()==c.sha((extraction/c.MANIFEST).read_bytes())
    (extraction/"unexpected.txt").write_bytes(b"extra")
    with pytest.raises(ValueError):
        namespace["manifest_check"]()
    (extraction/"unexpected.txt").unlink()
    (extraction/"src/quantai/__init__.py").write_bytes(b"changed")
    with pytest.raises(ValueError):
        namespace["manifest_check"]()
    with pytest.raises(PermissionError):
        namespace["deny_network"]("socket.__new__",())
    with pytest.raises(PermissionError):
        namespace["deny_network"]("subprocess.Popen",())


def test_manifest_noncanonical_refused(generated):
    root,files=generated
    archive=c.archive_bytes(REV,files)
    extraction=root/"extract"
    extraction.mkdir()
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for n in z.namelist():
            p=extraction/n
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(z.read(n))
    m=extraction/c.MANIFEST
    m.write_bytes(m.read_bytes()+b"\n")
    ns={"__file__":str(extraction/c.START),"__name__":"test_launcher"}
    exec(compile(c.START_BYTES,"<fixed launcher>","exec"),ns)
    with pytest.raises(ValueError):
        ns["manifest_check"]()


def test_source_path_scope_fixed():
    # Validate the real allowlist exactly, excluding raw data and all installed dependencies.
    assert len(c.ALLOW)==42
    assert all(n.startswith(("src/quantai/","reports/")) for n in c.ALLOW)
    assert not any(Path(n).suffix in (".csv",".zip",".whl",".pt",".npy") for n in c.ALLOW)
    assert "src/quantai/research/generated_evaluator_challenges.py" in c.ALLOW
    assert "src/quantai/research/openstatz_comparison.py" not in c.ALLOW
