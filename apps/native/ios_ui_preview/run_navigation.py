"""CI-only XCUITest: actual preview navigation, exact package assets and screenshot evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from patch_project import NAME, SCHEME, install
from PIL import Image

NATIVE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(NATIVE))
from android_runtime_smoke import screen_quality  # noqa: E402
from binary_receipt import check_ios  # noqa: E402
from ios_runtime_smoke import DEVICE_ID, choose_device_type, cleanup_owned_simulator, cmd  # noqa: E402
from stage import RECEIPT, STAGE, inventory  # noqa: E402

TEST=f"{NAME}/PreviewNavigationTests/testLocalNavigationAndResults"
LABELS=("home","guided","guided-result","return-home","project","project-result")


def summary_passed(summary):
    required={"totalTestCount":1,"passedTests":1,"failedTests":0,"skippedTests":0}
    return all(type(summary.get(key)) is int and summary[key]==value for key,value in required.items())


def exact_test_passed(tree):
    found=[]
    def walk(value):
        if isinstance(value,dict):
            identity=value.get("nodeIdentifier")
            if isinstance(identity,str) and identity.rstrip("()").endswith("PreviewNavigationTests/testLocalNavigationAndResults"):
                found.append(value.get("result"))
            for item in value.values():
                walk(item)
        elif isinstance(value,list):
            for item in value:
                walk(item)
    walk(tree)
    return found==["Passed"]


def screenshot_evidence(manifest, folder, out, *, diagnostic=False):
    """Admit named app attachments; diagnostic frames never count toward success."""
    labels=("lookup-failure",) if diagnostic else LABELS
    candidates={label:[] for label in labels}
    def walk(value):
        if isinstance(value,dict):
            name,file=value.get("suggestedHumanReadableName"),value.get("exportedFileName")
            if isinstance(name,str) and isinstance(file,str):
                for label in labels:
                    if re.fullmatch(r"quantai-native-"+re.escape(label)+r"(?:\.png|_[^/\\]+\.png)?",name):
                        candidates[label].append(file)
            for item in value.values():
                walk(item)
        elif isinstance(value,list):
            for item in value:
                walk(item)
    walk(manifest)
    if any(len(matches)>1 for matches in candidates.values()):
        raise ValueError("duplicated named XCUITest screenshot attachment")
    metadata=[]
    used=set()
    for label,files in candidates.items():
        if not files:
            continue
        name=files[0]
        path=folder/name
        if Path(name).name!=name or path.is_symlink() or not path.is_file() or name in used:
            raise ValueError("invalid or reused attachment file")
        used.add(name)
        if not 0<path.stat().st_size<=20*1024*1024:
            raise ValueError("attachment size outside bounded screenshot range")
        raw=path.read_bytes()
        with Image.open(path) as image:
            width,height=image.size
            if image.format!="PNG" or width<200 or height<300 or width*height>16_000_000:
                raise ValueError("unexpected screenshot format or dimensions")
        quality=screen_quality(raw,width,height)
        if not diagnostic and not quality["visible_content_pixels"]:
            raise ValueError("saved screenshot rejected by independent branded-content pixel gate")
        target=out/f"native-ios-ui-{label}.png"
        target.write_bytes(raw)
        metadata.append({"screen":label,"width":width,"height":height,
                         "sha256":hashlib.sha256(raw).hexdigest(),"quality":quality})
    return metadata


def xcode(args, timeout, *, interrupt_grace=45):
    # Stream Apple tooling output to CI. On a timed-out owned test process,
    # first request interruption so Xcode can finalize its result bundle.
    # Even a successful exit during grace does not convert timeout to a pass.
    with subprocess.Popen(args) as process:
        try:
            code=process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            interrupted=False
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                interrupted=True
            try:
                process.wait(timeout=interrupt_grace)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise RuntimeError(
                f"xcodebuild {args[-1]} exceeded {timeout}s; "
                f"owned process interrupt requested={interrupted}, final exit={process.returncode}"
            ) from exc
        if code:
            raise RuntimeError(f"xcodebuild {args[-1]} failed ({code})")


def run(project,derived,out):
    if platform.system()!="Darwin" or os.environ.get("GITHUB_ACTIONS")!="true" or os.environ.get("CI")!="true":
        raise RuntimeError("restricted to the hosted synthetic iOS CI preview")
    if project.resolve()!=(NATIVE/"ios"/"App"/"App.xcodeproj").resolve():
        raise ValueError("unexpected generated project location")
    temp=Path(os.environ["RUNNER_TEMP"]).resolve()
    if not derived.resolve().is_relative_to(temp) or not out.resolve().is_relative_to(temp):
        raise ValueError("derived data and receipts must stay in the owned CI temporary directory")
    receipt={"schema":"quantai-ios-navigation-xcuitest-v1","passed":False,
             "scope":"Actual iOS simulator app-owned accessibility actions and six nonblank screenshots of synthetic workflows only; no physical device, private files, screen-reader or release claim.",
             "stages":[],"test":TEST,"elapsed_seconds":{}}
    device=None
    try:
        receipt["project"]=install(project)
        receipt["stages"].append("test_target_generated")
        stage=json.loads(RECEIPT.read_text(encoding="utf-8"))
        if inventory(STAGE)!=stage["files"]:
            raise ValueError("source stage changed")
        receipt["stage_sha256"]=stage["sha256"]
        runtimes=json.loads(cmd("xcrun","simctl","list","runtimes","-j"))["runtimes"]
        runtime=max((r for r in runtimes if r.get("isAvailable") and ".iOS-" in r["identifier"]),
                    key=lambda r:tuple(map(int,re.findall(r"\d+",r["version"]))))
        types=json.loads(cmd("xcrun","simctl","list","devicetypes","-j"))["devicetypes"]
        registered=json.loads(cmd("xcrun","simctl","list","devices","available","-j"))["devices"].get(runtime["identifier"],[])
        dtype=choose_device_type(types,runtime,registered)
        device=cmd("xcrun","simctl","create","QuantAI-CI-navigation",dtype["identifier"],runtime["identifier"]).strip()
        if not DEVICE_ID.fullmatch(device):
            device=None
            raise RuntimeError("unexpected newly created simulator identifier")
        receipt.update(runtime=runtime["version"],device_type=dtype["name"])
        base=["xcodebuild","-project",str(project),"-scheme",SCHEME,"-sdk","iphonesimulator",
              "-configuration","Debug","-destination",f"id={device}","-derivedDataPath",str(derived),
              "-parallel-testing-enabled","NO","CODE_SIGNING_ALLOWED=NO","CODE_SIGNING_REQUIRED=NO"]
        # Build exact test target and verify the tested app payload before launch.
        build_start=time.monotonic()
        try:
            xcode([*base,"build-for-testing"],timeout=480)
        finally:
            receipt["elapsed_seconds"]["build_for_testing"]=round(time.monotonic()-build_start,3)
        app=derived/"Build"/"Products"/"Debug-iphonesimulator"/"App.app"
        receipt["bundle_before_test"]=check_ios(app,stage["files"])
        receipt["stages"].append("exact_test_app_compiled")
        boot_start=time.monotonic()
        try:
            cmd("xcrun","simctl","bootstatus",device,"-b",timeout=360)
        finally:
            receipt["elapsed_seconds"]["bootstatus"]=round(time.monotonic()-boot_start,3)
        receipt["stages"].append("owned_simulator_booted")
        with tempfile.TemporaryDirectory(prefix="quantai-ios-test-",dir=temp) as directory:
            root=Path(directory)
            result=root/"navigation.xcresult"
            try:
                test_start=time.monotonic()
                try:
                    # Actual hosted run reached three accepted attachments at test
                    # time 82.6s but was terminated by the 480s overall watchdog.
                    # Allow startup + AX UI journey + xcresult finalization.
                    xcode([*base,f"-only-testing:{TEST}","-resultBundlePath",str(result),"test-without-building"],timeout=1200)
                finally:
                    receipt["elapsed_seconds"]["test_without_building"]=round(time.monotonic()-test_start,3)
                receipt["stages"].append("xcode_test_command_succeeded")
                summary=json.loads(cmd("xcrun","xcresulttool","get","test-results","summary","--path",str(result)))
                receipt["test_counts"]={key:summary.get(key) for key in ("totalTestCount","passedTests","failedTests","skippedTests")}
                tree=json.loads(cmd("xcrun","xcresulttool","get","test-results","tests","--path",str(result)))
                if not summary_passed(summary) or not exact_test_passed(tree):
                    raise ValueError("exact single named route test did not pass")
                receipt["stages"].append("exact_named_test_passed")
            finally:
                if result.is_dir() and not (result/"Info.plist").is_file():
                    receipt["screenshot_error"]="Xcode did not finalize the result bundle Info.plist"
                elif result.is_dir():
                    # Export only synthetic app screenshot attachments, not raw logs.
                    attachments=root/"attachments"
                    attachments.mkdir()
                    try:
                        cmd("xcrun","xcresulttool","export","attachments","--path",str(result),"--output-path",str(attachments))
                        manifest=json.loads((attachments/"manifest.json").read_text(encoding="utf-8"))
                        receipt["screenshots"]=screenshot_evidence(manifest,attachments,out)
                        receipt["lookup_failure_diagnostics"]=screenshot_evidence(manifest,attachments,out,diagnostic=True)
                    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as exc:
                        receipt["screenshot_error"]=str(exc)[:500]
            if len(receipt.get("screenshots",[]))!=len(LABELS):
                raise ValueError("six independent nonblank app screenshot attachments are required")
        receipt["bundle_after_test"]=check_ios(app,stage["files"])
        if receipt["bundle_after_test"]!=receipt["bundle_before_test"]:
            raise ValueError("tested executable or packaged payload changed during test")
        receipt["passed"]=True
    except Exception as exc:
        receipt["error"]=str(exc)[:1000]
    finally:
        if device:
            receipt["simulator_cleanup"],receipt["simulator_cleanup_attempts"]=cleanup_owned_simulator(device)
            if receipt["simulator_cleanup"]!="complete":
                receipt["passed"]=False
                receipt["cleanup_error"]="CI-owned simulator deletion not confirmed"
    return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--derived",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    receipt=run(args.project.resolve(),args.derived.resolve(),args.out.resolve())
    raw=json.dumps(receipt,indent=2)+"\n"
    (args.out/"native-ios-navigation-receipt.json").write_text(raw,encoding="utf-8")
    print(raw,end="")
    return not receipt["passed"]


if __name__=="__main__":
    raise SystemExit(main())
