"""CI-only Android emulator, real accessibility-tree-selected taps and screenshots."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

APP_ID = "org.quantai.research.preview"
AVD_NAME = "QuantAI-CI-preview"
SYSTEM_IMAGE = "system-images;android-35;default;x86_64"
SERIAL = "emulator-5556"
DUMP = "/sdcard/quantai-ci-window.xml"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def normalized(text):
    return " ".join(text.casefold().split())


def nodes(xml):
    """Only nodes belonging to the synthetic preview; never unrelated OS content."""
    root = ET.fromstring(xml)
    return [node.attrib for node in root.iter("node") if node.get("package") == APP_ID]


def bounds(node):
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", ""))
    if not match:
        return None
    x1, y1, x2, y2 = map(int, match.groups())
    return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None


def match_nodes(items, label, exact=True):
    target = normalized(label)
    candidates = []
    for node in items:
        labels = [normalized(node.get(key, "")) for key in ("text", "content-desc")]
        if (target in labels if exact else any(target in item for item in labels)) and bounds(node):
            candidates.append(node)
    # Prefer an actual clickable accessibility node, then the smallest visible label box.
    return sorted(candidates, key=lambda n: (n.get("clickable") != "true", (bounds(n)[2]-bounds(n)[0])*(bounds(n)[3]-bounds(n)[1])))


def command(args, env, timeout=90, input_text=None, binary=False):
    result = subprocess.run([str(x) for x in args], env=env, input=input_text, capture_output=True,
                            text=not binary, check=False, timeout=timeout)
    if result.returncode:
        detail = result.stderr if not binary else result.stderr.decode(errors="replace")
        raise RuntimeError(f"{Path(args[0]).name} {args[1] if len(args)>1 else ''} failed ({result.returncode}): {detail[-300:]}")
    return result.stdout


def run(apk: Path, out: Path):
    require(platform.system() == "Linux" and os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("CI") == "true",
            "Android runtime smoke only runs on the disposable hosted Linux CI VM")
    require(apk.is_file(),"missing compiled Android APK")
    sdk=Path(os.environ["ANDROID_HOME"])
    env={**os.environ}
    adb=sdk/"platform-tools/adb"
    avd=sdk/"cmdline-tools/latest/bin/avdmanager"
    emulator=sdk/"emulator/emulator"
    result={"schema":"quantai-android-runtime-smoke-v1","passed":False,"scope":"Actual isolated Android 15/API35 emulator with synthetic app inputs; no physical device, release signing, billing, or OS network privacy claim.","stages":[],"checks":[]}
    process=None
    created=False
    temp=None
    def call(*args,timeout=90,binary=False):
        return command([adb,"-s",SERIAL,*args],env,timeout=timeout,binary=binary)
    def dump():
        call("shell","uiautomator","dump",DUMP,timeout=35)
        return nodes(call("exec-out","cat",DUMP,timeout=10))
    def find(label,exact=True,scroll=False):
        labels=(label,) if isinstance(label,str) else tuple(label)
        deadline=time.monotonic()+55
        last_error=None
        scrolls=0
        while time.monotonic()<deadline:
            try:
                items=dump()
                for item in labels:
                    matches=match_nodes(items,item,exact)
                    if matches:
                        return matches[0]
                if scroll and scrolls<4:
                    call("shell","input","swipe",str(width//2),str(int(height*.76)),str(width//2),str(int(height*.28)),"450")
                    scrolls+=1
            except (RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as error:
                last_error=type(error).__name__
            time.sleep(1.2)
        raise RuntimeError(f"visible preview label not found: {label}; last dump error={last_error}")
    def tap(label,exact=True,scroll=False):
        x1,y1,x2,y2=bounds(find(label,exact,scroll))
        x,y=(x1+x2)//2,(y1+y2)//2
        require(0<x<width and 0<y<height,"accessibility tap outside emulator screen")
        call("shell","input","tap",str(x),str(y))
        return [x,y]
    def capture(label,marker,exact=True,scroll=False):
        node=find(marker,exact,scroll)
        png=call("exec-out","screencap","-p",binary=True,timeout=15)
        require(png.startswith(b"\x89PNG\r\n\x1a\n"),"invalid native screenshot")
        path=out/f"native-android-{label}.png"
        path.write_bytes(png)
        result["checks"].append({"screen":label,"marker":marker,"marker_bounds":bounds(node),"screenshot_sha256":hashlib.sha256(png).hexdigest()})
    try:
        require(all(p.is_file() for p in (adb,avd,emulator)),"official Android SDK emulator/tools missing")
        require(Path("/dev/kvm").exists() and os.access("/dev/kvm",os.R_OK|os.W_OK),"hardware acceleration unavailable")
        result["emulator_version"]=command([emulator,"-version"],env).splitlines()[:1]
        properties=sdk/"system-images/android-35/default/x86_64/source.properties"
        require(properties.is_file(),"official pinned API35 image not installed")
        result["image_revision"]=[line for line in properties.read_text().splitlines() if line.partition("=")[0].strip()=="Pkg.Revision"]
        current=command([adb,"devices"],env).splitlines()
        require(not any(line.strip() for line in current[1:]),"refusing to operate when any preexisting device is connected")
        temp=tempfile.TemporaryDirectory(prefix="quantai-android-avd-")
        env["ANDROID_AVD_HOME"]=str(Path(temp.name)/"avds")
        Path(env["ANDROID_AVD_HOME"]).mkdir()
        command([avd,"create","avd","--name",AVD_NAME,"--package",SYSTEM_IMAGE,"--device","pixel_7"],env,input_text="no\n",timeout=90)
        created=True
        result["stages"].append("avd_created")
        with (Path(temp.name)/"emulator.log").open("wb") as stream:
            process=subprocess.Popen([str(emulator),"-avd",AVD_NAME,"-port","5556","-no-window","-no-audio","-no-boot-anim","-no-snapshot","-accel","on","-gpu","swiftshader"],env=env,stdout=stream,stderr=subprocess.STDOUT)
            call("wait-for-device",timeout=180)
            deadline=time.monotonic()+240
            while time.monotonic()<deadline:
                require(process.poll() is None,"Android emulator exited before boot")
                try:
                    if call("shell","getprop","sys.boot_completed",timeout=15).strip()=="1":
                        break
                except (RuntimeError,subprocess.TimeoutExpired):
                    pass
                time.sleep(2)
            else:
                raise RuntimeError("Android emulator boot exceeded bound")
            require(call("shell","getprop","ro.kernel.qemu").strip()=="1" and call("shell","getprop","ro.build.version.sdk").strip()=="35","unexpected emulator/API identity")
            result["stages"].append("emulator_booted")
            result["api_level"]=35
            result["webview_provider"]=call("shell","dumpsys","webviewupdate").splitlines()[0:3]
            call("shell","input","keyevent","KEYCODE_WAKEUP")
            call("shell","wm","dismiss-keyguard")
            sizes=re.findall(r"(?:Physical|Override) size: (\d+)x(\d+)",call("shell","wm","size"))
            require(bool(sizes),"cannot establish emulator display bounds")
            width,height=map(int,sizes[-1])
            result["display_pixels"]=[width,height]
            require("Success" in call("install",str(apk.resolve()),timeout=90),"APK install was not confirmed")
            result["stages"].append("preview_installed")
            launch=call("shell","am","start","-W","-n",APP_ID+"/.MainActivity",timeout=60)
            require("Status: ok" in launch,"Android activity launch not confirmed")
            result["stages"].append("preview_launched")
            capture("home","From research to",exact=False)
            result["checks"][-1]["navigation_label_bounds"]=bounds(find(("Browse tools","Toggle navigation")))
            point=tap("Start guided rehearsal")
            capture("guided","Guided Rehearsal")
            result["checks"][-1]["tap_from_previous"]=point
            point=tap("Run next step",scroll=True)
            capture("guided-result","1 of 10 steps executed",exact=False,scroll=True)
            result["checks"][-1]["tap_from_previous"]=point
            # Actual native OS back navigation rather than forcing a URL in WebView.
            call("shell","input","keyevent","KEYCODE_BACK")
            capture("back-home","From research to",exact=False)
            point=tap("Validate local files",scroll=True)
            capture("project","Project Launcher")
            result["checks"][-1]["tap_from_previous"]=point
            point=tap("Run generated examples",scroll=True)
            capture("project-result","Generated sample identity confirmed",exact=False,scroll=True)
            result["checks"][-1]["tap_from_previous"]=point
            result["passed"]=True
    except Exception as error:
        result["error"]=str(error)[:900]
    finally:
        if process:
            # This serial was absent initially and only the new CI emulator was created.
            try:
                call("emu","kill",timeout=15)
            except Exception:
                pass
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
        if created and temp:
            try:
                command([avd,"delete","avd","--name",AVD_NAME],env,timeout=30)
            except Exception as error:
                result["cleanup_warning"]=str(error)[:300]
                result["passed"]=False
        if temp:
            try:
                temp.cleanup()
            except OSError as error:
                result["cleanup_warning"]=type(error).__name__
            result["emulator_cleanup"]="complete" if not Path(temp.name).exists() else "incomplete"
            if result["emulator_cleanup"]!="complete":
                result["passed"]=False
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apk",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    result=run(args.apk,args.out)
    raw=json.dumps(result,indent=2)+"\n"
    (args.out/"native-android-runtime-receipt.json").write_text(raw,encoding="utf-8")
    print(raw,end="")
    return not result["passed"]


if __name__=="__main__":
    raise SystemExit(main())
