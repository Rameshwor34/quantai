"""Stage a root-path static research preview; never copy private inputs or sign an app."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

NATIVE = Path(__file__).resolve().parent
ROOT = NATIVE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from publish_site import (  # noqa: E402
    ALLOWED,
    PAGES,
    _StaticAssets,
    check_install_manifest,
    check_page_contract,
    check_recovery_worker,
)

STAGE = NATIVE / "web"
RECEIPT = NATIVE / ".web-stage-receipt.json"
STAGE_SCHEMA = "quantai-native-static-preview-v1"
EXTRA_NATIVE = {"cordova.js", "cordova_plugins.js"}
MAX_FILES = 2_000
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024


def inventory(root: Path) -> dict[str, dict[str, int | str]]:
    if not root.is_dir() or root.is_symlink() or root.is_junction():
        raise ValueError("preview root must be an ordinary directory")
    files = {}
    total = 0
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"linked preview path: {rel}")
        if path.is_dir():
            continue
        if not path.is_file() or path.suffix.lower() not in ALLOWED:
            raise ValueError(f"non-web preview artifact: {rel}")
        size = path.stat().st_size
        total += size
        if len(files) >= MAX_FILES or size > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise ValueError("native preview exceeds file-count or byte budget")
        with path.open("rb") as stream:
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
        if path.stat().st_size != size:
            raise ValueError("preview file changed during inventory")
        files[rel] = {"bytes": size, "sha256": sha}
    return files


def validate_root(source: Path) -> dict:
    check_page_contract()
    files = inventory(source)
    allowed_roots = {"_next", "data", "icons", "404", *PAGES,
                     "index.html", "index.txt", "404.html", "manifest.webmanifest", "icon.svg", "quantai-offline-worker.js"}
    if any(path.split("/", 1)[0] not in allowed_roots for path in files):
        raise ValueError("unexpected root preview artifact")
    check_install_manifest(source, "")
    check_recovery_worker(source)
    for page in PAGES:
        html = (source / page / "index.html").read_text(encoding="utf-8")
        parser = _StaticAssets()
        parser.feed(html)
        assets = [urlsplit(url).path for url in parser.urls if url.startswith("/_next/")]
        if not assets or '"/quantai/app/_next/' in html:
            raise ValueError("preview must be a domain-root static export")
        for asset in assets:
            rel = unquote(asset.removeprefix("/"))
            if "\\" in rel or any(x in {"", ".", ".."} for x in PurePosixPath(rel).parts) or rel not in files:
                raise ValueError("missing or invalid static asset")
    subprocess.run([sys.executable, str(ROOT / "scripts/verify_public_artifacts.py"),
                    "--root", str(source / "data"), "--verify-receipt",
                    str(ROOT / "reports/public_artifact_receipt.json"), "--summary"], check=True)
    digest = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"schema": STAGE_SCHEMA, "sha256": digest, "files": files,
            "file_count": len(files), "bytes": sum(int(row["bytes"]) for row in files.values())}


def stage(source: Path, target: Path = STAGE, receipt: Path = RECEIPT) -> dict:
    source = source.absolute()
    if source == target.absolute() or target.absolute() in source.parents or source in target.absolute().parents:
        raise ValueError("source and stage must be separate directories")
    if target.is_symlink() or target.is_junction() or receipt.is_symlink() or receipt.is_junction():
        raise ValueError("linked stage or receipt is not allowed")
    expected = validate_root(source)
    if target.exists():
        # Never overwrite an unrecognized directory or manually changed stage.
        old = json.loads(receipt.read_text()) if receipt.is_file() and not receipt.is_symlink() else {}
        if old.get("schema") != STAGE_SCHEMA or old.get("files") != inventory(target):
            raise ValueError("existing preview is not an intact generated stage; keep it and choose a clean workspace")
        if old == expected:
            return expected
    with tempfile.TemporaryDirectory(prefix="native-preview-", dir=target.parent) as tmp:
        fresh = Path(tmp) / "web"
        shutil.copytree(source, fresh)
        if inventory(fresh) != expected["files"]:
            raise ValueError("staged bytes changed during copy")
        fresh_receipt = Path(tmp) / "receipt.json"
        fresh_receipt.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")
        backup = Path(tmp) / "previous"
        if target.exists():
            target.rename(backup)
        installed = False
        try:
            fresh.rename(target)
            installed = True
            fresh_receipt.replace(receipt)
        except OSError:
            if installed:
                shutil.rmtree(target)
            if backup.exists():
                backup.rename(target)
            raise
    return expected


def verify_payload(platform: str) -> dict:
    expected = json.loads(RECEIPT.read_text(encoding="utf-8"))
    if expected.get("schema") != STAGE_SCHEMA or expected.get("files") != inventory(STAGE):
        raise ValueError("staged preview does not match receipt")
    path = {"android": NATIVE / "android/app/src/main/assets/public",
            "ios": NATIVE / "ios/App/App/public"}[platform]
    actual = inventory(path)
    declared = expected["files"]
    if any(actual.get(name) != row for name, row in declared.items()) or set(actual)-set(declared) != EXTRA_NATIVE:
        raise ValueError("native copied assets differ from verified staged bytes")
    return {"platform": platform, "source_files": len(declared), "source_bytes": expected["bytes"],
            "stage_sha256": expected["sha256"], "exact_payload": True, "extra": sorted(EXTRA_NATIVE)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / "apps/web/out")
    p.add_argument("--verify", choices=("android", "ios"))
    args = p.parse_args()
    if args.verify:
        result = verify_payload(args.verify)
    else:
        result = stage(args.source)
        result = {k:v for k,v in result.items() if k != "files"}
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
