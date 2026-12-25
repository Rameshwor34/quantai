"""Deterministic ZIP bytes and strict offline public-source trust boundary."""
import json
import zipfile

import pytest

from quantai.research.public_source_package import (
    DATE,
    MANIFEST,
    canonical,
    sha,
    verify_package,
    write_package,
)

REV = "a" * 40
DATA = "apps/web/public/data/index.json"
RECEIPT = "reports/public_artifact_receipt.json"


def fixture():
    data = b'{"type":"synthetic"}'
    entries = {"index.json": {"bytes": len(data), "sha256": sha(data)}}
    files = {"README.md": b"public source", "pyproject.toml": b"[project]",
             "requirements.lock": b"nothing", DATA: data,
             RECEIPT: canonical({"file_count": 1, "files": entries, "snapshot_sha256": sha(canonical(entries))})}
    return files, {p: 0o100644 for p in files}


def package(path):
    files, modes = fixture()
    write_package(path, REV, files, modes)
    return sha(path.read_bytes())


def test_two_exact_builds_and_independent_pin(tmp_path):
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    assert package(a) == package(b)
    result = verify_package(a, sha(a.read_bytes()))
    assert result["verified"] and result["source_file_count"] == 5
    assert result["public_snapshot"]["file_count"] == 1 and not result["license_file_present"]
    with pytest.raises(ValueError, match="independent"):
        verify_package(a, "0" * 64)


@pytest.mark.parametrize("name", ["../bad", "a/../bad", "/bad", "a\\b", "data/raw.csv", "artifacts/private.json",
                                  "x/CON.txt", "file:stream", "a/trailing.", "keys.env.example.zip", ".git/config"])
def test_unsafe_names_denied_before_write(tmp_path, name):
    files, modes = fixture()
    files[name] = b"bad"
    modes[name] = 0o100644
    with pytest.raises(ValueError, match="archive|source"):
        write_package(tmp_path / "x.zip", REV, files, modes)


def test_casefold_and_file_directory_collisions_denied(tmp_path):
    files, modes = fixture()
    files["readme.md"] = b"case"
    modes["readme.md"] = 0o100644
    with pytest.raises(ValueError, match="duplicate"):
        write_package(tmp_path / "case.zip", REV, files, modes)
    files, modes = fixture()
    files["README.md/child"] = b"collision"
    modes["README.md/child"] = 0o100644
    with pytest.raises(ValueError, match="collision"):
        write_package(tmp_path / "prefix.zip", REV, files, modes)


def test_public_receipt_tamper_refused(tmp_path):
    files, modes = fixture()
    files[DATA] = b"tampered"
    with pytest.raises(ValueError, match="snapshot"):
        write_package(tmp_path / "bad.zip", REV, files, modes)


@pytest.mark.parametrize("prefix,suffix", [(b"junk", b""), (b"", b"junk")])
def test_zip_prefix_suffix_not_admitted_even_with_new_pin(tmp_path, prefix, suffix):
    p = tmp_path / "x.zip"
    package(p)
    p.write_bytes(prefix + p.read_bytes() + suffix)
    with pytest.raises(ValueError, match="prefix or suffix"):
        verify_package(p, sha(p.read_bytes()))


def rewrite_member(path, replacement, target=MANIFEST):
    with zipfile.ZipFile(path) as z:
        old = [(i.filename, z.read(i), i.external_attr >> 16) for i in z.infolist()]
    p = path.with_name("repacked.zip")
    with zipfile.ZipFile(p, "x", compression=zipfile.ZIP_STORED) as z:
        for name, data, mode in old:
            i = zipfile.ZipInfo(name, DATE)
            i.create_system = 3
            i.external_attr = mode << 16
            z.writestr(i, replacement if name == target else data)
    return p


def test_resealed_manifest_change_refused(tmp_path):
    p = tmp_path / "a.zip"
    package(p)
    with zipfile.ZipFile(p) as z:
        manifest = json.loads(z.read(MANIFEST))
    manifest.pop("content_sha256")
    manifest["source_file_count"] += 1
    wire = canonical(manifest | {"content_sha256": sha(canonical(manifest))}) + b"\n"
    bad = rewrite_member(p, wire)
    with pytest.raises(ValueError, match="manifest differs"):
        verify_package(bad, sha(bad.read_bytes()))


def test_repacked_source_change_refused(tmp_path):
    p = tmp_path / "a.zip"
    package(p)
    bad = rewrite_member(p, b"altered source", "README.md")
    with pytest.raises(ValueError, match="manifest differs"):
        verify_package(bad, sha(bad.read_bytes()))


def test_uncompressed_only_and_extra_member_refused(tmp_path):
    p = tmp_path / "a.zip"
    package(p)
    with zipfile.ZipFile(p, "a", compression=zipfile.ZIP_DEFLATED) as z:
        info = zipfile.ZipInfo("new.md", DATE)
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, b"new" * 20)
    with pytest.raises(ValueError, match="metadata"):
        verify_package(p, sha(p.read_bytes()))
