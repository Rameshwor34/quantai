"""Independently check generated native source previews, not device binaries."""
from __future__ import annotations

import argparse
import hashlib
import json
import plistlib
import re
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import jsonschema
from PIL import Image, ImageChops
from stage import NATIVE, RECEIPT, STAGE, inventory, verify_payload

APP_ID = "org.quantai.research.preview"
GRADLE_ALL = "a1bb7e9651ef09e4cd9a62d471564e0ee23b5757e5f21fd7358d7cfc21018fdf"
GRADLE_WRAPPER = "3b8a25775a69158b5ad2b1d17a80a88dc7b40a352a73eb27d06c612a7ce68e98"
ANDROID = "{http://schemas.android.com/apk/res/android}"
EXPECTED_CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' https://data-api.ecb.europa.eu; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; form-action 'self'"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_local_config(config: dict, ios: bool = False) -> None:
    expected = {"appId":APP_ID,"appName":"QuantAI Research","webDir":"web","backgroundColor":"#05090c"}
    if ios:
        expected["packageClassList"] = []
    require(config == expected,
            "native mobile preview includes unexpected server, permissions or identity configuration")


def check_desktop_config(config: dict, capabilities: dict) -> None:
    require(config["identifier"] == APP_ID and config["build"] == {"frontendDist":"../web"},
            "desktop preview is not bound to the local stage")
    require(config["bundle"]["active"] is False and capabilities["permissions"] == []
            and capabilities.get("windows") == ["main"] and "remote" not in capabilities
            and "plugins" not in config and set(config["app"]) == {"windows","security"},
            "desktop preview enables distribution or native bridge permissions")
    require(config["app"]["security"] == {"csp":EXPECTED_CSP},
            "unexpected origin or eval access in desktop content policy")


def branded_splash(files: list[Path]) -> dict:
    require(bool(files), "no generated splash images")
    rows = []
    for path in sorted(files):
        with Image.open(path) as img:
            rgb = img.convert("RGB")
            width,height = rgb.size
            require(rgb.getpixel((0,0)) == (5,9,12), "splash does not use brand background")
            require(ImageChops.difference(rgb,Image.new("RGB",rgb.size,(5,9,12))).getbbox() is not None,
                    "splash is blank")
            rows.append({"file":path.relative_to(NATIVE).as_posix(),"width":width,"height":height,"sha256":sha(path)})
    return {"count":len(rows),"assets":rows}


def verify() -> dict:
    receipt = load(RECEIPT)
    require(inventory(STAGE) == receipt["files"], "root stage changed")
    android, ios = verify_payload("android"), verify_payload("ios")
    check_local_config(load(NATIVE/"capacitor.config.json"))
    check_local_config(load(NATIVE/"android/app/src/main/assets/capacitor.config.json"))
    check_local_config(load(NATIVE/"ios/App/App/capacitor.config.json"), ios=True)
    require(load(NATIVE/"android/app/src/main/assets/capacitor.plugins.json") == [], "unexpected Android bridge plugin")
    native_java=NATIVE/"android/app/src/main/java/org/quantai/research/preview"
    android_host_sources={name:sha(NATIVE/"android_preview"/name) for name in ("MainActivity.java","LocalHistoryPolicy.java")}
    require(all(sha(native_java/name)==digest for name,digest in android_host_sources.items()),
            "Android generated preview host differs from the exact source policy")
    root = ET.parse(NATIVE/"android/app/src/main/AndroidManifest.xml").getroot()
    app = root.find("application")
    require(app is not None and app.get(ANDROID+"allowBackup") == "false" and app.get(ANDROID+"usesCleartextTraffic") == "false",
            "Android backup or cleartext policy changed")
    permissions = [v.get(ANDROID+"name") for v in root.findall("uses-permission")]
    require(permissions == ["android.permission.INTERNET"], "unexpected Android permission")
    require(all(p.get(ANDROID+"exported") == "false" for p in app.findall("provider")), "exported native provider")
    wrapper = NATIVE/"android/gradle/wrapper"
    require(sha(wrapper/"gradle-wrapper.jar") == GRADLE_WRAPPER, "Gradle wrapper JAR changed")
    props=(wrapper/"gradle-wrapper.properties").read_text()
    require("distributionUrl=https\\://services.gradle.org/distributions/gradle-9.8.2-all.zip" in props
            and f"distributionSha256Sum={GRADLE_ALL}" in props, "Gradle distribution pin changed")
    app_build=(NATIVE/"android/app/build.gradle").read_text()
    require("targetSdk = rootProject.ext.targetSdkVersion" in app_build and "google-services" not in app_build
            and "google-services" not in (NATIVE/"android/build.gradle").read_text(), "Android target or Google integration changed")
    variables=(NATIVE/"android/variables.gradle").read_text()
    require(all(s in variables for s in ("minSdkVersion = 26","compileSdkVersion = 37","targetSdkVersion = 37")), "Android SDK template changed")
    with (NATIVE/"ios/App/App/Info.plist").open("rb") as stream:
        info=plistlib.load(stream)
    require(info["CFBundleDisplayName"] == "QuantAI Research" and not any("UsageDescription" in k for k in info)
            and not info.get("NSAppTransportSecurity",{}), "unexpected iOS privacy or transport policy")
    cfg=load(NATIVE/"src-tauri/tauri.conf.json")
    capdir=NATIVE/"src-tauri/capabilities"
    require({p.name for p in capdir.iterdir()}=={"default.json"}, "unexpected desktop capability file")
    caps=load(capdir/"default.json")
    jsonschema.validate(cfg,load(NATIVE/"node_modules/@tauri-apps/cli/config.schema.json"))
    check_desktop_config(cfg,caps)
    cargo=tomllib.loads((NATIVE/"src-tauri/Cargo.toml").read_text())
    require(cargo["dependencies"]["tauri"]["version"] == "=2.13.1" and cargo["build-dependencies"]["tauri-build"]["version"] == "=2.8.1"
            and "tauri-plugin-log" not in cargo["dependencies"], "desktop source dependency changed")
    locked = NATIVE/"Cargo.lock"
    generated_lock = NATIVE/"src-tauri/Cargo.lock"
    require(sha(locked)==sha(generated_lock), "Rust dependency lock differs from verified lock")
    lock_data=tomllib.loads(locked.read_text())
    local_packages=[r for r in lock_data["package"] if "source" not in r]
    require(lock_data["version"]==4 and len(local_packages)==1 and local_packages[0]["name"]=="quantai-research-preview" and local_packages[0]["version"]=="0.1.0" and all(row.get("source")=="registry+https://github.com/rust-lang/crates.io-index" and re.fullmatch(r"[0-9a-f]{64}",row.get("checksum","")) for row in lock_data["package"] if "source" in row), "unrecognized Rust package source or checksum")
    expected_icons={"32x32.png":(32,32),"128x128.png":(128,128),"128x128@2x.png":(256,256)}
    for name,size in expected_icons.items():
        with Image.open(NATIVE/"src-tauri/icons"/name) as image:
            require(image.size==size, "desktop icon size changed")
    with Image.open(NATIVE/"ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png") as image:
        require(image.size==(1024,1024), "iOS app icon size changed")
    lock=load(NATIVE/"package-lock.json")["packages"]
    versions={name:lock[f"node_modules/{name}"]["version"] for name in ("@capacitor/core","@capacitor/cli","@capacitor/android","@capacitor/ios","@tauri-apps/cli")}
    return {"schema":"quantai-native-source-preflight-v1","scope":"Generated source-only preview; not compiled, signed, installed, or device-tested; no store or payment activation.",
            "stage":{k:receipt[k] for k in ("sha256","file_count","bytes")},"tool_versions":versions,
            "android":{**android,"permissions":permissions,"backup":False,"cleartext":False,"google_services":False,
                       "host_source_sha256":android_host_sources,"background_color":"#05090c",
                       "min_sdk":26,"compile_sdk":37,"target_sdk":37,"gradle":"9.8.2","gradle_wrapper_sha256":GRADLE_WRAPPER,
                       "gradle_distribution_sha256":GRADLE_ALL,"splash":branded_splash(list((NATIVE/"android/app/src/main/res").glob("drawable*/splash.png")))},
            "ios":{**ios,"usage_description_permissions":0,"splash":branded_splash(list((NATIVE/"ios/App/App/Assets.xcassets/Splash.imageset").glob("splash*.png")))},
            "desktop":{"official_config_schema_validated":True,"root_frontend":cfg["build"]["frontendDist"],"bridge_permissions":[],"bundle_active":False,
                       "tauri_rust_crate_version":"2.13.1","rust_target_version":cargo["package"]["rust-version"],"cargo_lock_sha256":sha(locked),"compiled":False},
            "unverified":["Android SDK build and WebView routing","iOS Xcode build, WKWebView and signing","desktop native WebView build and locked dependency audit","native device file picker, local data, offline/refresh, accessibility and security tests","commercial rights, privacy/store review, billing and subscriptions"]}


def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    result=json.dumps(verify(),indent=2)+"\n"
    if args.out:
        args.out.write_text(result,encoding="utf-8")
    print(result,end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
