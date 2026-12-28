from __future__ import annotations

import hashlib
import plistlib
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from package_policy import (
    APP_ID,
    MAX_METADATA,
    SELF_RECEIVER,
    review_android_xml,
    review_apk,
    review_ios,
    review_ios_plist,
    review_pe,
)

ANDROID_FIXTURE=f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{APP_ID}">
  <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="37"/>
  <uses-permission android:name="android.permission.INTERNET"/>
  <permission android:name="{SELF_RECEIVER}" android:protectionLevel="signature"/>
  <uses-permission android:name="{SELF_RECEIVER}"/>
  <application android:allowBackup="false" android:usesCleartextTraffic="false" android:debuggable="true">
    <activity android:name=".MainActivity" android:exported="true">
      <intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
    </activity>
    <provider android:name="androidx.core.content.FileProvider" android:exported="false"/>
    <provider android:name="androidx.startup.InitializationProvider" android:exported="false"/>
    <receiver android:name="androidx.profileinstaller.ProfileInstallReceiver" android:exported="true" android:permission="android.permission.DUMP"/>
  </application>
</manifest>"""


class CompiledAndroidPolicyTests(unittest.TestCase):
    def test_signature_receiver_permission_and_exported_inventory(self):
        raw=ANDROID_FIXTURE.encode()
        r=review_android_xml(raw)
        self.assertEqual(r["decoded_manifest_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(r["permissions"],["android.permission.INTERNET",SELF_RECEIVER])
        self.assertEqual(r["self_receiver_permission_protection"],"signature")
        self.assertEqual({x["name"] for x in r["exported_components"]},
                         {APP_ID+".MainActivity","androidx.profileinstaller.ProfileInstallReceiver"})
        self.assertFalse(r["backup_allowed"])
        self.assertFalse(r["cleartext_allowed"])
        for exact in (b"0x00000002",b"0x2",b"2"):
            with self.subTest(exact=exact):
                self.assertEqual(review_android_xml(raw.replace(b'protectionLevel="signature"',b'protectionLevel="'+exact+b'"'))["self_receiver_permission_protection"],"signature")

    def test_unapproved_permissions_or_manifest_identity_refused(self):
        cases=(
            ANDROID_FIXTURE.replace('android:name="android.permission.INTERNET"','android:name="android.permission.CAMERA"'),
            ANDROID_FIXTURE.replace('<uses-permission android:name="android.permission.INTERNET"/>',''),
            ANDROID_FIXTURE.replace('<uses-permission android:name="android.permission.INTERNET"/>','<uses-permission android:name="android.permission.INTERNET"/><uses-permission android:name="android.permission.INTERNET"/>'),
            ANDROID_FIXTURE.replace('android:name="android.permission.INTERNET"','android:name="android.permission.INTERNET" android:maxSdkVersion="35"'),
            ANDROID_FIXTURE.replace('<uses-permission android:name="android.permission.INTERNET"/>','<uses-permission-sdk-23 android:name="android.permission.INTERNET"/>'),
            ANDROID_FIXTURE.replace('protectionLevel="signature"','protectionLevel="normal"'),
            ANDROID_FIXTURE.replace('protectionLevel="signature"','protectionLevel="signature|privileged"'),
            ANDROID_FIXTURE.replace(f'package="{APP_ID}"','package="org.example.other"'),
            ANDROID_FIXTURE.replace(f'package="{APP_ID}"',f'package="{APP_ID}" android:sharedUserId="org.shared"'),
            ANDROID_FIXTURE.replace("</manifest>",'<permission-tree android:name="org.other.tree"/></manifest>'),
            ANDROID_FIXTURE.replace('targetSdkVersion="37"','targetSdkVersion="35"'),
            ANDROID_FIXTURE.replace('minSdkVersion="26"','minSdkVersion="23"'),
            ANDROID_FIXTURE.replace('android:allowBackup="false"','android:allowBackup="true"'),
            ANDROID_FIXTURE.replace('android:usesCleartextTraffic="false"','android:usesCleartextTraffic="true"'),
            ANDROID_FIXTURE.replace('android:usesCleartextTraffic="false"','android:usesCleartextTraffic="false" android:requestLegacyExternalStorage="true"'),
            ANDROID_FIXTURE.replace('android:usesCleartextTraffic="false"','android:usesCleartextTraffic="false" android:networkSecurityConfig="@xml/custom"'),
            ANDROID_FIXTURE.replace('androidx.core.content.FileProvider" android:exported="false"','androidx.core.content.FileProvider" android:exported="true"'),
            ANDROID_FIXTURE.replace('androidx.core.content.FileProvider" android:exported="false"','androidx.core.content.FileProvider"'),
            ANDROID_FIXTURE.replace('android:permission="android.permission.DUMP"','android:permission="android.permission.INTERNET"'),
            ANDROID_FIXTURE.replace('</application>','<receiver android:name=".UntrustedReceiver" android:exported="true"/></application>'),
            ANDROID_FIXTURE.replace('</application>','<service android:name=".UntrustedService" android:exported="true"/></application>'),
            ANDROID_FIXTURE.replace('android.intent.category.LAUNCHER','android.intent.category.DEFAULT'),
            '<!DOCTYPE manifest [<!ENTITY nope "x">]>'+ANDROID_FIXTURE,
            '<manifest>',
        )
        for case in cases:
            with self.subTest(case=case[:100]),self.assertRaises(ValueError):
                review_android_xml(case.encode())
        with self.assertRaises(ValueError):
            review_android_xml(b"x"*(MAX_METADATA+1))

    def test_binary_manifest_bound_to_official_decoder_result(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            apk=d/'debug.apk'
            decoder=d/'apkanalyzer'
            decoder.write_text("fixture")
            raw=b"compiled-binary-manifest-fixture"
            with zipfile.ZipFile(apk,"w") as z:
                z.writestr("AndroidManifest.xml",raw)
            with patch("package_policy.subprocess.run",return_value=subprocess.CompletedProcess([],0,ANDROID_FIXTURE.encode(),b"")) as tool:
                r=review_apk(apk,decoder)
                self.assertEqual(r["binary_manifest_sha256"],hashlib.sha256(raw).hexdigest())
                self.assertEqual(tool.call_args.args[0],[str(decoder),"manifest","print",str(apk.resolve())])
                self.assertEqual(tool.call_args.kwargs["timeout"],120)
                self.assertTrue(tool.call_args.kwargs["check"])
            with patch("package_policy.subprocess.run",side_effect=subprocess.CalledProcessError(2,["apkanalyzer"])),self.assertRaises(ValueError):
                review_apk(apk,decoder)
            with self.assertRaises(ValueError):
                review_apk(apk,d/"missing")


class CompiledIOSPolicyTests(unittest.TestCase):
    def setUp(self):
        self.info={"CFBundleIdentifier":APP_ID,"CFBundleDisplayName":"QuantAI Research",
                   "CFBundleSupportedPlatforms":["iPhoneSimulator"],"MinimumOSVersion":"16.0"}

    def test_simulator_metadata(self):
        for fmt in (plistlib.FMT_XML,plistlib.FMT_BINARY):
            raw=plistlib.dumps(self.info,fmt=fmt)
            r=review_ios_plist(raw)
            self.assertEqual(r["info_plist_sha256"],hashlib.sha256(raw).hexdigest())
            self.assertEqual(r["minimum_os_version"],"16.0")
            self.assertEqual(r["usage_description_keys"],[])
            self.assertFalse(r["transport_security_exceptions"])

    def test_bundle_file_read_and_symlink_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle=Path(directory)/"App.app"
            bundle.mkdir()
            raw=plistlib.dumps(self.info,fmt=plistlib.FMT_BINARY)
            source=Path(directory)/"source.plist"
            source.write_bytes(raw)
            info=bundle/"Info.plist"
            info.write_bytes(raw)
            self.assertEqual(review_ios(bundle)["info_plist_sha256"],hashlib.sha256(raw).hexdigest())
            info.unlink()
            info.symlink_to(source)
            with self.assertRaises(ValueError):
                review_ios(bundle)

    def test_privacy_transport_background_and_identity_refused(self):
        cases=({"CFBundleIdentifier":"org.other"},{"CFBundleDisplayName":"Other"},
               {"CFBundleSupportedPlatforms":["iPhoneOS"]},{"NSCameraUsageDescription":"camera"},
               {"NSAppTransportSecurity":{"NSAllowsArbitraryLoads":True}},{"UIBackgroundModes":["fetch"]},
               {"CFBundleURLTypes":[{"CFBundleURLSchemes":["unsafe"]}]},
               {"UIFileSharingEnabled":True},{"LSSupportsOpeningDocumentsInPlace":True})
        for case in cases:
            with self.subTest(case=case),self.assertRaises(ValueError):
                review_ios_plist(plistlib.dumps({**self.info,**case}))
        with self.assertRaises(ValueError):
            review_ios_plist(b"not a plist")


class CompiledPEPolicyTests(unittest.TestCase):
    def fixture(self,chars=0x160,machine=0x8664,magic=0x20B,offset=128,optional_size=112):
        raw=bytearray(512)
        raw[:2]=b"MZ"
        raw[60:64]=offset.to_bytes(4,"little")
        raw[offset:offset+4]=b"PE\0\0"
        raw[offset+4:offset+6]=machine.to_bytes(2,"little")
        raw[offset+20:offset+22]=optional_size.to_bytes(2,"little")
        raw[offset+24:offset+26]=magic.to_bytes(2,"little")
        raw[offset+94:offset+96]=chars.to_bytes(2,"little")
        return raw

    def test_actual_pe_header_flags(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"app.exe"
            p.write_bytes(self.fixture())
            r=review_pe(p)
            self.assertTrue(r["dynamic_base"] and r["nx_compatible"] and r["high_entropy_va"])
            self.assertFalse(r["guard_cf_flag"])
            self.assertEqual(r["machine"],"x86_64")

    def test_mitigation_or_header_drift_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"app.exe"
            for raw in (self.fixture(chars=0x100),self.fixture(chars=0x40),self.fixture(machine=0x14c),
                        self.fixture(magic=0x10b),self.fixture(optional_size=70),self.fixture()[:150]):
                with self.subTest(data_len=len(raw)),self.assertRaises(ValueError):
                    p.write_bytes(raw)
                    review_pe(p)


if __name__=="__main__":
    unittest.main()
