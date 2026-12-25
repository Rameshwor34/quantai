"""No-overwrite verified extraction and independent post-extraction integrity."""

import pytest

from quantai.research.public_source_extraction import MARKER, extract_verified, verify_extracted
from quantai.research.public_source_package import MANIFEST, canonical, sha, write_package

REV = "a" * 40


def source(tmp_path):
    raw = b'{"synthetic":true}'
    entries = {"index.json": {"bytes": len(raw), "sha256": sha(raw)}}
    files = {"README.md": b"read me", "pyproject.toml": b"[project]", "requirements.lock": b"",
             "scripts/demo.py": b"print('hello')", "apps/web/public/data/index.json": raw,
             "reports/public_artifact_receipt.json": canonical({"files": entries, "file_count": 1,
                                                                "snapshot_sha256": sha(canonical(entries))})}
    p = tmp_path / "source.zip"
    modes = {n: 0o100755 if n == "scripts/demo.py" else 0o100644 for n in files}
    m = write_package(p, REV, files, modes)
    return p, sha(p.read_bytes()), m["source_inventory_sha256"]


def test_fresh_extraction_verified_and_no_git(tmp_path):
    z, pin, inventory = source(tmp_path)
    dest = tmp_path / "new folder"
    r = extract_verified(z, pin, dest)
    assert r["complete"] and r["source_inventory_sha256"] == inventory
    assert (dest / MANIFEST).is_file() and (dest / MARKER).is_file()
    assert not (dest / ".git").exists()
    assert verify_extracted(dest, expected_inventory_sha256=inventory, expected_archive_sha256=pin) == r


def test_invalid_archive_before_touching_destination(tmp_path):
    z, _, _ = source(tmp_path)
    dest = tmp_path / "new"
    with pytest.raises(ValueError, match="independent"):
        extract_verified(z, "0" * 64, dest)
    assert not dest.exists()


def test_no_overwrite_even_existing_empty_folder(tmp_path):
    z, pin, _ = source(tmp_path)
    dest = tmp_path / "new"
    dest.mkdir()
    with pytest.raises(ValueError, match="already exists"):
        extract_verified(z, pin, dest)
    assert not list(dest.iterdir())
    (dest / "keep").write_bytes(b"keep")
    with pytest.raises(ValueError, match="already exists"):
        extract_verified(z, pin, dest)
    assert list(dest.iterdir()) == [dest / "keep"] and (dest / "keep").read_bytes() == b"keep"


@pytest.mark.parametrize("change,match", [
    ("same-size", "digest"), ("size", "size"), ("unexpected", "unexpected extracted file"),
    ("marker", "marker"), ("manifest", "inventory pin"),
])
def test_post_extraction_tamper_detected(tmp_path, change, match):
    z, pin, inventory = source(tmp_path)
    dest = tmp_path / "new"
    extract_verified(z, pin, dest)
    if change == "same-size":
        (dest / "README.md").write_bytes(b"bad me!")
    elif change == "size":
        (dest / "README.md").write_bytes(b"small")
    elif change == "unexpected":
        (dest / "private").write_bytes(b"not read")
    elif change == "marker":
        (dest / MARKER).write_bytes(b"{}")
    else:
        p = dest / MANIFEST
        p.write_bytes(p.read_bytes().replace(inventory.encode(), b"0" * 64))
    with pytest.raises(ValueError, match=match):
        verify_extracted(dest, expected_inventory_sha256=inventory, expected_archive_sha256=pin)


def test_independent_inventory_and_archive_pins(tmp_path):
    z, pin, inventory = source(tmp_path)
    dest = tmp_path / "new"
    extract_verified(z, pin, dest)
    with pytest.raises(ValueError, match="inventory pin"):
        verify_extracted(dest, expected_inventory_sha256="0" * 64, expected_archive_sha256=pin)
    with pytest.raises(ValueError, match="marker"):
        verify_extracted(dest, expected_inventory_sha256=inventory, expected_archive_sha256="0" * 64)


def test_partial_io_failure_never_marks_complete(tmp_path, monkeypatch):
    from quantai.research import public_source_extraction as extraction

    z, pin, _ = source(tmp_path)
    dest = tmp_path / "new"

    def fail(*_args):
        raise ValueError("controlled readback failure")

    monkeypatch.setattr(extraction, "_verify_payload", fail)
    with pytest.raises(ValueError, match="controlled"):
        extract_verified(z, pin, dest)
    assert dest.is_dir() and not (dest / MARKER).exists()
