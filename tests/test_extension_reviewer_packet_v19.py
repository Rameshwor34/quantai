"""Exact reviewer packet reproduction and hostile ZIP/documentary tampering."""
import io
import json
import warnings
import zipfile
from pathlib import Path

import pytest

from quantai.research.reviewer_packet import (
    MANIFEST,
    build_packet,
    encode,
    sha,
    verify_packet,
    verify_packet_file,
)

ROOT=Path(__file__).resolve().parents[1]
REV="5bc6aad0c30eabfcf41c934a78f47fdb72b794a7"
EXPECTED="44e662fce8138f8a87d41b251e3091f73fd235e4bebd67a4f06b7cf9a0c17d58"


@pytest.fixture(scope="module")
def packet():
    return build_packet(ROOT,REV)


def unpack(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {i.filename:z.read(i) for i in z.infolist()}


def pack(files,duplicate=None):
    out=io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
            for n,b in [*sorted(files.items()),*([(duplicate,files[duplicate])] if duplicate else [])]:
                i=zipfile.ZipInfo(n,(1980,1,1,0,0,0))
                i.create_system=3
                i.external_attr=0o100644<<16
                z.writestr(i,b)
    return out.getvalue()


def test_actual_packet_exact_replay_and_offline_verification(packet,tmp_path):
    assert sha(packet)==EXPECTED and packet==build_packet(ROOT,REV)
    report=verify_packet(packet,expected_sha256=EXPECTED)
    assert report["claims"]==21 and report["files"]==24 and report["registered_pairs"]==30
    assert report["dependency_components"]==236
    p=tmp_path/"review.zip"
    p.write_bytes(packet)
    assert verify_packet_file(p,expected_sha256=EXPECTED)==report
    assert "not raw measurement verification" in report["scope"]


@pytest.mark.parametrize("unexpected",["data/private.csv","../escape.txt","pinned-source/reports/raw_scores.json"])
def test_unexpected_or_traversal_member_refused(packet,unexpected):
    files=unpack(packet)
    files[unexpected]=b"fake"
    blob=pack(files)
    with pytest.raises(ValueError,match="unexpected or duplicate"):
        verify_packet(blob,expected_sha256=sha(blob))


def test_duplicate_member_refused(packet):
    blob=pack(unpack(packet),duplicate=MANIFEST)
    with pytest.raises(ValueError,match="unexpected or duplicate"):
        verify_packet(blob,expected_sha256=sha(blob))


def reseal(files,path):
    manifest=json.loads(files[MANIFEST])
    manifest["files"][path]={"bytes":len(files[path]),"sha256":sha(files[path])}
    files[MANIFEST]=encode(manifest)
    return pack(files)


def test_resealed_pinned_source_mutation_refused(packet):
    files=unpack(packet)
    path="pinned-source/reports/extension_280_milestones.md"
    files[path]+=b"\nunauthorized mutation\n"
    blob=reseal(files,path)
    with pytest.raises(ValueError,match="claim-source blob digest"):
        verify_packet(blob,expected_sha256=sha(blob))


def test_resealed_dependency_source_mutation_refused(packet):
    files=unpack(packet)
    path="dependency-source/requirements.lock"
    files[path]+=b"\nunauthorized mutation\n"
    blob=reseal(files,path)
    with pytest.raises(ValueError,match="dependency-source byte hash"):
        verify_packet(blob,expected_sha256=sha(blob))


def test_external_pin_and_manifest_verified(packet):
    with pytest.raises(ValueError,match="pinned packet"):
        verify_packet(packet,expected_sha256="0"*64)
    files=unpack(packet)
    m=json.loads(files[MANIFEST])
    m["claim_count"]=999
    files[MANIFEST]=encode(m)
    blob=pack(files)
    with pytest.raises(ValueError,match="manifest metadata"):
        verify_packet(blob,expected_sha256=sha(blob))
