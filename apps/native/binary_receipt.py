"""Verify an unsigned/development native build receipt, without distributing or running it."""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

from package_policy import review_apk, review_ios, review_pe
from stage import EXTRA_NATIVE, RECEIPT, STAGE, inventory


def sha_file(path: Path) -> dict:
    if not path.is_file() or path.is_symlink() or path.stat().st_size <= 0:
        raise ValueError("missing native build output")
    with path.open("rb") as stream:
        return {"bytes":path.stat().st_size,"sha256":hashlib.file_digest(stream,"sha256").hexdigest()}


def check_apk(path: Path, expected: dict) -> dict:
    payload = {}
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names)!=len(set(names)) or "AndroidManifest.xml" not in names or "classes.dex" not in names:
            raise ValueError("invalid or duplicate APK archive entries")
        for entry in archive.infolist():
            if not entry.filename.startswith("assets/public/") or entry.is_dir():
                continue
            rel=entry.filename.removeprefix("assets/public/")
            if not rel or "\\" in rel or PurePosixPath(rel).is_absolute() or any(p in {"", ".", ".."} for p in rel.split("/")):
                raise ValueError("unsafe APK public path")
            if rel not in expected and rel not in EXTRA_NATIVE:
                raise ValueError("unexpected APK payload")
            if rel in expected:
                if entry.file_size!=expected[rel]["bytes"]:
                    raise ValueError("APK asset size mismatch")
                with archive.open(entry) as stream:
                    digest=hashlib.file_digest(stream,"sha256").hexdigest()
                if digest!=expected[rel]["sha256"]:
                    raise ValueError("APK asset hash mismatch")
            payload[rel]=entry.file_size
    if set(payload)!=set(expected)|EXTRA_NATIVE:
        raise ValueError("missing APK frontend assets")
    return {**sha_file(path),"exact_frontend_files":len(expected),"extra":sorted(EXTRA_NATIVE)}


def check_ios(path: Path, expected: dict) -> dict:
    if not path.is_dir() or path.is_symlink() or not (path/"Info.plist").is_file():
        raise ValueError("missing simulator app bundle")
    actual=inventory(path/"public")
    if set(actual)!=set(expected)|EXTRA_NATIVE or any(actual.get(name)!=row for name,row in expected.items()):
        raise ValueError("simulator bundle asset mismatch")
    executable = path/"App"
    meta = sha_file(executable)
    with executable.open("rb") as stream:
        if stream.read(4) not in (b"\xcf\xfa\xed\xfe",b"\xfe\xed\xfa\xcf",b"\xca\xfe\xba\xbe",b"\xbe\xba\xfe\xca",b"\xca\xfe\xba\xbf",b"\xbf\xba\xfe\xca"):
            raise ValueError("invalid iOS simulator Mach-O executable")
    return {"executable":meta,"exact_frontend_files":len(expected),"extra":sorted(EXTRA_NATIVE)}


def check_windows(path: Path) -> dict:
    result=sha_file(path)
    with path.open("rb") as stream:
        header=stream.read(64)
        if len(header)!=64 or header[:2]!=b"MZ":
            raise ValueError("invalid Windows executable header")
        pe=int.from_bytes(header[60:64],"little")
        if pe<64 or pe>result["bytes"]-4:
            raise ValueError("invalid Windows executable offset")
        stream.seek(pe)
        if stream.read(4)!=b"PE\x00\x00":
            raise ValueError("invalid Windows PE signature")
    return {**result,"frontend_stage_verified_before_compile":True,"embedded_assets_not_extracted":True}


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform",choices=("android","ios","windows"),required=True)
    parser.add_argument("--path",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--apkanalyzer",type=Path,help="Official Android SDK APK Analyzer; required for Android")
    args=parser.parse_args()
    staged=json.loads(RECEIPT.read_text(encoding="utf-8"))
    if inventory(STAGE)!=staged["files"]:
        raise ValueError("source stage changed")
    if args.platform == "android":
        if args.apkanalyzer is None:
            parser.error("Android compiled receipt requires --apkanalyzer")
        result=check_apk(args.path,staged["files"])
        result["compiled_package_policy"]=review_apk(args.path,args.apkanalyzer)
        if sha_file(args.path)!={k:result[k] for k in ("bytes","sha256")}:
            raise ValueError("APK changed during compiled metadata review")
    elif args.platform == "ios":
        result=check_ios(args.path,staged["files"])
        result["compiled_package_policy"]=review_ios(args.path)
        if sha_file(args.path/"App")!=result["executable"]:
            raise ValueError("simulator executable changed during compiled metadata review")
    else:
        result=check_windows(args.path)
        result["compiled_package_policy"]=review_pe(args.path)
        if sha_file(args.path)!={k:result[k] for k in ("bytes","sha256")}:
            raise ValueError("PE changed during compiled metadata review")
    receipt={"schema":"quantai-native-debug-build-v1","platform":args.platform,"stage_sha256":staged["sha256"],
             "scope":"CI development/debug compile only; not release signed, distributed, installed, or device-tested.","result":result}
    text=json.dumps(receipt,indent=2)+"\n"
    args.out.write_text(text,encoding="utf-8")
    print(text,end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
