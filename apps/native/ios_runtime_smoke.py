"""CI-only iOS simulator launch and local Vision OCR; source preview, no physical device."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path

APP_ID="org.quantai.research.preview"


def cmd(*parts, timeout=180):
    result=subprocess.run(parts,capture_output=True,text=True,check=False,timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{parts[0]} {parts[1]} failed ({result.returncode}): {result.stderr[-600:]}")
    return result.stdout


def markers(lines):
    text=re.sub(r"[^a-z0-9]+"," "," ".join(lines).lower())
    return {"research_heading":"from research to reproducible evidence" in text,
            "browse_or_lab":"browse tools" in text or "backtest lab" in text}


def run(app: Path,out: Path):
    if platform.system()!="Darwin" or not os.environ.get("CI"):
        raise RuntimeError("iOS runtime smoke is restricted to a macOS CI preview runner")
    plist=app/"Info.plist"
    if not plist.is_file():
        raise ValueError("missing compiled simulator app")
    device=None
    result={"schema":"quantai-ios-runtime-smoke-v1","passed":False,
            "scope":"Actual CI simulator launch and offline screenshot recognition of the home view, not button interactions, physical device or signed release."}
    try:
        runtimes=json.loads(cmd("xcrun","simctl","list","runtimes","-j"))["runtimes"]
        candidates=[r for r in runtimes if r.get("isAvailable") and ".iOS-" in r["identifier"]]
        if not candidates:
            raise RuntimeError("no available iOS simulator runtime")
        runtime=max(candidates,key=lambda r:tuple(map(int,re.findall(r"\d+",r["version"]))))
        types=json.loads(cmd("xcrun","simctl","list","devicetypes","-j"))["devicetypes"]
        supported={x["identifier"] if isinstance(x,dict) else x for x in runtime.get("supportedDeviceTypes",[]) if isinstance(x,str) or "identifier" in x}
        registered=json.loads(cmd("xcrun","simctl","list","devices","available","-j"))["devices"].get(runtime["identifier"],[])
        registered_names={d["name"] for d in registered if d.get("isAvailable",True) and d["name"].startswith("iPhone")}
        registered_types={d["deviceTypeIdentifier"] for d in registered if d.get("isAvailable",True) and "deviceTypeIdentifier" in d}
        choices=[t for t in types if t["name"].startswith("iPhone") and (t["identifier"] in registered_types or t["name"] in registered_names)]
        if not choices:
            choices=[t for t in types if t["name"].startswith("iPhone") and (not supported or t["identifier"] in supported)]
        if not choices:
            raise RuntimeError("no compatible iPhone simulator type")
        dtype=max(choices,key=lambda t:(int(re.search(r"\d+",t["name"]).group()) if re.search(r"\d+",t["name"]) else 0, not any(x in t["name"] for x in ("Pro","Max","Plus"))))
        device=cmd("xcrun","simctl","create","QuantAI-CI-preview",dtype["identifier"],runtime["identifier"]).strip()
        if not re.fullmatch(r"[0-9A-Fa-f-]{36}",device):
            device=None
            raise RuntimeError("unexpected simulator identifier")
        result.update(runtime=runtime["version"],device_type=dtype["name"])
        cmd("xcrun","simctl","boot",device)
        cmd("xcrun","simctl","bootstatus",device,"-b",timeout=360)
        cmd("xcrun","simctl","install",device,str(app.resolve()))
        cmd("xcrun","simctl","launch",device,APP_ID)
        screenshot=out/"native-ios-home.png"
        started=time.monotonic()
        for _ in range(12):
            time.sleep(5)
            cmd("xcrun","simctl","io",device,"screenshot",str(screenshot))
            lines=json.loads(cmd("swift",str(Path(__file__).parent/"ios_screenshot_ocr.swift"),str(screenshot),timeout=45))
            result["home_markers"]=markers(lines)
            if all(result["home_markers"].values()):
                result.update(passed=True,screenshot_sha256=hashlib.sha256(screenshot.read_bytes()).hexdigest(),startup_seconds=round(time.monotonic()-started,2))
                break
        if not result["passed"]:
            raise RuntimeError("simulator launched but expected synthetic home text was not recognized")
    except Exception as e:
        result["error"]=str(e)[:1200]
    finally:
        if device:
            # Only this newly created CI simulator, never the user's devices.
            try:
                subprocess.run(["xcrun","simctl","shutdown",device],capture_output=True,check=False,timeout=60)
                delete=subprocess.run(["xcrun","simctl","delete",device],capture_output=True,check=False,timeout=60)
                result["simulator_cleanup"]="complete" if delete.returncode==0 else "delete_failed"
            except (OSError,subprocess.TimeoutExpired):
                result["simulator_cleanup"]="cleanup_unverified"
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--app",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    result=run(args.app,args.out)
    raw=json.dumps(result,indent=2)+"\n"
    (args.out/"native-ios-runtime-receipt.json").write_text(raw,encoding="utf-8")
    print(raw,end="")
    return not result["passed"]


if __name__=="__main__":
    raise SystemExit(main())
