"""Hostile preview config tests; run with native QA dependencies, not an SDK."""
import copy
import unittest

from preflight import APP_ID, EXPECTED_CSP, check_desktop_config, check_local_config


class NativePolicyCases(unittest.TestCase):
    def setUp(self):
        self.mobile = {"appId":APP_ID,"appName":"QuantAI Research","webDir":"web"}
        self.desktop = {"identifier":APP_ID,"build":{"frontendDist":"../web"},
                        "app":{"windows":[],"security":{"csp":EXPECTED_CSP}},"bundle":{"active":False}}
        self.capabilities = {"permissions":[],"windows":["main"]}

    def test_local_baseline(self):
        check_local_config(self.mobile)
        check_local_config({**self.mobile,"packageClassList":[]},ios=True)
        check_desktop_config(self.desktop,self.capabilities)

    def test_remote_mobile_server_and_bridge_denied(self):
        for addition in ({"server":{"url":"https://example.invalid"}}, {"plugins":{"Camera":{}}}, {"allowNavigation":["*"]}):
            with self.subTest(addition=addition),self.assertRaises(ValueError):
                check_local_config({**self.mobile,**addition})
        with self.assertRaises(ValueError):
            check_local_config({**self.mobile,"packageClassList":["UnapprovedPlugin"]},ios=True)

    def test_desktop_network_and_bridge_denied(self):
        for csp in ("default-src *",EXPECTED_CSP.replace("connect-src 'self'","connect-src 'self' *"),None):
            config=copy.deepcopy(self.desktop)
            config["app"]["security"]["csp"]=csp
            with self.subTest(csp=csp),self.assertRaises(ValueError):
                check_desktop_config(config,self.capabilities)
        with self.assertRaises(ValueError):
            check_desktop_config(self.desktop,{"permissions":["core:default"],"windows":["main"]})
        with self.assertRaises(ValueError):
            check_desktop_config(self.desktop,{**self.capabilities,"remote":{"urls":["https://example.invalid"]}})

    def test_desktop_release_and_remote_source_denied(self):
        config=copy.deepcopy(self.desktop)
        config["bundle"]["active"]=True
        with self.assertRaises(ValueError):
            check_desktop_config(config,self.capabilities)
        config=copy.deepcopy(self.desktop)
        for url in ("https://example.invalid", "http://localhost:3000"):
            config["build"]["devUrl"]=url
            with self.subTest(url=url),self.assertRaises(ValueError):
                check_desktop_config(config,self.capabilities)
        config=copy.deepcopy(self.desktop)
        config["plugins"]={"opener":{}}
        with self.assertRaises(ValueError):
            check_desktop_config(config,self.capabilities)


class BinaryReceiptCases(unittest.TestCase):
    def test_apk_hashes_are_exact_and_extra_files_rejected(self):
        import hashlib
        import tempfile
        import zipfile
        from pathlib import Path

        from binary_receipt import check_apk
        with tempfile.TemporaryDirectory() as tmp:
            apk=Path(tmp)/"fixture.apk"
            payload=b"fictional public asset"
            expected={"index.html":{"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()}}
            def write(extra=False, altered=False):
                with zipfile.ZipFile(apk,"w") as z:
                    z.writestr("AndroidManifest.xml",b"fixture")
                    z.writestr("classes.dex",b"fixture")
                    z.writestr("assets/public/index.html",b"wrong" if altered else payload)
                    z.writestr("assets/public/cordova.js",b"")
                    z.writestr("assets/public/cordova_plugins.js",b"")
                    if extra:
                        z.writestr("assets/public/private.json",b"{}")
            write()
            self.assertEqual(check_apk(apk,expected)["exact_frontend_files"],1)
            write(extra=True)
            with self.assertRaises(ValueError):
                check_apk(apk,expected)
            write(altered=True)
            with self.assertRaises(ValueError):
                check_apk(apk,expected)

    def test_windows_requires_real_pe_header_shape(self):
        import tempfile
        from pathlib import Path

        from binary_receipt import check_windows
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"fixture.exe"
            header=bytearray(64)
            header[:2]=b"MZ"
            header[60:64]=(64).to_bytes(4,"little")
            exe.write_bytes(header+b"PE\x00\x00"+b"synthetic fixture")
            self.assertTrue(check_windows(exe)["embedded_assets_not_extracted"])
            exe.write_bytes(b"not an executable")
            with self.assertRaises(ValueError):
                check_windows(exe)


class NativeRuntimeMarkerCases(unittest.TestCase):
    def test_ios_ocr_requires_actual_home_specific_text(self):
        from ios_runtime_smoke import markers
        self.assertEqual(markers(["From research to", "reproducible evidence", "Browse tools"]),
                         {"research_heading":True,"browse_or_lab":True})
        self.assertEqual(markers(["QuantAI Research", "Loading", "Open"]),
                         {"research_heading":False,"browse_or_lab":False})
        self.assertFalse(all(markers(["From research to reproducible evidence"]).values()))


class WindowsRuntimeDiagnosticCases(unittest.TestCase):
    def test_diagnostic_discloses_no_query_or_debugger_connection(self):
        from windows_runtime_smoke import describe_targets
        targets=[{"url":"http://tauri.localhost/demo-tour/?secret=private#private","type":"page","title":"PRIVATE","webSocketDebuggerUrl":"ws://127.0.0.1:1/private"},
                 {"url":"http://localhost:3000/?secret=private","type":"page"},
                 {"url":"https://example.invalid/private?secret=private","type":"page"}]
        rows=describe_targets(targets)
        self.assertEqual([row["origin"] for row in rows],["quantai-local","loopback","other"])
        self.assertEqual(rows[0]["local_path"],"/demo-tour/")
        self.assertIsNone(rows[1]["local_path"])
        self.assertIsNone(rows[2]["local_path"])
        self.assertNotIn("private",str(rows).lower())
        with self.assertRaises(AssertionError):
            describe_targets({"not":"a list"})

    def test_native_trace_only_explicit_ci_markers(self):
        import tempfile
        from pathlib import Path

        from windows_runtime_smoke import native_trace
        with tempfile.TemporaryDirectory() as tmp:
            log=Path(tmp)/"launch.log"
            log.write_text("private stray stdout\nQUANTAI_CI native-start\nQUANTAI_CI native-setup\nprivate stderr\n",encoding="utf-8")
            self.assertEqual(native_trace(log),["QUANTAI_CI native-start","QUANTAI_CI native-setup"])
