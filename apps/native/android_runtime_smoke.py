"""CI-only Android emulator, real accessibility-tree-selected taps and screenshots."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from PIL import Image

APP_ID = "org.quantai.research.preview"
AVD_NAME = "QuantAI-CI-preview"
SYSTEM_IMAGE = "system-images;android-35;default;x86_64"
SERIAL = "emulator-5556"
DUMP = "/sdcard/quantai-ci-window.xml"
PREFLIGHT_SAMPLE_SHA256 = "96a75c72733a9b43e86a996f0274ee5408fb0db49bc55a10068a8fbe1ed1093a"
PREFLIGHT_FILENAME = "quantai-ci-preflight.json"
PREFLIGHT_EMULATOR_PATH = "/sdcard/Download/" + PREFLIGHT_FILENAME
DOCUMENT_PACKAGES = frozenset(("com.android.documentsui","com.google.android.documentsui"))
RESOLVER_CLASSES = frozenset(("ResolverActivity","ChooserActivity"))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def normalized(text):
    return " ".join(text.casefold().split())


def nodes(xml):
    """Only nodes belonging to the synthetic preview; never unrelated OS content."""
    root = ET.fromstring(xml)
    return [node.attrib for node in root.iter("node") if node.get("package") == APP_ID]


def fixture_preflight_receipt(source):
    """Only the exact already bundled, generated redacted diagnostic is eligible."""
    token="export const PF_DEMOS="
    text=source.read_text(encoding="utf-8")
    require(text.count(token)==1,"unexpected generated preflight fixture source")
    examples,_=json.JSONDecoder().raw_decode(text.split(token,1)[1])
    raw,pin=examples[0]
    encoded=raw.encode("utf-8")
    require(pin==PREFLIGHT_SAMPLE_SHA256 and hashlib.sha256(encoded).hexdigest()==pin,
            "unexpected pinned public synthetic fixture")
    document=json.loads(raw)
    require(document["actual_native_validation_run"] is False and document["source_rights_verified"] is False
            and document["status"]=="preflight_ready_for_designated_native_validation",
            "unexpected synthetic preflight scope")
    return encoded


def picker_identity(activity_dump):
    """Admit only DocumentsUI's file picker or the Android resolver, never arbitrary apps."""
    resumed=[line for line in activity_dump.splitlines()
             if "topResumedActivity" in line or "mResumedActivity" in line]
    components=set()
    for line in resumed:
        match=re.search(r"\bu\d+\s+([A-Za-z0-9_.]+)/([A-Za-z0-9_.$]+)",line)
        if match:
            components.add(match.groups())
        elif not re.search(r"\bnull\s*$",line):
            return None
    if len(components)!=1:
        return None
    package,component=next(iter(components))
    name=component.rsplit(".",1)[-1]
    if package in DOCUMENT_PACKAGES and name=="PickActivity":
        return ("documents",package)
    if package=="android" and name in RESOLVER_CLASSES:
        return ("resolver",package)
    return None


def picker_nodes(xml,identity):
    """Extract only the specifically admitted system picker's synthetic control tree."""
    require(identity is not None,"unrecognized native file picker")
    role,package=identity
    require((role=="documents" and package in DOCUMENT_PACKAGES) or (role=="resolver" and package=="android"),
            "unrecognized native file picker package")
    root=ET.fromstring(xml)
    return [node.attrib for node in root.iter("node") if node.get("package")==package]


def picker_control(items,labels):
    """An exact visible label only; ambiguity stops the test instead of guessing."""
    if isinstance(labels,str):
        labels=(labels,)
    matches=[]
    for label in labels:
        matches.extend(node for node in match_nodes(items,label) if node.get("enabled")!="false")
    # De-duplicate the same node matching both its text and content-description alias.
    unique={id(node):node for node in matches}
    eligible=list(unique.values())
    clickable=[node for node in eligible if node.get("clickable")=="true"]
    chose=clickable or eligible
    if len(chose)>1:
        raise RuntimeError("ambiguous native file-picker control")
    return chose[0] if chose else None


def pin_edit_control(items):
    """Actual visible labelled Android WebView edit field, not a guessed tap."""
    fields=[node for node in items if node.get("class")=="android.widget.EditText"
            and node.get("enabled")!="false" and bounds(node)]
    labeled=[node for node in fields if match_nodes([node],"Expected file SHA-256")]
    if len(labeled)==1:
        return labeled[0]
    if len(labeled)>1 or len(fields)>1:
        raise RuntimeError("ambiguous preview receipt pin edit field")
    labels=match_nodes(items,"Separately supplied expected SHA-256")
    progress=[node for node in items if bounds(node) and
              any(re.match(r"\d{1,2} of 64 SHA-256 characters entered\.",node.get(k,""))
                  for k in ("text","content-desc"))]
    if len(fields)!=1 or len(labels)>1 or len(progress)>1:
        return None
    left,top,right,bottom=bounds(fields[0])
    # The exact label or new app-rendered progress caption above the sole
    # editable input must spatially associate with that control.
    for label in [*labels,*progress]:
        lx,ly,rx,ry=bounds(label)
        overlap=max(0,min(right,rx)-max(left,lx))
        if overlap>0 and top>=ly and top-ry<=2*(bottom-top):
            return fields[0]
    return None


def ready_preview_action(items,label):
    """Only an enabled, uniquely identified owned action, never its disabled label."""
    matches=[node for node in match_nodes(items,label)
             if node.get("enabled")=="true" and
             (node.get("clickable")=="true" or node.get("class")=="android.widget.Button")]
    if len(matches)>1:
        raise RuntimeError("ambiguous enabled preview action")
    return matches[0] if matches else None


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


def screen_quality(png, width, height):
    """Coarse pixel gate for this branded dark preview, not OCR or contrast certification."""
    with Image.open(io.BytesIO(png)) as image:
        require(image.format == "PNG" and image.size == (width, height),"unexpected native screenshot format/dimensions")
        # Exclude status/navigation bars and side borders; require actual content contrast.
        core=image.convert("RGB").crop((width//20,height//10,width-width//20,height-height//10))
        sample=core.resize((144,256),Image.Resampling.BOX)
        pixels=list(sample.get_flattened_data())
    count=len(pixels)
    palette=Counter(tuple(channel//16 for channel in rgb) for rgb in pixels)
    dark=sum(max(rgb)<80 for rgb in pixels)/count
    light=sum(max(rgb)>130 for rgb in pixels)/count
    dominant=max(palette.values())/count
    # The original 72x128 sample averaged away thin, legible text on an actual
    # project result. Double both spatial dimensions, retain identical numerical
    # thresholds, and continue requiring fresh owned markers around capture.
    visible=len(palette)>=12 and dark>=.5 and light>=.004 and dominant<=.92
    return {"visible_content_pixels":visible,"sample_grid":[144,256],"sample_palette_bins":len(palette),"dark_fraction":round(dark,6),
            "light_fraction":round(light,6),"dominant_bin_fraction":round(dominant,6)}


def foreground_state(activity_dump):
    """Return only the ownership class of resumed activity, not other package names."""
    lines=[line for line in activity_dump.splitlines() if "topResumedActivity" in line or "mResumedActivity" in line]
    if not lines:
        return "unknown"
    if any(re.search(r"(?<![\w.])"+re.escape(APP_ID)+r"/",line) for line in lines):
        return "preview"
    return "other"


def command(args, env, timeout=90, input_text=None, binary=False):
    result = subprocess.run([str(x) for x in args], env=env, input=input_text, capture_output=True,
                            text=not binary, check=False, timeout=timeout)
    if result.returncode:
        detail = result.stderr if not binary else result.stderr.decode(errors="replace")
        raise RuntimeError(f"{Path(args[0]).name} {args[1] if len(args)>1 else ''} failed ({result.returncode}): {detail[-300:]}")
    return result.stdout


def fresh_accessibility_dump(call):
    """Never consume an older XML dump after a silent UIAutomator failure."""
    call("shell", "rm", "-f", DUMP, timeout=10)
    output = call("shell", "uiautomator", "dump", DUMP, timeout=35)
    # UIAutomator has returned exit 0 even when its textual output describes an error.
    # A fresh file alone is necessary, not sufficient: require its completion marker.
    reported = [line.strip() for line in output.splitlines() if line.strip()]
    require(len(reported) == 1 and
            re.fullmatch(r"UI hier(?:chary|archy) dumped to: " + re.escape(DUMP), reported[0]) is not None,
            "UIAutomator did not confirm a fresh accessibility dump")
    return call("exec-out", "cat", DUMP, timeout=10)


def label_diagnostic(items, labels):
    """Bounded structural evidence for failed owned marker lookup; no raw node text."""
    owned = [node for node in items if node.get("package") == APP_ID and bounds(node)]
    return {"owned_visible_nodes": len(owned),
            "owned_clickable_nodes": sum(node.get("clickable") == "true" for node in owned),
            "labels": [{"exact": len(match_nodes(owned, label)),
                        "containing": len(match_nodes(owned, label, exact=False)),
                        "exact_clickable": sum(node.get("clickable") == "true"
                                               for node in match_nodes(owned, label))}
                       for label in labels[:5]]}


def run(apk: Path, out: Path, exercise_local_receipt=False):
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
    def dump_raw():
        return fresh_accessibility_dump(call)
    def dump():
        return nodes(dump_raw())
    def find(label,exact=True,scroll=False):
        labels=(label,) if isinstance(label,str) else tuple(label)
        deadline=time.monotonic()+55
        last_error=None
        last_diagnostic=None
        scrolls=0
        while time.monotonic()<deadline:
            try:
                items=dump()
                for item in labels:
                    matches=match_nodes(items,item,exact)
                    if matches:
                        return matches[0]
                last_diagnostic=label_diagnostic(items, labels)
                if scroll and scrolls<4 and items and foreground()!="other":
                    start,end=(.28,.76) if scroll=="up" else (.76,.28)
                    call("shell","input","swipe",str(width//2),str(int(height*start)),str(width//2),str(int(height*end)),"450")
                    scrolls+=1
            except (RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as error:
                last_error=type(error).__name__
            time.sleep(1.2)
        result["failed_label_lookup"]={"labels":list(labels)[:5], "last_dump_error":last_error,
                                       "last_valid_tree":last_diagnostic}
        raise RuntimeError(f"visible preview label not found: {label}; last dump error={last_error}")
    def tap(label,exact=True,scroll=False):
        x1,y1,x2,y2=bounds(find(label,exact,scroll))
        x,y=(x1+x2)//2,(y1+y2)//2
        require(0<x<width and 0<y<height,"accessibility tap outside emulator screen")
        require(foreground()!="other","refusing tap outside preview foreground")
        call("shell","input","tap",str(x),str(y))
        return [x,y]
    def foreground():
        try:
            return foreground_state(call("shell","dumpsys","activity","activities",timeout=15))
        except (RuntimeError,subprocess.TimeoutExpired):
            return "unknown"
    def capture(label,marker,exact=True,scroll=False):
        node=find(marker,exact,scroll)
        # Accessibility can describe content before the compositor draws it. Do not
        # count an all-white/black screenshot as rendered; retain the first rejection.
        rejected=[]
        for attempt in range(1,9):
            png=call("exec-out","screencap","-p",binary=True,timeout=15)
            quality=screen_quality(png,width,height)
            digest=hashlib.sha256(png).hexdigest()
            if quality["visible_content_pixels"]:
                try:
                    items=dump()
                    labels=(marker,) if isinstance(marker,str) else tuple(marker)
                    fresh=[node for label in labels for node in match_nodes(items,label,exact)]
                    owner=foreground()
                    if fresh and owner!="other":
                        path=out/f"native-android-{label}.png"
                        path.write_bytes(png)
                        result["checks"].append({"screen":label,"marker":marker,"marker_bounds":bounds(fresh[0]),"screenshot_sha256":digest,
                                                 "frame_attempts":attempt,"pixel_gate":quality,"rejected_frames":rejected})
                        return
                    quality={**quality,"post_capture_marker_present":bool(fresh),"foreground":owner}
                except (RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as error:
                    # Pixels alone never qualify. Retain this frame as rejected and
                    # obtain an actual fresh owned tree on the next bounded attempt.
                    quality={**quality,"post_capture_marker_present":False,
                             "post_capture_dump_error":type(error).__name__}
            rejected.append({"attempt":attempt,"sha256":digest,**quality})
            if attempt==1:
                (out/f"native-android-{label}-rejected-first.png").write_bytes(png)
            time.sleep(.6)
        (out/f"native-android-{label}-rejected-last.png").write_bytes(png)
        result["failed_frame_check"]={"screen":label,"marker":marker,"marker_bounds":bounds(node),"rejected_frames":rejected}
        raise RuntimeError(f"no verified nonblank owned preview frame: {label}")
    def current_picker():
        return picker_identity(call("shell","dumpsys","activity","activities",timeout=15))
    def wait_picker(roles=("documents","resolver")):
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            identity=current_picker()
            if identity and identity[0] in roles:
                return identity
            time.sleep(1)
        raise RuntimeError("expected Android system document picker did not open")
    def tap_picker(labels,identity,required=True,seconds=18):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            require(current_picker()==identity,"system picker ownership changed")
            control=picker_control(picker_nodes(dump_raw(),identity),labels)
            if control:
                left,top,right,bottom=bounds(control)
                x,y=(left+right)//2,(top+bottom)//2
                require(0<x<width and 0<y<height,"picker tap outside emulator screen")
                require(current_picker()==identity,"system picker ownership changed before tap")
                call("shell","input","tap",str(x),str(y))
                return True
            time.sleep(.9)
        if required:
            raise RuntimeError("expected unique documents picker control not found")
        return False
    def local_receipt_journey():
        # Exact checked-in, publicly bundled redacted generated receipt. Never
        # operate on or enumerate a user's files; the only device is new CI AVD.
        gate=result["local_receipt_gate"]={"passed":False,"stages":[],"fixture_sha256":PREFLIGHT_SAMPLE_SHA256}
        source=Path(__file__).resolve().parent.parent/"web"/"src"/"lib"/"sourcePreflightReview.ts"
        raw=fixture_preflight_receipt(source)
        fixture_path=Path(temp.name)/PREFLIGHT_FILENAME
        fixture_path.write_bytes(raw)
        call("shell","mkdir","-p","/sdcard/Download")
        call("push",str(fixture_path),PREFLIGHT_EMULATOR_PATH)
        require(call("exec-out","cat",PREFLIGHT_EMULATOR_PATH,binary=True,timeout=15)==raw,
                "synthetic picker fixture bytes changed in emulator")
        gate["stages"].append("exact_generated_fixture_staged")
        # Reuse actual OS Back to reach the home route, not a forced WebView URL.
        require(foreground()=="preview","preview not foreground before local file journey")
        call("shell","input","keyevent","KEYCODE_BACK")
        capture("local-receipt-home","From research to",exact=False,scroll="up")
        tap("Review source preflight",scroll=True)
        capture("local-receipt-preflight","Source Preflight Review")
        tap(("Choose or drop redacted native preflight JSON","Choose File"),scroll=True)
        identity=wait_picker()
        if identity[0]=="resolver":
            tap_picker("Files",identity)
            identity=wait_picker(("documents",))
        gate["picker_package"]=identity[1]
        gate["stages"].append("system_document_picker_opened")
        # Recent may show the exact file. Otherwise use the actual navigation
        # control and Downloads root, never another file or a forced content URI.
        if not tap_picker(PREFLIGHT_FILENAME,identity,required=False,seconds=5):
            tap_picker(("Show roots","Open navigation drawer"),identity)
            tap_picker("Downloads",identity)
            tap_picker(PREFLIGHT_FILENAME,identity)
        capture("local-receipt-selected",("Receipt selected","Receipt selected (256 KiB max)"),exact=True,scroll=True)
        gate["stages"].append("exact_file_selected_from_system_picker")
        deadline=time.monotonic()+45
        attempts=0
        field=None
        while time.monotonic()<deadline:
            field=pin_edit_control(dump())
            if field:
                break
            if attempts<4 and foreground()=="preview":
                call("shell","input","swipe",str(width//2),str(int(height*.76)),str(width//2),str(int(height*.28)),"450")
                attempts+=1
            time.sleep(.7)
        require(field is not None,"unique visibly labelled receipt pin edit field not found")
        left,top,right,bottom=bounds(field)
        x,y=(left+right)//2,(top+bottom)//2
        require(0<x<width and 0<y<height and foreground()=="preview","receipt pin tap outside owned preview")
        call("shell","input","tap",str(x),str(y))
        gate["pin_edit_class"]=field["class"]
        gate["pin_edit_bounds"]=[left,top,right,bottom]
        # Enter a bounded synthetic pin in chunks, with real React-rendered
        # progress after every chunk. This catches truncated native input or a
        # control that received keystrokes without updating its app state.
        find("0 of 64 SHA-256 characters entered",exact=False)
        for end in (16,32,48,64):
            require(foreground()=="preview","preview lost foreground during pin entry")
            call("shell","input","text",PREFLIGHT_SAMPLE_SHA256[end-16:end])
            find(f"{end} of 64 SHA-256 characters entered",exact=False)
            gate.setdefault("observed_pin_lengths",[]).append(end)
        find("Format accepted; match not verified.",exact=False)
        # Only dismiss an observed open emulator IME, not a real Back on the app.
        ime=call("shell","dumpsys","input_method",timeout=15)
        if re.search(r"\b(?:mInputShown|isInputShown)=true\b",ime):
            call("shell","input","keyevent","KEYCODE_BACK")
        require(foreground()=="preview","preview not foreground after file selection")
        # Some WebView accessibility versions omit the edit value. If exposed,
        # it must match exactly. The actual successful pin-matched receipt review
        # below is the independent evidence of correct entered bytes.
        visible_pins=[node.get("text","") for node in dump() if node.get("class")=="android.widget.EditText"
                      and re.fullmatch(r"[0-9a-f]{64}",node.get("text",""))]
        require(not visible_pins or visible_pins==[PREFLIGHT_SAMPLE_SHA256],"visible synthetic pin value mismatch")
        gate["pin_value_visible_in_accessibility"]=bool(visible_pins)
        gate["stages"].append("separately_known_fixture_pin_entered")
        # A disabled label is not an action. Require the exact enabled UI control
        # after the visible length and format checks, then perform the real tap.
        review=None
        deadline=time.monotonic()+45
        scrolls=0
        while time.monotonic()<deadline:
            require(foreground()=="preview","preview lost foreground before review")
            review=ready_preview_action(dump(),"Review native receipt")
            if review is not None:
                break
            if scrolls<4:
                call("shell","input","swipe",str(width//2),str(int(height*.76)),str(width//2),str(int(height*.28)),"450")
                scrolls+=1
            time.sleep(.7)
        require(review is not None,"enabled native receipt review action not found")
        left,top,right,bottom=bounds(review)
        x,y=(left+right)//2,(top+bottom)//2
        require(0<x<width and 0<y<height and foreground()=="preview","review tap outside owned preview")
        call("shell","input","tap",str(x),str(y))
        gate["stages"].append("enabled_review_action_tapped")
        capture("local-receipt-reviewed","Receipt reviewed locally; original source not recomputed.",exact=False,scroll=True)
        find("Supplied file pin matched. Independence not established.",exact=False,scroll=True)
        gate["stages"].append("local_receipt_review_confirmed")
        tap("Clear / cancel",scroll="up")
        capture("local-receipt-cleared","No receipt selected",exact=False,scroll="up")
        items=dump()
        require(not match_nodes(items,"Receipt reviewed locally; original source not recomputed.",exact=False),
                "local receipt result still present after clear")
        find("Generated parser-ready example",scroll="up")
        gate["stages"].append("local_result_cleared")
        gate["passed"]=True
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
            result["before_native_back_foreground"]=foreground()
            call("shell","input","keyevent","KEYCODE_BACK")
            time.sleep(.5)
            result["after_native_back_foreground"]=foreground()
            capture("back-home","From research to",exact=False,scroll="up")
            point=tap("Validate local files",scroll=True)
            capture("project","Project Launcher")
            result["checks"][-1]["tap_from_previous"]=point
            point=tap("Run generated examples",scroll=True)
            capture("project-result","Generated sample identity confirmed",exact=False,scroll=True)
            result["checks"][-1]["tap_from_previous"]=point
            result["navigation_passed"]=True
            if exercise_local_receipt:
                local_receipt_journey()
            result["passed"]=True
    except Exception as error:
        result["error"]=str(error)[:900]
        if "preview_launched" in result["stages"]:
            # The CI-owned simulator has no real accounts or user data. Keep a
            # failure frame and ownership classification; never claim it is the app.
            result["failure_foreground"]=foreground()
            try:
                png=call("exec-out","screencap","-p",binary=True,timeout=15)
                if png.startswith(b"\x89PNG\r\n\x1a\n"):
                    (out/"native-android-failure.png").write_bytes(png)
                    result["failure_screenshot_sha256"]=hashlib.sha256(png).hexdigest()
            except Exception:
                result["failure_screenshot_unavailable"]=True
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
    parser.add_argument("--exercise-local-receipt",action="store_true",help="After synthetic navigation, use the actual Android file picker for a pinned generated receipt.")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    result=run(args.apk,args.out,args.exercise_local_receipt)
    raw=json.dumps(result,indent=2)+"\n"
    (args.out/"native-android-runtime-receipt.json").write_text(raw,encoding="utf-8")
    print(raw,end="")
    return not result["passed"]


if __name__=="__main__":
    raise SystemExit(main())
