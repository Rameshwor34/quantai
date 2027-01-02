"""Inspect actual compiled debug-package metadata, not a release/security certification.

The Android decoder is the official SDK APK Analyzer. XML/Info.plist
policies are checked independently of the source-preview manifest.
"""
from __future__ import annotations

import hashlib
import plistlib
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

APP_ID = "org.quantai.research.preview"
ANDROID = "{http://schemas.android.com/apk/res/android}"
SELF_RECEIVER = APP_ID + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
PROFILE_RECEIVER = "androidx.profileinstaller.ProfileInstallReceiver"
MAX_METADATA = 2 * 1024 * 1024


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _component_name(name: str) -> str:
    require(bool(name), "unnamed compiled Android component")
    if name.startswith("."):
        return APP_ID + name
    if "." not in name:
        return APP_ID + "." + name
    return name


def review_android_xml(raw: bytes) -> dict:
    """Check decoded *merged* Android manifest, including dependency permissions."""
    require(0 < len(raw) <= MAX_METADATA, "unexpected decoded Android manifest size")
    require(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(),
            "Android manifest contains DTD/entity")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("invalid decoded Android manifest") from exc
    require(root.tag == "manifest" and root.get("package") == APP_ID,
            "unexpected compiled Android package ID")
    require(all(root.get(ANDROID+k) is None for k in ("sharedUserId","sharedUserLabel","sharedUserMaxSdkVersion"))
            and not root.findall("permission-tree") and not root.findall("permission-group"),
            "unexpected compiled Android shared identity or permission namespace")
    sdk = root.findall("uses-sdk")
    require(len(sdk) == 1 and sdk[0].get(ANDROID+"minSdkVersion") == "26"
            and sdk[0].get(ANDROID+"targetSdkVersion") == "37",
            "compiled Android SDK policy changed")
    permission_tags=[e for e in root if e.tag.startswith("uses-permission")]
    require(all(e.tag=="uses-permission" and set(e.attrib)=={ANDROID+"name"} for e in permission_tags),
            "unexpected conditional or qualified Android permission")
    permissions=[e.get(ANDROID+"name") for e in permission_tags]
    require(len(permissions)==len(set(permissions)) and set(permissions)=={
        "android.permission.INTERNET", SELF_RECEIVER}, "unexpected merged Android permission")
    declarations=root.findall("permission")
    protection=declarations[0].get(ANDROID+"protectionLevel","") if len(declarations)==1 else ""
    signed=protection=="signature" or protection=="2" or (protection.lower().startswith("0x")
            and len(protection)<=10 and all(c in "0123456789abcdefABCDEF" for c in protection[2:])
            and len(protection)>2 and int(protection,16)==2)
    require(len(declarations)==1 and declarations[0].get(ANDROID+"name")==SELF_RECEIVER and signed,
            "merged self-receiver permission must be signature-protected")
    apps=root.findall("application")
    require(len(apps)==1, "unexpected compiled Android application count")
    app=apps[0]
    require(app.get(ANDROID+"allowBackup")=="false" and app.get(ANDROID+"usesCleartextTraffic")=="false",
            "compiled Android backup or cleartext policy changed")
    require(app.get(ANDROID+"requestLegacyExternalStorage") in (None,"false"),
            "unexpected compiled Android legacy external storage request")
    require(not app.get(ANDROID+"networkSecurityConfig"),
            "unexpected compiled Android network security override")
    require(not app.get(ANDROID+"permission"), "unexpected application-wide Android permission")
    exported=[]
    components=[]
    for tag in ("activity","activity-alias","service","receiver","provider"):
        for e in app.findall(tag):
            name=_component_name(e.get(ANDROID+"name",""))
            flag=e.get(ANDROID+"exported")
            filters=e.findall("intent-filter")
            require(flag in ("true","false") or (flag is None and not filters and tag!="provider"),
                    "ambiguous exported state on compiled Android component")
            accessible=flag=="true"
            permission=e.get(ANDROID+"permission")
            row={"type":tag,"name":name,"exported":accessible,"explicit_exported":flag,
                 "permission":permission,"intent_filter_count":len(filters)}
            components.append(row)
            if tag=="provider":
                require(flag=="false", "compiled Android provider must be explicitly private")
            if not accessible:
                continue
            exported.append(row)
            if tag=="activity" and name==APP_ID+".MainActivity":
                require(any(
                    any(a.get(ANDROID+"name")=="android.intent.action.MAIN" for a in f.findall("action"))
                    and any(c.get(ANDROID+"name")=="android.intent.category.LAUNCHER" for c in f.findall("category"))
                    for f in filters), "compiled exported activity is not the expected launcher")
            elif tag=="receiver" and name==PROFILE_RECEIVER:
                require(permission=="android.permission.DUMP",
                        "AndroidX profile installer receiver missing expected system permission")
            else:
                raise ValueError("unexpected exported compiled Android component: "+name)
    require(len({(r["type"],r["name"]) for r in components})==len(components),
            "duplicate compiled Android component")
    require(sum(r["type"]=="activity" and r["name"]==APP_ID+".MainActivity" for r in exported)==1,
            "expected one compiled launcher activity")
    return {"decoded_manifest_sha256":digest(raw),"package":APP_ID,
            "min_sdk":26,"target_sdk":37,"permissions":sorted(permissions),
            "self_receiver_permission_protection":"signature","backup_allowed":False,
            "cleartext_allowed":False,"debuggable":app.get(ANDROID+"debuggable"),
            "exported_components":exported,"component_inventory":components,
            "feature_declarations":[{k.removeprefix(ANDROID):v for k,v in e.attrib.items()}
                                    for e in root.findall("uses-feature")],
            "scope":"Decoded actual merged debug APK manifest; no network execution, OS permission "
                    "prompt, data recovery, privacy, signing or store certification."}


def review_apk(path: Path, apkanalyzer: Path) -> dict:
    require(path.is_file() and not path.is_symlink(), "missing compiled APK")
    require(apkanalyzer.is_file(), "official Android SDK APK Analyzer is missing")
    try:
        result=subprocess.run([str(apkanalyzer),"manifest","print",str(path.resolve())],
                              stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=120)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError("official APK Analyzer manifest decode failed") from exc
    review=review_android_xml(result.stdout)
    with zipfile.ZipFile(path) as z:
        entry=z.getinfo("AndroidManifest.xml")
        require(0<entry.file_size<=MAX_METADATA,"unexpected binary Android manifest size")
        binary=z.read(entry)
    with apkanalyzer.open("rb") as stream:
        launcher_sha=hashlib.file_digest(stream,"sha256").hexdigest()
    return {"binary_manifest_sha256":digest(binary),"decoder_launcher_sha256":launcher_sha,**review}


def review_ios_plist(raw: bytes) -> dict:
    require(0<len(raw)<=MAX_METADATA,"unexpected compiled Info.plist size")
    try:
        info=plistlib.loads(raw)
    except (ValueError,plistlib.InvalidFileException,TypeError) as exc:
        raise ValueError("invalid compiled iOS Info.plist") from exc
    require(isinstance(info,dict) and info.get("CFBundleIdentifier")==APP_ID
            and info.get("CFBundleDisplayName")=="QuantAI Research",
            "unexpected compiled iOS bundle identity")
    require(info.get("CFBundleSupportedPlatforms")==["iPhoneSimulator"],
            "compiled iOS bundle is not the expected simulator target")
    require(not any("UsageDescription" in k for k in info),
            "unexpected compiled iOS protected-resource usage declaration")
    require(not info.get("NSAppTransportSecurity",{}) and not info.get("UIBackgroundModes",[])
            and not info.get("CFBundleURLTypes",[]),
            "unexpected compiled iOS transport, background or URL scheme access")
    require(info.get("UIFileSharingEnabled",False) is False
            and info.get("LSSupportsOpeningDocumentsInPlace",False) is False,
            "unexpected compiled iOS shared-document access")
    return {"info_plist_sha256":digest(raw),"bundle_identifier":APP_ID,
            "display_name":"QuantAI Research","platform":"iPhoneSimulator",
            "minimum_os_version":info.get("MinimumOSVersion"),
            "usage_description_keys":[],"transport_security_exceptions":False,
            "background_modes":[],"custom_url_types":[],"file_sharing":False,
            "opening_documents_in_place":False,
            "scope":"Actual compiled simulator Info.plist only; not signed entitlements, privacy "
                    "manifest clearance, real device prompts, networking or App Store approval."}


def review_ios(path: Path) -> dict:
    info=path/"Info.plist"
    require(info.is_file() and not info.is_symlink() and 0<info.stat().st_size<=MAX_METADATA,
            "missing or oversized compiled iOS Info.plist")
    return review_ios_plist(info.read_bytes())


def review_pe(path: Path) -> dict:
    """Read actual PE32+ header flags; recording flags does not test exploit mitigations."""
    require(path.is_file() and not path.is_symlink(),"missing desktop executable")
    size=path.stat().st_size
    with path.open("rb") as f:
        dos=f.read(64)
        require(len(dos)==64 and dos[:2]==b"MZ","invalid PE DOS header")
        offset=int.from_bytes(dos[60:64],"little")
        require(64<=offset<=size-24,"invalid PE header offset")
        f.seek(offset)
        prefix=f.read(24)
        require(len(prefix)==24 and prefix[:4]==b"PE\0\0","invalid PE signature")
        machine=int.from_bytes(prefix[4:6],"little")
        optional_size=int.from_bytes(prefix[20:22],"little")
        require(112<=optional_size<=4096 and offset+24+optional_size<=size,
                "invalid PE optional header size")
        optional=f.read(optional_size)
    require(len(optional)==optional_size and int.from_bytes(optional[:2],"little")==0x20B
            and machine==0x8664,"expected x64 PE32+ debug executable")
    chars=int.from_bytes(optional[70:72],"little")
    require(chars&0x40 and chars&0x100,"compiled PE lacks dynamic-base or NX-compat flag")
    return {"machine":"x86_64","optional_header":"PE32+","dll_characteristics_hex":f"0x{chars:04x}",
            "dynamic_base":bool(chars&0x40),"nx_compatible":bool(chars&0x100),
            "high_entropy_va":bool(chars&0x20),"guard_cf_flag":bool(chars&0x4000),
            "scope":"Actual PE header flags; no runtime mitigation, full assembly, signature, "
                    "embedded WebView policy or production exploit-resistance assurance."}
