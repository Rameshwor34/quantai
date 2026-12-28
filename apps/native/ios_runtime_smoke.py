"""CI-only iOS simulator launch and local Vision OCR; source preview, no physical device."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import struct
import subprocess
import tempfile
import time
from pathlib import Path

APP_ID="org.quantai.research.preview"


def cmd(*parts, timeout=180):
    result=subprocess.run(parts,capture_output=True,text=True,check=False,timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{parts[0]} {parts[1] if len(parts)>1 else ''} failed ({result.returncode}): {result.stderr[-600:]}")
    return result.stdout


def markers(lines):
    # OCR only receives synthetic app screenshots. Keep marker booleans and the
    # navigation label position, not arbitrary recognized text.
    text=re.sub(r"[^a-z0-9]+"," "," ".join(row["text"] for row in lines).lower())
    browse=[float(row["top"]) for row in lines if "browse tools" in row["text"].lower() and 0<=float(row["top"])<=1]
    return {"research_heading":"from research to reproducible evidence" in text,
            "browse_tools":bool(browse),"navigation_clear_of_status_band":any(top>=.07 for top in browse)}


def choose_device_type(types, runtime, registered):
    supported={item if isinstance(item,str) else item["identifier"] for item in runtime.get("supportedDeviceTypes",[]) if isinstance(item,str) or (isinstance(item,dict) and "identifier" in item)}
    known=[t for t in types if t.get("name","").startswith("iPhone") and (not supported or t["identifier"] in supported)]
    # Repeat the model that actually booted and rendered in run 164 rather than
    # picking whichever handset happens to have been pre-created on this runner.
    preferred=next((t for t in known if t["name"]=="iPhone 18 Pro"),None)
    if preferred:
        return preferred
    registered_names={d["name"] for d in registered if d.get("isAvailable",True)}
    registered_types={d["deviceTypeIdentifier"] for d in registered if d.get("isAvailable",True) and "deviceTypeIdentifier" in d}
    # Conventional single-model iPhones first, even if no instance was precreated.
    # A foldable/multi-screen type may need explicit display selection below.
    conventional=[t for t in known if re.search(r"\d+",t["name"]) and "duo" not in t["name"].lower()]
    choices=conventional or [t for t in known if t["identifier"] in registered_types or t["name"] in registered_names] or known
    if not choices:
        raise RuntimeError("no compatible iPhone simulator type")
    return max(choices,key=lambda t:(int(re.search(r"\d+",t["name"]).group()) if re.search(r"\d+",t["name"]) else 0, t["name"]))


def primary_display_hint(error: str):
    """Select only the uniquely identified primary display from simctl's own diagnostic."""
    if "Cannot choose between" not in error or "Specify one with --display" not in error:
        return None
    candidates=re.findall(r"(?m)^\s*--display=(\d+)\s+[^\r\n]+?\s+\(primary\)\s+(\d+)x(\d+)\s*$",error)
    if len(candidates)!=1:
        return None
    identity,width,height=candidates[0]
    if int(width)<=0 or int(height)<=0:
        return None
    return {"id":identity,"width":int(width),"height":int(height)}


def capture_home(device: str, screenshot: Path, result: dict):
    display=result.get("primary_display")
    parts=("xcrun","simctl","io",device,"screenshot")
    if display:
        cmd(*parts,f"--display={display['id']}",str(screenshot))
    else:
        try:
            cmd(*parts,str(screenshot))
        except RuntimeError as exc:
            display=primary_display_hint(str(exc))
            if display is None:
                raise
            result["primary_display"]=display
            result["display_selection"]="unique simulated primary display from simctl ambiguity diagnostic"
            cmd(*parts,f"--display={display['id']}",str(screenshot))
    raw=screenshot.read_bytes()
    if len(raw)<24 or raw[:8]!=b"\x89PNG\r\n\x1a\n" or raw[12:16]!=b"IHDR":
        raise ValueError("simctl did not produce an identifiable PNG screenshot")
    width,height=struct.unpack(">II",raw[16:24])
    if not width or not height or (display and (width,height)!=(display["width"],display["height"])):
        raise ValueError("screenshot dimensions do not match selected primary display")
    result["screenshot_dimensions"]=[width,height]
    result["screenshot_sha256"]=hashlib.sha256(raw).hexdigest()


def run(app: Path,out: Path):
    if platform.system()!="Darwin" or not os.environ.get("CI"):
        raise RuntimeError("iOS runtime smoke is restricted to a macOS CI preview runner")
    plist=app/"Info.plist"
    if not plist.is_file():
        raise ValueError("missing compiled simulator app")
    device=None
    ocr_temp=None
    result={"schema":"quantai-ios-runtime-smoke-v1","passed":False,
            "scope":"Actual CI simulator launch and offline screenshot recognition of home and navigation label beyond a normalized 7% top band; not button interactions, exact device-safe-area measurement, physical device or signed release.","stages":[]}
    try:
        # Compile once before booting the resource-intensive simulator. The first
        # swift interpreted attempt timed out while the actual home screenshot existed.
        ocr_temp=tempfile.TemporaryDirectory(prefix="quantai-ios-ocr-")
        ocr=Path(ocr_temp.name)/"recognize"
        cmd("swiftc","-O",str(Path(__file__).parent/"ios_screenshot_ocr.swift"),"-o",str(ocr),timeout=180)
        result["stages"].append("ocr_compiled")
        print("Compiled local OCR helper",flush=True)
        runtimes=json.loads(cmd("xcrun","simctl","list","runtimes","-j"))["runtimes"]
        candidates=[r for r in runtimes if r.get("isAvailable") and ".iOS-" in r["identifier"]]
        if not candidates:
            raise RuntimeError("no available iOS simulator runtime")
        runtime=max(candidates,key=lambda r:tuple(map(int,re.findall(r"\d+",r["version"]))))
        types=json.loads(cmd("xcrun","simctl","list","devicetypes","-j"))["devicetypes"]
        registered=json.loads(cmd("xcrun","simctl","list","devices","available","-j"))["devices"].get(runtime["identifier"],[])
        dtype=choose_device_type(types,runtime,registered)
        device=cmd("xcrun","simctl","create","QuantAI-CI-preview",dtype["identifier"],runtime["identifier"]).strip()
        if not re.fullmatch(r"[0-9A-Fa-f-]{36}",device):
            device=None
            raise RuntimeError("unexpected simulator identifier")
        result.update(runtime=runtime["version"],device_type=dtype["name"])
        cmd("xcrun","simctl","boot",device)
        cmd("xcrun","simctl","bootstatus",device,"-b",timeout=360)
        result["stages"].append("simulator_booted")
        print("Simulator booted",flush=True)
        cmd("xcrun","simctl","install",device,str(app.resolve()))
        result["stages"].append("preview_installed")
        cmd("xcrun","simctl","launch",device,APP_ID)
        result["stages"].append("preview_launched")
        print("Preview launched",flush=True)
        screenshot=out/"native-ios-home.png"
        started=time.monotonic()
        for _ in range(12):
            time.sleep(5)
            capture_home(device,screenshot,result)
            if "screenshot_captured" not in result["stages"]:
                result["stages"].append("screenshot_captured")
            lines=json.loads(cmd(str(ocr),str(screenshot),timeout=60))
            result["home_markers"]=markers(lines)
            print(f"Home marker attempt {_+1}: {result['home_markers']}",flush=True)
            if all(result["home_markers"].values()):
                result.update(passed=True,screenshot_sha256=hashlib.sha256(screenshot.read_bytes()).hexdigest(),startup_seconds=round(time.monotonic()-started,2))
                break
        if not result["passed"]:
            raise RuntimeError("simulator launched but expected synthetic home text was not recognized")
    except Exception as e:
        result["error"]=str(e)[:1200]
    finally:
        if ocr_temp:
            try:
                ocr_temp.cleanup()
            except OSError as e:
                result.update(passed=False,ocr_cleanup_error=type(e).__name__)
        if device:
            # Only this newly created CI simulator, never the user's devices.
            try:
                subprocess.run(["xcrun","simctl","shutdown",device],capture_output=True,check=False,timeout=60)
                delete=subprocess.run(["xcrun","simctl","delete",device],capture_output=True,check=False,timeout=60)
                result["simulator_cleanup"]="complete" if delete.returncode==0 else "delete_failed"
            except (OSError,subprocess.TimeoutExpired):
                result["simulator_cleanup"]="cleanup_unverified"
            if result["simulator_cleanup"]!="complete":
                result.update(passed=False,cleanup_error="CI-owned iOS simulator deletion not confirmed")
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
