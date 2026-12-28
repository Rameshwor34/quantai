"""Independently check the pinned native debug receipt ZIPs and image-pixel gates.

No archive extraction, app execution or release/signature certification. The
reported navigation actions and OCR markers are receipt assertions; this tool
recomputes the artifact, PNG and pixel-gate evidence, not those UI actions.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import stat
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath

from PIL import Image

HEX = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
MAX_ENTRY = 8 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_JSON = 512 * 1024
RUNTIME = "quantai-native-runtime/"
WINDOWS_SCREENS = ("home","guided","guided-result","return-home","project","project-result","directory-guided")
ANDROID_SCREENS = ("home","guided","guided-result","back-home","project","project-result","local-receipt-home",
                   "local-receipt-preflight","local-receipt-selected","local-receipt-reviewed","local-receipt-cleared")
IOS_SCREENS = ("home","guided","guided-result","return-home","project","project-result")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned_zip(path: Path, expected: str) -> zipfile.ZipFile:
    require(HEX.fullmatch(expected) is not None and path.is_file() and not path.is_symlink(),
            "invalid independently pinned artifact")
    # Digest and parse the same bounded in-memory ZIP bytes; no path replacement or extraction.
    require(0<path.stat().st_size<=MAX_TOTAL,"artifact too large")
    with path.open("rb") as stream:
        raw=stream.read(MAX_TOTAL+1)
    require(0<len(raw)<=MAX_TOTAL and digest(raw)==expected,"artifact ZIP digest mismatch")
    archive=zipfile.ZipFile(io.BytesIO(raw))
    try:
        names=set()
        total=0
        for e in archive.infolist():
            n=e.filename
            require(n not in names and n and "\\" not in n and not PurePosixPath(n).is_absolute()
                    and all(v not in ("",".","..") for v in n.split("/")),
                    "duplicate or unsafe artifact path")
            require(not e.is_dir() and not stat.S_ISLNK(e.external_attr>>16) and not e.flag_bits&1,
                    "unexpected directory, symlink or encrypted artifact entry")
            require(0<=e.file_size<=MAX_ENTRY,"oversized artifact member")
            total+=e.file_size
            require(total<=MAX_TOTAL,"oversized uncompressed artifact")
            names.add(n)
        return archive
    except BaseException:
        archive.close()
        raise


def read_json(archive,name):
    info=archive.getinfo(name)
    require(info.file_size<=MAX_JSON,"oversized native receipt")
    raw=archive.read(info)
    def unique(pairs):
        out={}
        for k,v in pairs:
            require(k not in out,"duplicate native receipt key")
            out[k]=v
        return out
    def bad_constant(_value):
        raise ValueError("nonfinite native receipt value")
    result=json.loads(raw,object_pairs_hook=unique,parse_constant=bad_constant)
    require(type(result) is dict,"native receipt must be object")
    return result,digest(raw)


def check_compiled_policy_receipt(platform, policy):
    """Check claims in a compiled metadata receipt, never reparse unavailable binaries."""
    require(type(policy) is dict,"invalid compiled package policy receipt")
    app_id="org.quantai.research.preview"
    def pin(key):
        require(isinstance(policy.get(key),str) and HEX.fullmatch(policy[key]),
                "missing compiled metadata digest: "+key)
    if platform=="android":
        for key in ("binary_manifest_sha256","decoded_manifest_sha256","decoder_launcher_sha256"):
            pin(key)
        require(policy.get("package")==app_id and policy.get("min_sdk")==26 and policy.get("target_sdk")==37
                and policy.get("permissions")==["android.permission.INTERNET",app_id+".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"]
                and policy.get("self_receiver_permission_protection")=="signature"
                and policy.get("backup_allowed") is False and policy.get("cleartext_allowed") is False,
                "compiled Android policy receipt is inconsistent")
        inventory=policy.get("component_inventory")
        exported=policy.get("exported_components")
        require(type(inventory) is list and type(exported) is list and all(type(x) is dict for x in inventory+exported),
                "invalid Android component inventory")
        require([x for x in inventory if x.get("exported") is True]==exported
                and all(x.get("exported") is False for x in inventory if x.get("type")=="provider")
                and sum(x.get("type")=="activity" and x.get("name")==app_id+".MainActivity" for x in exported)==1,
                "inconsistent Android exported-component receipt")
        for x in exported:
            require((x.get("type")=="activity" and x.get("name")==app_id+".MainActivity")
                    or (x.get("type")=="receiver" and x.get("name")=="androidx.profileinstaller.ProfileInstallReceiver"
                        and x.get("permission")=="android.permission.DUMP"),
                    "unexpected Android exported component in receipt")
    elif platform=="ios":
        pin("info_plist_sha256")
        require(policy.get("bundle_identifier")==app_id and policy.get("display_name")=="QuantAI Research"
                and policy.get("platform")=="iPhoneSimulator" and policy.get("usage_description_keys")==[]
                and policy.get("transport_security_exceptions") is False and policy.get("background_modes")==[]
                and policy.get("custom_url_types")==[] and policy.get("file_sharing") is False
                and policy.get("opening_documents_in_place") is False,"compiled iOS policy receipt is inconsistent")
    elif platform=="windows":
        value=policy.get("dll_characteristics_hex")
        require(type(value) is str and re.fullmatch(r"0x[0-9a-f]{4}",value) is not None
                and policy.get("machine")=="x86_64" and policy.get("optional_header")=="PE32+",
                "invalid Windows PE metadata receipt")
        bits=int(value,16)
        require(bits&0x40 and bits&0x100,"Windows policy receipt lacks required flags")
        for name,flag in (("dynamic_base",0x40),("nx_compatible",0x100),("high_entropy_va",0x20),("guard_cf_flag",0x4000)):
            require(policy.get(name) is bool(bits&flag),"inconsistent PE characteristics flag: "+name)
    else:
        raise ValueError("unknown compiled package platform")
    return {"consistent_with_declared_gate":True,"binary_metadata_independently_reparsed":False}


def verify_build(archive,platform):
    build,sha=read_json(archive,"quantai-native-debug.json")
    require(build.get("schema")=="quantai-native-debug-build-v1" and build.get("platform")==platform
            and isinstance(build.get("stage_sha256"),str) and HEX.fullmatch(build["stage_sha256"]),
            "wrong native debug build schema/platform/stage")
    result=build.get("result")
    require(type(result) is dict,"missing debug build result")
    binary=result.get("executable") if platform=="ios" else result
    require(type(binary) is dict and type(binary.get("bytes")) is int and binary["bytes"]>0
            and isinstance(binary.get("sha256"),str) and HEX.fullmatch(binary["sha256"]),
            "missing compiled binary identity")
    if platform in ("ios","android"):
        require(type(result.get("exact_frontend_files")) is int and result["exact_frontend_files"]>0,
                "missing compiled frontend file count")
    policy=check_compiled_policy_receipt(platform,result["compiled_package_policy"]) if "compiled_package_policy" in result else None
    return {"build_receipt_sha256":sha,"build_receipt":build,
            "compiled_policy_receipt_present":"compiled_package_policy" in result,
            "compiled_policy_receipt_consistency":policy,
            "compiled_binary_not_available_for_metadata_reparse":True}


def read_png(archive,name,expected_digest,dimensions):
    raw=archive.read(name)
    require(isinstance(expected_digest,str) and HEX.fullmatch(expected_digest) and digest(raw)==expected_digest,
            "native PNG digest mismatch")
    with Image.open(io.BytesIO(raw)) as image:
        width,height=image.size
        require(image.format=="PNG" and 0<width<=4096 and 0<height<=4096
                and list(image.size)==list(dimensions), "native PNG dimensions/format mismatch")
        rgb=image.convert("RGBA")
    return rgb


def windows_pixels(image):
    w,h=image.size
    # .NET casts the grid stride to int using midpoint-to-even rounding.
    pixels=[image.getpixel((x,y)) for x in range(0,w,max(1,round(w/40)))
            for y in range(0,h,max(1,round(h/32)))]
    return {"sampled_distinct_colors":len(set(pixels)),
            "sampled_light_pixels":sum(sum(x[:3])>=300 for x in pixels)}


def mobile_pixels(image):
    w,h=image.size
    core=image.convert("RGB").crop((w//20,h//10,w-w//20,h-h//10))
    pixels=list(core.resize((144,256),Image.Resampling.BOX).get_flattened_data())
    count=len(pixels)
    palette=Counter(tuple(k//16 for k in v) for v in pixels)
    dark=sum(max(x)<80 for x in pixels)/count
    light=sum(max(x)>130 for x in pixels)/count
    dominant=max(palette.values())/count
    return {"visible_content_pixels":len(palette)>=12 and dark>=.5 and light>=.004 and dominant<=.92,
            "sample_grid":[144,256],"sample_palette_bins":len(palette),"dark_fraction":round(dark,6),
            "light_fraction":round(light,6),"dominant_bin_fraction":round(dominant,6)}


def screens(rows, expected):
    require(type(rows) is list and tuple(x.get("screen") for x in rows)==expected,
            "native receipt screen sequence mismatch")
    return rows


def review_windows(z):
    out=verify_build(z,"windows")
    r,sha=read_json(z,RUNTIME+"native-windows-uia.json")
    require(r.get("schema")=="quantai-windows-uia-smoke-v1" and r.get("passed") is True
            and r.get("navigation_passed") is True and r.get("directory_passed") is True
            and r.get("helper_checks")==21,"Windows receipt did not pass required gates")
    d=r["diagnostics"]
    require(d.get("process_exited") is True and d.get("profile_removed") is True
            and d.get("current_phase")=="complete","Windows cleanup not verified")
    checked=[]
    for row in screens(r["checks"],WINDOWS_SCREENS):
        name=row["screen"]
        sha_png=row["png_sha256"]
        size=[row["width"],row["height"]]
        image=read_png(z,RUNTIME+f"native-windows-uia-{name}.png",sha_png,size)
        measured=windows_pixels(image)
        require(all(row[k]==v for k,v in measured.items()) and measured["sampled_distinct_colors"]>=8
                and measured["sampled_light_pixels"]>=4,"Windows pixel gate mismatch")
        checked.append({"screen":name,"sha256":sha_png,"dimensions":size,"verified_metrics":measured})
    return {**out,"runtime_receipt_sha256":sha,"navigation_frames":checked,"cleanup_verified":True}


def review_android(z):
    out=verify_build(z,"android")
    r,sha=read_json(z,RUNTIME+"native-android-runtime-receipt.json")
    require(r.get("schema")=="quantai-android-runtime-smoke-v1" and r.get("passed") is True
            and r.get("navigation_passed") is True and r.get("emulator_cleanup")=="complete",
            "Android runtime or cleanup not verified")
    gate=r["local_receipt_gate"]
    require(gate.get("passed") is True and gate.get("picker_package")=="com.android.documentsui"
            and gate.get("observed_pin_lengths")==[16,32,48,64],"Android local receipt gate not verified")
    size=r["display_pixels"]
    checked=[]
    for row in screens(r["checks"],ANDROID_SCREENS):
        name=row["screen"]
        sha_png=row["screenshot_sha256"]
        image=read_png(z,RUNTIME+f"native-android-{name}.png",sha_png,size)
        measured=mobile_pixels(image)
        require(measured==row["pixel_gate"] and measured["visible_content_pixels"],"Android pixel gate mismatch")
        checked.append({"screen":name,"sha256":sha_png,"dimensions":size,"verified_metrics":measured})
    return {**out,"runtime_receipt_sha256":sha,"navigation_frames":checked,"cleanup_verified":True,
            "local_receipt_gate":gate}


def review_ios(z):
    out=verify_build(z,"ios")
    home,home_sha=read_json(z,RUNTIME+"native-ios-runtime-receipt.json")
    nav,nav_sha=read_json(z,RUNTIME+"native-ios-navigation-receipt.json")
    require(home.get("schema")=="quantai-ios-runtime-smoke-v1"
            and nav.get("schema")=="quantai-ios-navigation-xcuitest-v1"
            and home.get("passed") is True and nav.get("passed") is True
            and home.get("simulator_cleanup")=="complete" and nav.get("simulator_cleanup")=="complete",
            "iOS home, navigation or cleanup not verified")
    require(nav.get("test_counts")=={"totalTestCount":1,"passedTests":1,"failedTests":0,"skippedTests":0}
            and nav.get("test")=="QuantAIUITests/PreviewNavigationTests/testLocalNavigationAndResults",
            "iOS named XCUITest did not pass")
    build=out["build_receipt"]
    require(nav.get("stage_sha256")==build["stage_sha256"]
            and nav.get("bundle_before_test")==nav.get("bundle_after_test")
            and nav["bundle_before_test"]["exact_frontend_files"]==build["result"]["exact_frontend_files"],
            "iOS staged or tested bundle identity mismatch")
    markers=home["home_markers"]
    require(set(markers)=={"research_heading","browse_tools","navigation_clear_of_status_band"}
            and all(x is True for x in markers.values()),"iOS home markers missing")
    read_png(z,RUNTIME+"native-ios-home.png",home["screenshot_sha256"],home["screenshot_dimensions"])
    checked=[]
    for row in screens(nav["screenshots"],IOS_SCREENS):
        name=row["screen"]
        sha_png=row["sha256"]
        size=[row["width"],row["height"]]
        image=read_png(z,RUNTIME+f"native-ios-ui-{name}.png",sha_png,size)
        measured=mobile_pixels(image)
        require(measured==row["quality"] and measured["visible_content_pixels"],"iOS pixel gate mismatch")
        checked.append({"screen":name,"sha256":sha_png,"dimensions":size,"verified_metrics":measured})
    return {**out,"home_receipt_sha256":home_sha,"navigation_receipt_sha256":nav_sha,
            "navigation_frames":checked,"home_frame_sha256":home["screenshot_sha256"],"cleanup_verified":True,
            "runtime":nav["runtime"],"device_type":nav["device_type"],"test_counts":nav["test_counts"]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-commit",required=True)
    for platform in ("windows","android","ios"):
        p.add_argument(f"--{platform}",type=Path,required=True)
        p.add_argument(f"--{platform}-sha256",required=True)
    p.add_argument("--receipt",type=Path,required=True)
    args=p.parse_args()
    require(COMMIT.fullmatch(args.source_commit),"source commit must be full git SHA")
    result={"schema":"quantai-independent-native-debug-artifact-review-v1",
            "source_commit_declared":args.source_commit,
            "scope":"Pinned ZIP bytes, actual screenshot hashes and independent pixel-gate recalculation. "
                    "UI actions/OCR and cleanups are receipt assertions, not independently rerun. No binary metadata "
                    "reparse, signing, physical-device, screen reader, commercial or financial certification."}
    for platform,review in (("windows",review_windows),("android",review_android),("ios",review_ios)):
        expected=getattr(args,platform+"_sha256")
        with pinned_zip(getattr(args,platform),expected) as z:
            result[platform]={"artifact_zip_sha256":expected,**review(z)}
    stages={result[p]["build_receipt"]["stage_sha256"] for p in ("windows","android","ios")}
    require(len(stages)==1,"cross-platform frontend stage mismatch")
    result["stage_sha256"]=stages.pop()
    result["verified_navigation_frames"]=sum(len(result[p]["navigation_frames"]) for p in ("windows","android","ios"))
    result["verified_separate_ios_home_frame"]=True
    args.receipt.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(f"{result['verified_navigation_frames']} native navigation/result PNGs and separate iOS home PNG verified")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
