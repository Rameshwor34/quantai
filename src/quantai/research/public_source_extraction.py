"""Verified no-overwrite extraction of a public source package into a fresh directory.

A complete marker is written only after exact source readback. This is not
atomic filesystem isolation or hostile-directory sandboxing. On an I/O error
the newly created partial directory is left unmarked, never silently deleted.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from quantai.research.evidence_bundle import FINGERPRINT, _strict_json
from quantai.research.public_source_package import (
    MANIFEST,
    MAX_ENTRIES,
    MAX_TREE,
    _open_verified,
    canonical,
    require,
    safe_source_path,
    sha,
    source_manifest,
)

MARKER = ".quantai-extraction-receipt.json"
MAX_METADATA = 2 * 1024 * 1024
SCOPE = "fresh no-overwrite verified source extraction; complete marker after exact byte readback, not dependency installation or hostile filesystem isolation"


def _reparse(st):
    return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _real_dir(path):
    st = path.lstat()
    require(stat.S_ISDIR(st.st_mode) and not _reparse(st)
            and path.resolve(strict=True) == path.absolute(), "unsafe or redirected extraction directory")


def _real_file(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and not _reparse(st)
            and path.resolve(strict=True) == path.absolute(), "unsafe or redirected extracted file")
    return st


def _metadata(path):
    st = _real_file(path)
    require(0 < st.st_size <= MAX_METADATA, "invalid extracted metadata size")
    raw = path.read_bytes()
    require(0 < len(raw) <= MAX_METADATA, "invalid extracted metadata bytes")
    return raw


def _marker(manifest, archive_sha):
    body = {"schema": "quantai-public-source-extraction-v1", "scope": SCOPE,
            "revision": manifest["revision"], "archive_sha256": archive_sha,
            "source_inventory_sha256": manifest["source_inventory_sha256"],
            "source_file_count": manifest["source_file_count"],
            "source_total_bytes": manifest["source_total_bytes"], "complete": True}
    return body | {"content_sha256": sha(canonical(body))}


def _assert_only_entries(root, entries, *, marker_expected=True):
    # Directory enumeration never reads unrecognized file contents. Reject
    # unknown/reparse directories and files rather than treating them as source.
    expected_files = set(entries) | {MANIFEST}
    if marker_expected:
        expected_files.add(MARKER)
    expected_dirs = {"/".join(p.split("/")[:i]) for p in entries for i in range(1, len(p.split("/")))}
    count = 0
    observed = set()
    for here, dirs, names in os.walk(root, topdown=True, followlinks=False):
        d = Path(here)
        _real_dir(d)
        count += len(dirs) + len(names)
        require(count <= 2 * MAX_ENTRIES, "extracted inventory exceeds scan bound")
        for n in dirs:
            p = d / n
            _real_dir(p)
            require(p.relative_to(root).as_posix() in expected_dirs, "unexpected extracted directory")
        for n in names:
            p = d / n
            _real_file(p)
            name = p.relative_to(root).as_posix()
            require(name in expected_files, "unexpected extracted file")
            observed.add(name)
    require(observed == expected_files, "extracted file inventory incomplete")


def _verify_payload(root, manifest):
    entries = manifest["source_entries"]
    require(isinstance(entries, dict) and 0 < len(entries) < MAX_ENTRIES
            and manifest["source_total_bytes"] <= MAX_TREE, "invalid extracted source inventory")
    files, modes = {}, {}
    total = 0
    for relative, entry in entries.items():
        safe_source_path(relative)
        path = root / relative
        st = _real_file(path)
        require(type(entry["bytes"]) is int and entry["bytes"] >= 0 and st.st_size == entry["bytes"],
                "extracted source size differs")
        total += st.st_size
        require(total <= MAX_TREE, "extracted source exceeds byte bound")
        raw = path.read_bytes()
        require(len(raw) == st.st_size and sha(raw) == entry["sha256"], "extracted source digest differs")
        # On Windows permissions are not POSIX executable bits; source mode
        # remains part of the pinned manifest and is restored on POSIX only.
        if os.name != "nt":
            require(st.st_mode == entry["mode"], "extracted POSIX source mode differs")
        files[relative], modes[relative] = raw, entry["mode"]
    require(source_manifest(manifest["revision"], files, modes) == manifest,
            "extracted manifest or public evidence differs")


def verify_extracted(directory, *, expected_inventory_sha256, expected_archive_sha256):
    root = Path(directory).absolute()
    _real_dir(root)
    require(all(isinstance(s, str) and FINGERPRINT.fullmatch(s) for s in
                (expected_inventory_sha256, expected_archive_sha256)), "require independent extraction pins")
    mraw = _metadata(root / MANIFEST)
    manifest = _strict_json(mraw)
    require(manifest["source_inventory_sha256"] == expected_inventory_sha256
            and sha(canonical(manifest["source_entries"])) == expected_inventory_sha256,
            "independent extracted inventory pin differs")
    marker_raw = _metadata(root / MARKER)
    require(canonical(_marker(manifest, expected_archive_sha256)) + b"\n" == marker_raw,
            "missing or inconsistent complete extraction marker")
    require(canonical(manifest) + b"\n" == mraw, "noncanonical extracted source manifest")
    _assert_only_entries(root, manifest["source_entries"])
    _verify_payload(root, manifest)
    return _marker(manifest, expected_archive_sha256)


def extract_verified(archive, expected_sha256, directory):
    """Verify archive before touching requested destination; directory must be absent."""
    manifest, files = _open_verified(archive, expected_sha256)
    require(MARKER not in files, "package conflicts with extraction receipt marker")
    target = Path(directory).absolute()
    safe_source_path(target.name)
    _real_dir(target.parent)
    require(not target.exists() and not target.is_symlink(), "destination already exists")
    # mkdir is exclusive; no automatic replace, merge, recursive cleanup, or
    # stale-directory removal. A partial failure leaves no complete marker.
    target.mkdir(mode=0o700, exist_ok=False)
    _real_dir(target)
    for relative, raw in sorted(files.items()):
        parts = relative.split("/")
        current = target
        for part in parts[:-1]:
            current = current / part
            current.mkdir(exist_ok=True)
            _real_dir(current)
        path = current / parts[-1]
        with path.open("xb") as out:
            out.write(raw)
        if os.name != "nt":
            path.chmod(manifest["source_entries"][relative]["mode"] & 0o777)
        _real_file(path)
    with (target / MANIFEST).open("xb") as out:
        out.write(canonical(manifest) + b"\n")
    _assert_only_entries(target, manifest["source_entries"], marker_expected=False)
    _verify_payload(target, manifest)
    marker = _marker(manifest, expected_sha256)
    with (target / MARKER).open("xb") as out:
        out.write(canonical(marker) + b"\n")
        out.flush()
        os.fsync(out.fileno())
    return verify_extracted(target, expected_inventory_sha256=manifest["source_inventory_sha256"],
                            expected_archive_sha256=expected_sha256)
