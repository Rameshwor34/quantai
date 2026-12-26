"""Deterministic full public-source package, verified without a Git working tree.

Build from exact committed blobs only. Preserve every tracked allowed source
file including the historical public evidence, not Git history, local data,
credentials, installed dependencies, binaries, or build output.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from quantai.research.evidence_bundle import FINGERPRINT, REVISION, _strict_json
from quantai.research.release_preflight import (
    MAX_FILE,
    MAX_TREE,
    PUBLIC,
    RAW_SUFFIXES,
    RECEIPT,
    _batch_blobs,
    committed_public_receipt,
    inspect_tree,
)
from quantai.research.root_license_indicator import review_root_license

MANIFEST = "_quantai_source_manifest.json"
SCHEMA = "quantai-public-source-package-v1"
SCOPE = "exact tracked public source snapshot, not Git history, dependency install, empirical replication or commercial clearance"
MAX_ENTRIES = 5000
MAX_ZIP = MAX_TREE + 4 * 1024 * 1024
DATE = (1980, 1, 1, 0, 0, 0)
MODES = {0o100644, 0o100755}
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                    *(f"LPT{i}" for i in range(1, 10))}
SMOKE_HELP = ("run_execution_study.py", "audit_aggregate_risk.py", "audit_risk_family.py",
              "run_checkpoint_study.py", "audit_btcx_baselines.py", "audit_btcx_campaign.py",
              "audit_btcx_policy.py")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_source_path(name):
    require(isinstance(name, str) and 0 < len(name) <= 512 and not name.startswith("/")
            and "\\" not in name and not any(ord(c) < 32 for c in name),
            "unsafe archive path")
    parts = name.split("/")
    require(all(part not in ("", ".", "..") and not part.endswith((" ", "."))
                and not any(c in ':*?"<>|' for c in part)
                and part.split(".")[0].upper() not in WINDOWS_RESERVED for part in parts),
            "unsafe archive path component")
    p = PurePosixPath(name)
    require(name != MANIFEST and ".git" not in parts
            and not (name.startswith("data/") and name != "data/manifest.yaml")
            and not name.startswith(("artifacts/", ".venv/"))
            and not any(k in {"node_modules", "__pycache__", ".next"} for k in parts)
            and p.suffix.lower() not in RAW_SUFFIXES
            and not (p.name.startswith(".env") and p.name != ".env.example"),
            "forbidden local, raw or generated archive content")


def entry_inventory(files, modes):
    require(set(files) == set(modes) and 0 < len(files) < MAX_ENTRIES, "invalid archive inventory")
    out = {}
    folded = set()
    for name, raw in sorted(files.items()):
        safe_source_path(name)
        require(name.casefold() not in folded and modes[name] in MODES and len(raw) <= MAX_FILE,
                "duplicate, unsafe mode or oversized source entry")
        folded.add(name.casefold())
        require(not any("/".join(name.split("/")[:i]) in files for i in range(1, len(name.split("/")))),
                "source package file/directory collision")
        out[name] = {"bytes": len(raw), "sha256": sha(raw), "mode": modes[name]}
    require(sum(v["bytes"] for v in out.values()) <= MAX_TREE, "source archive exceeds byte budget")
    return out


def public_snapshot(files):
    require(RECEIPT in files, "public evidence receipt missing")
    receipt = _strict_json(files[RECEIPT])
    actual = {p.removeprefix(PUBLIC): {"bytes": len(b), "sha256": sha(b)}
              for p, b in sorted(files.items()) if p.startswith(PUBLIC)}
    require(bool(actual) and all(p.endswith(".json") for p in actual)
            and actual == receipt["files"] and receipt["file_count"] == len(actual)
            and sha(canonical(actual)) == receipt["snapshot_sha256"], "public snapshot bytes or digest differ")
    return {"file_count": len(actual), "snapshot_sha256": receipt["snapshot_sha256"]}


def source_manifest(revision, files, modes):
    require(isinstance(revision, str) and REVISION.fullmatch(revision), "exact Git revision required")
    entries = entry_inventory(files, modes)
    require({"README.md", "pyproject.toml", "requirements.lock"} <= entries.keys(), "required source docs missing")
    body = {"schema": SCHEMA, "scope": SCOPE, "revision": revision,
            "source_file_count": len(entries), "source_total_bytes": sum(e["bytes"] for e in entries.values()),
            "source_inventory_sha256": sha(canonical(entries)), "source_entries": entries,
            "public_snapshot": public_snapshot(files),
            "license_file_present": any(p.split("/")[0].upper().startswith(("LICENSE", "COPYING"))
                                        and "/" not in p for p in entries),
            "note": "Independent ZIP hash required. Verification checks source bytes against manifest, not Git completeness absent the build provenance. No dependency or data redistribution clearance."}
    return body | {"content_sha256": sha(canonical(body))}


def _write_member(z, name, raw, mode):
    info = zipfile.ZipInfo(name, DATE)
    info.create_system = 3
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_STORED
    z.writestr(info, raw)


def write_package(out, revision, files, modes):
    manifest = source_manifest(revision, files, modes)
    with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        _write_member(z, MANIFEST, canonical(manifest) + b"\n", 0o100644)
        for name, raw in sorted(files.items()):
            _write_member(z, name, raw, modes[name])
    return manifest


def build_package(repo, revision, out):
    repo = Path(repo)
    tree = inspect_tree(repo, revision)
    historic = committed_public_receipt(repo, tree)
    files = _batch_blobs(repo, tree)
    # inspect_tree already admitted only ordinary Git blob modes. Recover
    # exact executable bits from Git separately; never use checkout modes.
    raw = subprocess.run(["git", "ls-tree", "-rz", revision], cwd=repo,
                         capture_output=True, check=True, timeout=60).stdout
    modes = {}
    for record in raw.split(b"\0"):
        if record:
            info, name = record.split(b"\t", 1)
            mode, kind, _ = info.decode().split()
            require(kind == "blob", "tree mode inventory differs")
            modes[name.decode()] = int(mode, 8)
    manifest = write_package(out, revision, files, modes)
    require(manifest["public_snapshot"] == historic, "archive snapshot differs from exact Git receipt")
    return manifest


def _open_verified(path, expected_sha256):
    path = Path(path)
    require(isinstance(expected_sha256, str) and FINGERPRINT.fullmatch(expected_sha256)
            and path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_ZIP,
            "invalid archive or independent SHA-256 pin")
    raw = path.read_bytes()
    require(len(raw) <= MAX_ZIP and sha(raw) == expected_sha256, "independent public-source ZIP hash differs")
    # Read exact verified bytes, not a second unpinned path read.
    import io

    require(len(raw) >= 22 and raw[:4] == b"PK\x03\x04" and raw[-22:-18] == b"PK\x05\x06",
            "unexpected ZIP prefix or suffix")
    _, disk, cd_disk, disk_entries, entries, cd_size, cd_offset, comment = struct.unpack("<4s4H2LH", raw[-22:])
    require(disk == cd_disk == comment == 0 and disk_entries == entries
            and cd_offset + cd_size == len(raw) - 22, "unexpected ZIP central directory framing")
    with zipfile.ZipFile(io.BytesIO(raw), "r") as z:
        info = z.infolist()
        require(1 < len(info) <= MAX_ENTRIES and not z.comment and info[0].filename == MANIFEST and entries == len(info) and z.start_dir == cd_offset,
                "unexpected archive envelope")
        folded = set()
        files, modes = {}, {}
        next_offset = 0
        for member in info:
            name = member.filename
            if name != MANIFEST:
                safe_source_path(name)
            mode = member.external_attr >> 16
            require(name.casefold() not in folded and member.create_system == 3 and mode in MODES
                    and member.date_time == DATE and member.compress_type == zipfile.ZIP_STORED
                    and member.file_size == member.compress_size <= MAX_FILE
                    and not member.extra and not member.comment and not member.is_dir()
                    and member.external_attr == mode << 16 and member.flag_bits in (0, 0x800)
                    and member.header_offset == next_offset, "unexpected archive entry type, size or metadata")
            folded.add(name.casefold())
            files[name] = z.read(member)
            modes[name] = mode
            encoding = "utf-8" if member.flag_bits & 0x800 else "cp437"
            next_offset += 30 + len(name.encode(encoding)) + member.file_size
        require(next_offset == cd_offset, "unexpected gap in ZIP local records")
        manifest_raw = files.pop(MANIFEST)
        require(modes.pop(MANIFEST) == 0o100644, "invalid manifest file mode")
        require(list(files) == sorted(files), "noncanonical archive order")
        manifest = _strict_json(manifest_raw)
        reproduced = source_manifest(manifest.get("revision"), files, modes)
        require(canonical(reproduced) + b"\n" == manifest_raw, "archive manifest differs from exact content")
    return reproduced, files


def verify_package(path, expected_sha256):
    manifest, files = _open_verified(path, expected_sha256)
    # Keep the historical v1 manifest byte-for-byte reproducible. Its legacy
    # filename-prefix indicator is not a reliable license candidate check.
    license_review = review_root_license(manifest["source_entries"], files.__getitem__)
    return {"verified": True, "revision": manifest["revision"], "sha256": expected_sha256,
            "source_file_count": manifest["source_file_count"], "source_total_bytes": manifest["source_total_bytes"],
            "public_snapshot": manifest["public_snapshot"], "source_inventory_sha256": manifest["source_inventory_sha256"],
            "legacy_manifest_license_prefix_indicator": manifest["license_file_present"],
            "license_file_present": license_review["root_text_candidate_present"],
            "root_license_indicator": license_review,
            "commercial_distribution_authorized": False, "release_authorized": False, "legal_clearance": False,
            "scope": SCOPE}


def smoke_package(path, expected_sha256):
    """Verify then extract only safe entries to a fresh scratch tree; no Git required."""
    manifest, files = _open_verified(path, expected_sha256)
    with tempfile.TemporaryDirectory(prefix="quantai-public-source-smoke-") as tmp:
        root = Path(tmp)
        for name, raw in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        require(not (root / ".git").exists(), "unexpected Git metadata")
        env = os.environ.copy()
        env.update(QUANTAI_DATA_DIR=str(root / "no-local-data"), QUANTAI_ARTIFACTS_DIR=str(root / "no-artifacts"))
        for name in SMOKE_HELP:
            result = subprocess.run([sys.executable, "-I", "-S", "-B", str(root / "scripts" / name), "--help"],
                                    cwd=root, env=env, capture_output=True, timeout=20, check=True)
            require(b"usage:" in result.stdout, "dependency-free extracted CLI help failed")
        result = subprocess.run([sys.executable, "-I", "-B", str(root / "scripts/verify_public_artifacts.py"),
                                 "--root", str(root / PUBLIC), "--verify-receipt", str(root / RECEIPT), "--summary"],
                                cwd=root, env=env, capture_output=True, timeout=60, check=True)
        decoded = json.loads(result.stdout)
        require(decoded["snapshot_sha256"] == manifest["public_snapshot"]["snapshot_sha256"]
                and decoded["file_count"] == manifest["public_snapshot"]["file_count"],
                "extracted public evidence verification differs")
        require(not (root / "no-local-data").exists() and not (root / "no-artifacts").exists(),
                "smoke wrote unexpected data or artifacts")
    return {"verified": True, "revision": manifest["revision"], "sha256": expected_sha256,
            "stdlib_help_checks": len(SMOKE_HELP), "public_snapshot": manifest["public_snapshot"],
            "scope": "fresh no-Git extraction, seven stdlib-only help paths and exact public data bytes; not cold dependency installation or empirical validation"}
