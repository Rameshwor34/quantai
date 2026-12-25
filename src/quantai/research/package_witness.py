"""Offline, local-only installability witness built from a pinned public Git tree."""

from __future__ import annotations

import base64
import configparser
import csv
import hashlib
import importlib.metadata
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath

from quantai.research.dependency_audit import audit_lock
from quantai.research.evidence_bundle import REVISION, _strict_json
from quantai.research.release_preflight import MAX_TREE, _batch_blobs, inspect_tree
from quantai.research.replay import runtime_versions

MAX_WHEEL = 32 * 1024 * 1024


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_wheel(wheel: Path) -> dict:
    if not wheel.is_file() or wheel.is_symlink() or not 0 < wheel.stat().st_size <= MAX_WHEEL:
        raise ValueError("invalid wheel file or resource bound")
    with zipfile.ZipFile(wheel) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if (len(names) != len(set(names)) or sum(entry.file_size for entry in entries) > MAX_WHEEL
                or any(entry.is_dir() or (entry.external_attr >> 16) & 0o170000 == 0o120000
                       for entry in entries)):
            raise ValueError("unsafe wheel entry or resource bound")
        for name in names:
            p = PurePosixPath(name)
            if (p.is_absolute() or "\\" in name or any(part in {"", ".", ".."} for part in name.split("/"))
                    or not (name.startswith("quantai/") and name.endswith(".py")
                            or re.fullmatch(r"quantai-[0-9A-Za-z_.]+\.dist-info/[A-Za-z0-9_.-]+", name)
                            or re.fullmatch(r"quantai-[0-9A-Za-z_.]+\.dist-info/licenses/(?:LICENSE|COPYING|NOTICE)(?:\.[A-Za-z0-9]+)?", name))):
                raise ValueError("wheel contains unexpected file")
        records = [n for n in names if n.endswith(".dist-info/RECORD")]
        if len(records) != 1:
            raise ValueError("wheel must contain exactly one RECORD")
        record = records[0]
        prefix = record.removesuffix("RECORD")
        rows = list(csv.reader(io.StringIO(archive.read(record).decode("utf-8"))))
        if any(len(r) != 3 for r in rows) or len({r[0] for r in rows}) != len(rows) or {r[0] for r in rows} != set(names):
            raise ValueError("wheel RECORD inventory mismatch")
        for name, encoded, size in rows:
            if name == record:
                if encoded or size:
                    raise ValueError("RECORD self-hash must be empty")
                continue
            blob = archive.read(name)
            expected = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
            if encoded != expected or size != str(len(blob)):
                raise ValueError("wheel RECORD hash or size mismatch")
        meta = BytesParser().parsebytes(archive.read(prefix+"METADATA"))
        if meta["Name"] != "quantai" or not meta["Version"] or meta["Requires-Python"] != ">=3.12":
            raise ValueError("unexpected package metadata")
        if "quantai/__init__.py" not in names:
            raise ValueError("wheel is missing package entrypoint")
        requirements = sorted(meta.get_all("Requires-Dist") or [])
        if "quantai/cli.py" in names:
            entry_name = prefix + "entry_points.txt"
            if entry_name not in names:
                raise ValueError("packaged CLI lacks console entrypoint")
            entry = configparser.ConfigParser(interpolation=None, strict=True)
            entry.read_string(archive.read(entry_name).decode("utf-8"))
            if dict(entry["console_scripts"]) != {"quantai": "quantai.cli:main"}:
                raise ValueError("unexpected packaged CLI entrypoint")
        return {"wheel": wheel.name, "wheel_sha256": sha256(wheel.read_bytes()), "wheel_bytes": wheel.stat().st_size,
                "package_name": meta["Name"], "version": meta["Version"],
                "requires_python": meta["Requires-Python"], "requires_dist": requirements,
                "python_modules": sum(n.startswith("quantai/") for n in names),
                "entries": len(names), "record_verified": True,
                "license_metadata": meta["License-Expression"] or meta["License"]}


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True, timeout=60).stdout


def verify_wheel_source(repo: Path, tree: dict, wheel: Path) -> dict:
    """Independently match the installed module set to exact source Git blobs."""
    expected = {p: row for p, row in tree.items() if p.startswith("src/quantai/") and p.endswith(".py")}
    if not expected:
        raise ValueError("no pinned Python source modules")
    blobs = _batch_blobs(repo, expected)
    with zipfile.ZipFile(wheel) as archive:
        names = {name for name in archive.namelist() if name.startswith("quantai/")}
        if names != {p.removeprefix("src/") for p in expected}:
            raise ValueError("wheel module set differs from pinned source")
        for name, blob in blobs.items():
            if archive.read(name.removeprefix("src/")) != blob:
                raise ValueError("wheel module bytes differ from pinned source")
    return {"source_module_count": len(expected), "exact_git_blob_parity": True}


def compare_package_builds(first: Path, second: Path) -> dict:
    """Verify two independent receipts/wheels and compare actual package bytes."""
    reports = []
    for folder in (first, second):
        receipt_path = folder / "package_receipt.json"
        if not receipt_path.is_file() or receipt_path.is_symlink() or receipt_path.stat().st_size > 1024*1024:
            raise ValueError("invalid package receipt file")
        receipt = _strict_json(receipt_path.read_bytes())
        if receipt["schema"] != "quantai-local-package-witness-v2" or not REVISION.fullmatch(receipt["revision"]):
            raise ValueError("require deterministic package v2 receipts")
        name = receipt["wheel"]["wheel"]
        if Path(name).name != name or not name.endswith(".whl"):
            raise ValueError("unsafe wheel name")
        verified = verify_wheel(folder / name)
        if verified != receipt["wheel"]:
            raise ValueError("package receipt differs from verified wheel")
        if receipt["source_module_parity"] != {"exact_git_blob_parity": True, "source_module_count": verified["python_modules"]}:
            raise ValueError("receipt lacks exact module parity")
        reports.append(receipt)
    a, b = reports
    for key in ("revision", "source_archive_sha256", "source_date_epoch", "dependency_lock_sha256",
                "build_tools", "runtime_versions", "dependency_inventory"):
        if a[key] != b[key]:
            raise ValueError(f"incomparable package builds: {key}")
    return {"revision": a["revision"], "source_date_epoch": a["source_date_epoch"],
            "first_wheel_sha256": a["wheel"]["wheel_sha256"], "second_wheel_sha256": b["wheel"]["wheel_sha256"],
            "byte_identical": a["wheel"]["wheel_sha256"] == b["wheel"]["wheel_sha256"],
            "source_module_parity": a["source_module_parity"] == b["source_module_parity"],
            "scope": "same-host same-toolchain reproducibility; not a universal cross-platform byte guarantee"}

def wheel_import_smoke(wheel: Path) -> dict:
    code = """
import json, math, sys
import pandas as pd
sys.path.insert(0, sys.argv[1])
import quantai
from quantai.backtest.metrics import sharpe
from quantai.portfolio.forecast import historical_loss_tail
from quantai.research.replay import ReplaySpec, job_definition
from quantai.data.manifest import sha256_file
if not quantai.__file__.startswith(sys.argv[1]):
    raise RuntimeError('import did not resolve to built wheel')
score = sharpe(pd.Series([0.01, -0.005, 0.02]), 252)
var, es = historical_loss_tail([-.01, -.02, -.03], .8)
assert math.isfinite(score) and abs(var - .03) < 1e-12 and abs(es - .03) < 1e-12
assert job_definition(ReplaySpec('mine', 'synthetic'))[0] == ['scripts/run_mine.py']
assert sha256_file
print(json.dumps({'wheel_import_confirmed':True,'numerical_smoke':True,'research_profile_smoke':True}))
"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(wheel.resolve())],
                            cwd=wheel.parent, capture_output=True, text=True, timeout=60, check=True)
    smoke = json.loads(result.stdout)
    with zipfile.ZipFile(wheel) as archive:
        has_cli = "quantai/cli.py" in archive.namelist()
    if has_cli:
        cli = subprocess.run([sys.executable, "-I", "-B", "-c",
                              "import sys; sys.path.insert(0,sys.argv[1]); from quantai.cli import main; raise SystemExit(main(['doctor']))",
                              str(wheel.resolve())], cwd=wheel.parent, capture_output=True, text=True,
                             timeout=60, check=True)
        doctor = json.loads(cli.stdout)
        if doctor["schema"] != "quantai-doctor-v1":
            raise ValueError("packaged doctor entrypoint failed")
        smoke["packaged_cli_smoke"] = True
    return smoke


def canonical_source_archive(repo: Path, tree: dict, epoch: int) -> bytes:
    """Archive exact Git blobs, bypassing checkout/export newline transformations."""
    blobs = _batch_blobs(repo, tree)
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name, blob in sorted(blobs.items()):
            info = tarfile.TarInfo(name)
            info.size = len(blob)
            info.mode = 0o644
            info.mtime = epoch
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(blob))
    return output.getvalue()

def build_local_wheel(repo: Path, revision: str, out_dir: Path) -> dict:
    """Never install into the user's environment or contact an index."""
    tree = inspect_tree(repo, revision)
    source_epoch = int(_git(repo, "show", "-s", "--format=%ct", revision).decode().strip())
    if source_epoch < 315532800:
        raise ValueError("commit timestamp predates supported ZIP epoch")
    source = canonical_source_archive(repo, tree, source_epoch)
    if not source or len(source) > MAX_TREE + 8*1024*1024:
        raise ValueError("source archive exceeds bound")
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=False)
    allowed_env = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
                   "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMDRIVE", "PATHEXT", "LANG", "LC_ALL"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed_env}
    env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_CACHE_DIR="1",
               PYTHONDONTWRITEBYTECODE="1", SOURCE_DATE_EPOCH=str(source_epoch), PYTHONHASHSEED="0", TZ="UTC")
    # Isolated temporary directory; never extract into revision checkout or user data.
    with tempfile.TemporaryDirectory(prefix="quantai-source-", dir=out_dir) as temp:
        root = Path(temp)
        with tarfile.open(fileobj=io.BytesIO(source), mode="r:") as archive:
            members = archive.getmembers()
            if any(not (m.isfile() or m.isdir()) or PurePosixPath(m.name).is_absolute()
                   or ".." in PurePosixPath(m.name).parts or "\\" in m.name for m in members):
                raise ValueError("unsafe source archive member")
            archive.extractall(root, filter="data")
        inventory = audit_lock(root / "requirements.lock", root / "pyproject.toml")
        with (out_dir / "build.log").open("wb") as log:
            subprocess.run([sys.executable, "-B", "-m", "pip", "wheel", "--no-index", "--no-deps",
                            "--no-build-isolation", "--no-cache-dir", "--wheel-dir", str(out_dir), str(root)],
                           cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=180, check=True)
    wheels = list(out_dir.glob("*.whl"))
    if len(wheels) != 1:
        raise ValueError("offline build did not produce exactly one wheel")
    info = verify_wheel(wheels[0])
    smoke = wheel_import_smoke(wheels[0])
    parity = verify_wheel_source(repo, tree, wheels[0])
    receipt = {"schema": "quantai-local-package-witness-v2", "revision": revision,
               "scope": "local offline installability witness, not a release upload or licensing approval",
               "source_archive_sha256": sha256(source), "source_date_epoch": source_epoch,
               "tracked_source_files": len(tree), "source_module_parity": parity,
               "dependency_inventory": {k: inventory[k] for k in ("inventory_sha256", "active_pins", "component_counts", "issues")},
               "dependency_lock_sha256": sha256(_git(repo, "show", f"{revision}:requirements.lock")),
               "build_tools": {p: importlib.metadata.version(p) for p in ("pip", "setuptools", "wheel")},
               "runtime_versions": runtime_versions(), "wheel": info, "smoke": smoke,
               "root_license_file_present": any(p in tree for p in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"))}
    (out_dir / "package_receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False)+"\n",
                                                 encoding="utf-8")
    return receipt
