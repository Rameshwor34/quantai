"""Adversarial native ECB archive admission and bounded-path regressions."""
from __future__ import annotations

import hashlib
import io
import json
import stat
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantai.data import ecb_reference_fx as e

CAPTURE=datetime(2024,1,10,tzinfo=UTC)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixture(tmp_path, *, nul=False):
    raw=(",".join(e.HEADER)+"\n"+",".join(["2024-01-09",*("1" if k=="USD" else "N/A" for k in e.CURRENCIES),""])+"\n").encode()
    buf=io.BytesIO()
    name=e.MEMBER+"!extra" if nul else e.MEMBER
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr(name,raw)
    archive=buf.getvalue()
    if nul:
        assert archive.count(name.encode())==2
        archive=archive.replace(name.encode(),name.replace("!","\0").encode())
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        member=z.infolist()[0]
        assert member.filename==e.MEMBER
        if nul:
            assert member.orig_filename!=member.filename
    item={"source":e.SOURCE,"bytes":len(archive),"sha256":digest(archive),"retrieved_utc":CAPTURE.isoformat(),
          "members":[{"name":e.MEMBER,"bytes":member.file_size,"compressed":member.compress_size}]}
    receipt=json.dumps(item).encode()
    a,b=tmp_path/"archive.zip",tmp_path/"receipt.json"
    a.write_bytes(archive)
    b.write_bytes(receipt)
    return a,b,digest(archive),digest(receipt)


def test_nul_ambiguous_member_rejected(tmp_path):
    with pytest.raises(ValueError,match="ZIP member"):
        e.load_archive(*fixture(tmp_path,nul=True))


def test_regular_exact_valid(tmp_path):
    a=e.load_archive(*fixture(tmp_path))
    assert len(a.rows)==1
    assert a.rows[0].rates["USD"]==1


@pytest.mark.parametrize("which",[0,1])
def test_parent_traversal_path_alias_rejected(tmp_path,which):
    paths=list(fixture(tmp_path))
    sibling=tmp_path/"child"
    sibling.mkdir()
    paths[which]=sibling/".."/paths[which].name
    with pytest.raises(ValueError,match="local path"):
        e.load_archive(*paths)


@pytest.mark.parametrize("which",[0,1])
@pytest.mark.parametrize("kind",["symlink","reparse"])
def test_ancestor_alias_metadata_rejected(tmp_path,monkeypatch,which,kind):
    actual=tmp_path/"actual"
    actual.mkdir()
    paths=list(fixture(actual))
    selected=actual.absolute()
    native_lstat=Path.lstat

    def simulated_lstat(path):
        # No OS privilege required. Inject only the selected ancestor's
        # link metadata; real junction behavior is separately witnessed.
        if path.absolute()==selected:
            mode=stat.S_IFLNK if kind=="symlink" else stat.S_IFDIR
            return SimpleNamespace(st_mode=mode,st_file_attributes=0x400 if kind=="reparse" else 0)
        return native_lstat(path)

    # Verify both read entry positions independently: for receipt tests,
    # archive comes from a different real directory and passes first.
    other=tmp_path/"other"
    other.mkdir()
    other_paths=fixture(other)
    paths[1-which]=other_paths[1-which]
    paths[3-which]=other_paths[3-which]
    # Generated ZIP timestamps/receipt pins can vary by seconds. Use the
    # selected pair's actual identical bytes to preserve pin/receipt identity.
    paths[1-which].write_bytes((actual/paths[1-which].name).read_bytes())
    paths[3-which]=digest(paths[1-which].read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(Path,"lstat",simulated_lstat)
        with pytest.raises(ValueError,match="symbolic/reparse"):
            e.load_archive(*paths)


def test_member_mode_nonregular(tmp_path):
    a,b,_,_=fixture(tmp_path)
    with zipfile.ZipFile(a) as z:
        raw=z.read(e.MEMBER)
    buf=io.BytesIO()
    info=zipfile.ZipInfo(e.MEMBER)
    info.create_system=3
    info.external_attr=0o010644<<16
    with zipfile.ZipFile(buf,"w") as z:
        z.writestr(info,raw)
    payload=buf.getvalue()
    a.write_bytes(payload)
    item=json.loads(b.read_bytes())
    item["sha256"]=digest(payload)
    item["bytes"]=len(payload)
    item["members"][0]["compressed"]=len(raw)
    receipt=json.dumps(item).encode()
    b.write_bytes(receipt)
    with pytest.raises(ValueError,match="ZIP member"):
        e.load_archive(a,b,digest(payload),digest(receipt))


@pytest.mark.parametrize("payload,cap",[(b"",1),(b"ab",1)])
def test_byte_bound(tmp_path,payload,cap):
    p=tmp_path/"file"
    p.write_bytes(payload)
    with pytest.raises(ValueError,match="bound"):
        e._read_pinned(p,digest(payload),cap)


def test_digest_mismatch(tmp_path):
    p=tmp_path/"file"
    p.write_bytes(b"a")
    with pytest.raises(ValueError,match="SHA-256 mismatch"):
        e._read_pinned(p,digest(b"b"),1)
