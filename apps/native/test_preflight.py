"""Hostile preview config tests; run with native QA dependencies, not an SDK."""
import copy
import unittest

from preflight import APP_ID, EXPECTED_CSP, check_desktop_config, check_local_config


class NativePolicyCases(unittest.TestCase):
    def setUp(self):
        self.mobile = {"appId":APP_ID,"appName":"QuantAI Research","webDir":"web","backgroundColor":"#05090c"}
        self.desktop = {"identifier":APP_ID,"build":{"frontendDist":"../web"},
                        "app":{"windows":[],"security":{"csp":EXPECTED_CSP}},"bundle":{"active":False}}
        self.capabilities = {"permissions":[],"windows":["main"]}

    def test_local_baseline(self):
        check_local_config(self.mobile)
        check_local_config({**self.mobile,"packageClassList":[]},ios=True)
        check_desktop_config(self.desktop,self.capabilities)

    def test_remote_mobile_server_and_bridge_denied(self):
        for addition in ({"server":{"url":"https://example.invalid"}}, {"plugins":{"Camera":{}}}, {"allowNavigation":["*"]}, {"backgroundColor":"#ffffff"}):
            with self.subTest(addition=addition),self.assertRaises(ValueError):
                check_local_config({**self.mobile,**addition})
        with self.assertRaises(ValueError):
            check_local_config({**self.mobile,"packageClassList":["UnapprovedPlugin"]},ios=True)

    def test_desktop_extra_network_and_bridge_denied(self):
        for csp in ("default-src *",EXPECTED_CSP.replace("connect-src 'self'","connect-src 'self' *"),EXPECTED_CSP.replace("https://data-api.ecb.europa.eu","https://example.invalid"),EXPECTED_CSP.replace("https://data-api.ecb.europa.eu","http://data-api.ecb.europa.eu"),None):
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
        def row(text,top=.2):
            return {"text":text,"top":top,"bottom":top+.02}
        self.assertEqual(markers([row("From research to"),row("reproducible evidence"),row("Browse tools",.1)]),
                         {"research_heading":True,"browse_tools":True,"navigation_clear_of_status_band":True})
        self.assertEqual(markers([row("QuantAI Research"),row("Loading"),row("Open")]),
                         {"research_heading":False,"browse_tools":False,"navigation_clear_of_status_band":False})
        self.assertFalse(all(markers([row("From research to reproducible evidence"),row("Backtest Lab")]).values()))
        self.assertFalse(all(markers([row("From research to reproducible evidence"),row("Browse tools",.025)]).values()))


    def test_ios_duo_uses_observed_primary_geometry_not_a_relaxed_top_band(self):
        from ios_runtime_smoke import layout_mode, markers
        primary={"id":"1","width":1398,"height":2034}
        mode=layout_mode("iPhone Duo",[1398,2034],primary)
        self.assertEqual(mode,"observed_duo_primary_right_status_strip")
        def row(text,left,right,top,bottom):
            return dict(text=text,left=left,right=right,top=top,bottom=bottom)
        heading=row("From research to reproducible evidence",.06,.70,.27,.35)
        browse=row("Browse tools",.58,.76,.03,.06)
        clock=row("8:01",.86,.95,.12,.15)
        self.assertTrue(all(markers([heading,browse,clock],mode).values()))
        self.assertFalse(all(markers([heading,browse,clock]).values()))
        self.assertFalse(all(markers([heading,browse],mode).values()))
        self.assertFalse(all(markers([heading,row("Browse tools",.78,.90,.03,.06),clock],mode).values()))
        self.assertFalse(all(markers([heading,browse,row("8:01",.75,.81,.12,.15)],mode).values()))
        self.assertFalse(all(markers([heading,browse,row("8:01",.86,.95,.55,.58)],mode).values()))
        self.assertEqual(layout_mode("iPhone Duo",[1398,2034],None),"unreviewed_multi_display")
        self.assertEqual(layout_mode("iPhone Duo",[2034,1398],primary),"unreviewed_multi_display")
        self.assertEqual(layout_mode("iPhone 18 Pro",[1206,2622]),"conventional_top_status_band")

    def test_ios_cleanup_retries_only_owned_simulator_and_confirms_absence(self):
        import subprocess
        from unittest.mock import patch

        from ios_runtime_smoke import cleanup_owned_simulator
        device="11111111-2222-3333-4444-555555555555"
        timeout=subprocess.TimeoutExpired("shutdown",60)
        failed=subprocess.CompletedProcess([],1)
        success=subprocess.CompletedProcess([],0)
        with patch("ios_runtime_smoke.subprocess.run",side_effect=[timeout,failed,success,success]) as run, \
                patch("ios_runtime_smoke.cmd",return_value='{"devices":{"runtime":[{"udid":"'+device+'"}]}}'):
            state,attempts=cleanup_owned_simulator(device)
            self.assertEqual(state,"complete")
            self.assertEqual(attempts,[{"shutdown":"TimeoutExpired","delete":1},{"shutdown":0,"delete":0}])
            self.assertEqual([call.args[0] for call in run.call_args_list],
                             [["xcrun","simctl",verb,device] for verb in ("shutdown","delete","shutdown","delete")])
        with patch("ios_runtime_smoke.subprocess.run",side_effect=[success,failed]), \
                patch("ios_runtime_smoke.cmd",return_value='{"devices":{"runtime":[]}}'):
            state,attempts=cleanup_owned_simulator(device)
            self.assertEqual(state,"complete")
            self.assertTrue(attempts[0]["confirmed_absent"])
        with patch("ios_runtime_smoke.subprocess.run") as run:
            with self.assertRaises(ValueError):
                cleanup_owned_simulator("all")
            run.assert_not_called()


class IOSRuntimeDeviceCases(unittest.TestCase):
    def test_prefer_observed_compatible_model_even_when_not_precreated(self):
        from ios_runtime_smoke import choose_device_type
        types=[{"name":"iPhone Duo","identifier":"duo"},{"name":"iPhone 18 Pro","identifier":"pro"}]
        runtime={"supportedDeviceTypes":[{"identifier":"duo"},{"identifier":"pro"}]}
        registered=[{"name":"iPhone Duo","deviceTypeIdentifier":"duo","isAvailable":True}]
        self.assertEqual(choose_device_type(types,runtime,registered)["identifier"],"pro")
        self.assertEqual(choose_device_type(types,{"supportedDeviceTypes":["duo"]},registered)["identifier"],"duo")
        with self.assertRaises(RuntimeError):
            choose_device_type(types,{"supportedDeviceTypes":["not-supported"]},registered)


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


class AndroidRuntimeAccessibilityCases(unittest.TestCase):
    def test_only_app_owned_visible_nodes_are_eligible(self):
        from android_runtime_smoke import bounds, match_nodes, nodes
        xml=b'<hierarchy><node package="other.app" text="Browse tools" clickable="true" bounds="[0,0][90,90]"/><node package="org.quantai.research.preview" text="Browse tools" clickable="false" bounds="[90,90][100,99]"/><node package="org.quantai.research.preview" content-desc="Browse tools" clickable="true" bounds="[70,60][110,110]"/><node package="org.quantai.research.preview" text="Browse tools" clickable="true" bounds="[1,1][1,1]"/></hierarchy>'
        rows=nodes(xml)
        self.assertEqual(len(rows),3)
        matches=match_nodes(rows,"Browse tools")
        self.assertEqual(len(matches),2)
        self.assertEqual(bounds(matches[0]),(70,60,110,110))
        self.assertEqual(match_nodes(rows,"Browse"),[])
        self.assertEqual(len(match_nodes(rows,"browse",exact=False)),2)

    def test_fresh_dump_requires_removal_and_exact_completion(self):
        from android_runtime_smoke import DUMP, fresh_accessibility_dump
        for spelling in ("hierchary", "hierarchy"):
            calls=[]
            def call(*args, timeout, calls=calls, spelling=spelling):
                calls.append(args)
                if args[:3] == ("shell","uiautomator","dump"):
                    return f"UI {spelling} dumped to: {DUMP}\r\n"
                return "<hierarchy/>" if args[:2] == ("exec-out","cat") else ""
            self.assertEqual(fresh_accessibility_dump(call),"<hierarchy/>")
            self.assertEqual(calls,[("shell","rm","-f",DUMP),("shell","uiautomator","dump",DUMP),
                                    ("exec-out","cat",DUMP)])

    def test_silent_dump_failure_never_reads_old_tree(self):
        from android_runtime_smoke import DUMP, fresh_accessibility_dump
        for output in ("", "ERROR: null root node returned", "ERROR: could not get idle state.",
                       "UI hierchary dumped to: /sdcard/other.xml",
                       f"ERROR: could not get idle state.\nUI hierarchy dumped to: {DUMP}"):
            calls=[]
            def call(*args, timeout, calls=calls, output=output):
                calls.append(args)
                return output if args[:3] == ("shell","uiautomator","dump") else ""
            with self.assertRaisesRegex(RuntimeError,"confirm a fresh"):
                fresh_accessibility_dump(call)
            self.assertEqual(calls,[("shell","rm","-f",DUMP),("shell","uiautomator","dump",DUMP)])

    def test_failure_diagnostic_never_leaks_raw_node_text(self):
        from android_runtime_smoke import label_diagnostic
        attrs={"package":"org.quantai.research.preview","bounds":"[0,0][90,90]"}
        rows=[{**attrs,"text":"Start guided rehearsal","clickable":"true"},
              {**attrs,"content-desc":"Start guided rehearsal hidden sample data"},
              {**attrs,"text":"Other private text","clickable":"true"},
              {**attrs,"text":"Start guided rehearsal","bounds":"[0,0][0,0]"},
              {**attrs,"package":"other.app","text":"Start guided rehearsal","clickable":"true"}]
        result=label_diagnostic(rows,("Start guided rehearsal",))
        self.assertEqual(result,{"owned_visible_nodes":3,"owned_clickable_nodes":2,
                                 "labels":[{"exact":1,"containing":2,"exact_clickable":1}]})
        self.assertNotIn("hidden sample data",str(result))
        self.assertNotIn("Other private text",str(result))

    def test_invalid_or_zero_area_nodes_cannot_be_tapped(self):
        from android_runtime_smoke import bounds
        for value in ("[3,3][3,5]","[-1,2][2,3]","[5,5][4,4]","invalid",""):
            self.assertIsNone(bounds({"bounds":value}))


    def test_native_local_receipt_pins_public_bundled_generated_fixture(self):
        import hashlib
        import tempfile
        from pathlib import Path

        from android_runtime_smoke import PREFLIGHT_SAMPLE_SHA256, fixture_preflight_receipt

        source=Path(__file__).resolve().parent.parent/"web"/"src"/"lib"/"sourcePreflightReview.ts"
        raw=fixture_preflight_receipt(source)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),PREFLIGHT_SAMPLE_SHA256)
        with tempfile.TemporaryDirectory() as directory:
            changed=Path(directory)/"changed.ts"
            changed.write_text(source.read_text().replace(PREFLIGHT_SAMPLE_SHA256,"0"*64,1),encoding="utf-8")
            with self.assertRaises(RuntimeError):
                fixture_preflight_receipt(changed)

    def test_native_picker_requires_exact_known_foreground_component(self):
        from android_runtime_smoke import picker_identity

        self.assertEqual(picker_identity("topResumedActivity=ActivityRecord{a u0 com.android.documentsui/.picker.PickActivity t1}"),
                         ("documents","com.android.documentsui"))
        self.assertEqual(picker_identity("mResumedActivity: ActivityRecord{a u0 android/com.android.internal.app.ChooserActivity t1}"),
                         ("resolver","android"))
        for unexpected in (
            "topResumedActivity=ActivityRecord{a u0 example.files/.picker.PickActivity}",
            "topResumedActivity=ActivityRecord{a u0 com.android.documentsui/.files.FilesActivity}",
            "topResumedActivity=ActivityRecord{a u0 android/com.android.internal.app.OtherActivity}",
            "topResumedActivity=ActivityRecord{a u0 com.android.documentsui/.picker.PickActivity}\nmResumedActivity=ActivityRecord{b u0 example.app/.MainActivity}",
            "",
        ):
            with self.subTest(unexpected=unexpected):
                self.assertIsNone(picker_identity(unexpected))

    def test_system_picker_controls_must_be_exact_unique_and_scope_bound(self):
        from android_runtime_smoke import picker_control, picker_nodes

        xml=b'<hierarchy><node package="unrelated" text="quantai-ci-preflight.json" clickable="true" bounds="[0,0][100,100]"/><node package="com.android.documentsui" text="quantai-ci-preflight.json" clickable="false" bounds="[10,10][30,30]"/><node package="com.android.documentsui" text="quantai-ci-preflight.json.bak" clickable="true" bounds="[40,40][60,60]"/></hierarchy>'
        nodes=picker_nodes(xml,("documents","com.android.documentsui"))
        self.assertEqual(len(nodes),2)
        row=picker_control(nodes,"quantai-ci-preflight.json")
        self.assertEqual(row["bounds"],"[10,10][30,30]")
        self.assertIsNone(picker_control(nodes,"quantai-ci"))
        with self.assertRaises(RuntimeError):
            picker_control(nodes+[dict(row,bounds="[11,11][31,31]")],"quantai-ci-preflight.json")
        with self.assertRaises(RuntimeError):
            picker_control(nodes+[dict(row)],"quantai-ci-preflight.json")
        self.assertEqual(picker_control(nodes,("quantai-ci-preflight.json","quantai-ci-preflight.json")),row)
        with self.assertRaises(RuntimeError):
            picker_nodes(xml,("documents","unrelated"))

    def test_pin_field_uses_unique_edit_and_observed_visible_label_geometry(self):
        from android_runtime_smoke import pin_edit_control

        label={"text":"Separately supplied expected SHA-256","bounds":"[50,100][260,125]"}
        field={"class":"android.widget.EditText","text":"","enabled":"true","bounds":"[40,130][330,170]"}
        self.assertEqual(pin_edit_control([label,field]),field)
        self.assertEqual(pin_edit_control([dict(field,**{"content-desc":"Expected file SHA-256"})])["class"],
                         "android.widget.EditText")
        self.assertIsNone(pin_edit_control([label,dict(field,bounds="[40,500][330,540]")]))
        self.assertIsNone(pin_edit_control([label,dict(field,**{"class":"android.widget.TextView"})]))
        progress={"text":"0 of 64 SHA-256 characters entered. Enter or paste the separately supplied lowercase hexadecimal pin.","bounds":"[40,300][330,400]"}
        self.assertEqual(pin_edit_control([label,progress,dict(field,bounds="[40,410][330,450]")])["bounds"],"[40,410][330,450]")
        self.assertIsNone(pin_edit_control([dict(progress,text="Other edit status"),dict(field,bounds="[40,410][330,450]")]))
        with self.assertRaises(RuntimeError):
            pin_edit_control([label,field,dict(field,bounds="[40,650][330,700]")])

    def test_ready_preview_action_rejects_disabled_and_ambiguous_buttons(self):
        from android_runtime_smoke import ready_preview_action

        button={"text":"Review native receipt","bounds":"[20,200][250,250]",
                "class":"android.widget.Button","enabled":"true","clickable":"true"}
        self.assertEqual(ready_preview_action([button],"Review native receipt"),button)
        self.assertIsNone(ready_preview_action([dict(button,enabled="false")],"Review native receipt"))
        self.assertIsNone(ready_preview_action([dict(button,**{"class":"android.widget.TextView","clickable":"false"})],"Review native receipt"))
        self.assertIsNone(ready_preview_action([button],"Review generated receipt"))
        with self.assertRaises(RuntimeError):
            ready_preview_action([button,dict(button,bounds="[30,260][260,310]")],"Review native receipt")

    def test_exact_positive_receipt_marker_does_not_match_empty_state(self):
        from android_runtime_smoke import match_nodes

        row={"text":"No receipt selected (256 KiB max)","bounds":"[0,0][100,50]"}
        self.assertFalse(match_nodes([row],"Receipt selected (256 KiB max)",exact=True))
        selected=dict(row,text="Receipt selected (256 KiB max)")
        self.assertEqual(match_nodes([selected],"Receipt selected (256 KiB max)",exact=True),[selected])


class WindowsUIASourceGateCases(unittest.TestCase):
    def test_uia_uses_owned_window_and_no_global_input_or_debugging(self):
        from pathlib import Path

        source = Path(__file__).with_name("windows_uia_smoke.ps1").read_text(encoding="utf-8")
        for token in ("$env:GITHUB_ACTIONS -ne 'true'", "$env:RUNNER_OS -ne 'Windows'",
                      "GetWindowThreadProcessId", "FromHandle($script:Handle)",
                      "ownerId -eq $script:App.Id", "root.Current.ProcessId -eq $script:App.Id",
                      "GetForegroundWindow() -eq $script:Handle", "GetClientRect", "ClientToScreen",
                      "Assert-OwnedScreenPoints", "GetAncestor($hit, 2) -eq $script:Handle",
                      "InvokePattern", "ValuePattern", "ScrollItemPattern", "Test-Helpers",
                      "Remove-Item Env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"):
            with self.subTest(token=token):
                self.assertIn(token, source)
        for forbidden in ("::RootElement", "SendKeys", "SetCursorPos", "--remote-debugging-port", "ExecutionPolicy Bypass"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

    def test_provider_filter_and_phase_receipts_preserve_the_actual_route(self):
        from pathlib import Path

        source = Path(__file__).with_name("windows_uia_smoke.ps1").read_text(encoding="utf-8")
        filter_start = source.index("function New-ProviderCondition")
        filter_end = source.index("function Test-Helpers")
        query = source[filter_start:filter_end]
        for token in ("::ControlTypeProperty", "::AutomationIdProperty", "::NameProperty",
                      ".AndCondition", ".OrCondition", "unsupported UIA control type"):
            self.assertIn(token, query)
        phases = ("return-home-link", "activate-project-link", "project-visible-markers",
                  "capture-project", "activate-generated-project", "generated-project-marker",
                  "capture-project-result", "direct-navigation-complete", "open-shared-directory",
                  "locate-directory-search", "set-directory-search", "activate-directory-guided-link",
                  "directory-guided-markers")
        locations = [source.index(f"Set-Phase '{phase}'") for phase in phases]
        self.assertEqual(locations, sorted(locations))
        phase_source = source[source.index("function Set-Phase"):source.index("function Get-OwnedRoot")]
        for token in ("current_phase", "last_completed_phase", "phase_elapsed_seconds", "Write-Receipt"):
            self.assertIn(token, phase_source)
        self.assertIn("failed_phase", source)
        self.assertIn("helper_checks = 21", source)

    def test_atomic_phase_checkpoint_uses_typed_null_and_does_not_prevent_cleanup(self):
        from pathlib import Path

        source=Path(__file__).with_name("windows_uia_smoke.ps1").read_text(encoding="utf-8")
        self.assertIn("File.Replace(pending, path, null)",source)
        self.assertIn("Guid.NewGuid().ToString",source)
        self.assertIn("[QuantAIWindow]::WriteAtomicText($receiptPath",source)
        self.assertIn("atomic initial phase write failed",source)
        self.assertIn("atomic phase replacement failed",source)
        self.assertIn("phase_checkpoint_error",source)
        self.assertLess(source.index("phase_checkpoint_error"),source.index("taskkill.exe"))
        self.assertNotIn("::Replace($pendingPath, $receiptPath, $null)",source)

    def test_directory_action_is_bounded_and_allows_only_documented_disclosure_patterns(self):
        from pathlib import Path

        source=Path(__file__).with_name("windows_uia_smoke.ps1").read_text(encoding="utf-8")
        for marker in ("ExpandCollapsePattern", "ExpandCollapseState]::Collapsed",
                       "TogglePattern", "ToggleState]::Off", '$AllowExpansion',
                       "PatternAction($pattern, $action, 15000)", "worker.Join(milliseconds)",
                       "navigation_passed = $true", "directory_passed = $true",
                       "killer.WaitForExit(15000)", "taskkill_timeout"):
            self.assertIn(marker,source)
        self.assertLess(source.index("navigation_passed = $true"),source.index("Set-Phase 'open-shared-directory'"))
        self.assertEqual(source.count("-AllowExpansion"),1)

    def test_uia_cleanup_is_owned_bounded_and_final_pass_requires_cleanup(self):
        from pathlib import Path

        source = Path(__file__).with_name("windows_uia_smoke.ps1").read_text(encoding="utf-8")
        for marker in ("Test-OwnedPreviewPath", "Remove-OwnedPreviewDirectory",
                       "ReparsePoint", "child.WaitForExit(15000)", "child.Kill()",
                       "profile_cleanup_attempts", "bounded owned cleanup did not remove probe"):
            self.assertIn(marker, source)
        self.assertNotIn("read-owned-trace", source)
        self.assertNotIn("Get-Content -LiteralPath $logPath", source)
        gate = source[source.index("$script:Result.passed = ($script:Result.navigation_passed"):]
        for marker in ("directory_passed", "process_exited", "profile_removed", "phase_checkpoint_error"):
            self.assertIn(marker, gate)

    def test_uia_is_required_and_cdp_is_independent_failure_diagnostic(self):
        from pathlib import Path

        workflow = (Path(__file__).resolve().parents[2]/".github/workflows/ci.yml").read_text(encoding="utf-8")
        uia = workflow.index("- name: Exercise actual Windows preview using native UI Automation")
        cdp = workflow.index("- name: Launch actual Windows WebView2 and exercise research navigation")
        self.assertLess(uia, cdp)
        self.assertIn("steps.windows_compile.outcome == 'success'", workflow[uia:cdp])
        self.assertNotIn("continue-on-error", workflow[uia:cdp])
        self.assertIn("always() && !cancelled()", workflow[cdp:cdp+420])
        self.assertIn("steps.windows_uia.outcome != 'success'", workflow[cdp:cdp+420])
        self.assertIn("id: windows_uia", workflow[uia:cdp])
        self.assertIn("windows_runtime_smoke.py", workflow[cdp:cdp+700])
        self.assertIn("windows_uia_smoke.ps1", workflow[uia:cdp])


class WindowsOwnedProfileCleanupCases(unittest.TestCase):
    def test_transient_lock_gets_bounded_retry_and_owned_profile_only(self):
        import shutil
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        from windows_runtime_smoke import retry_owned_profile_cleanup
        with tempfile.TemporaryDirectory(prefix="quantai-webview-ci-") as tmp:
            path=Path(tmp)
            (path/"fixture").write_text("synthetic")
            real_remove=shutil.rmtree
            with patch("windows_runtime_smoke.shutil.rmtree",side_effect=[PermissionError("locked"),None]) as remove:
                # A simulated successful syscall that left the profile is not success.
                outcome=retry_owned_profile_cleanup(path,attempts=2,delay_seconds=0)
                self.assertEqual(remove.call_count,2)
                self.assertEqual(outcome,{"state":"incomplete","attempts":2,"last_error":"PermissionError"})
            with patch("windows_runtime_smoke.shutil.rmtree",side_effect=[PermissionError("locked")]) as remove:
                original=remove.side_effect
                def remove_after_lock(target):
                    try:
                        next(original)
                    except StopIteration:
                        real_remove(target)
                    else:
                        raise PermissionError("locked")
                remove.side_effect=remove_after_lock
                outcome=retry_owned_profile_cleanup(path,attempts=3,delay_seconds=0)
                self.assertEqual(outcome,{"state":"complete","attempts":2,"last_error":"PermissionError"})
        with tempfile.TemporaryDirectory(prefix="not-owned-") as other:
            with self.assertRaises(AssertionError):
                retry_owned_profile_cleanup(Path(other),delay_seconds=0)
            self.assertTrue(Path(other).exists())


class IOSMultiDisplayCases(unittest.TestCase):
    def test_primary_display_selected_only_from_unambiguous_simctl_diagnostic(self):
        from ios_runtime_smoke import primary_display_hint

        error=("Detected file type from extension: PNG\nCannot choose between 2 displays. Specify one with --display:\n"
               "    --display=3  LCD-1 (primary-1) 2007x2853\n    --display=1  LCD (primary) 1398x2034\nInvalid argument\n")
        self.assertEqual(primary_display_hint(error),{"id":"1","width":1398,"height":2034})
        self.assertIsNone(primary_display_hint(error.replace("(primary-1)","(primary)")))
        self.assertIsNone(primary_display_hint(error.replace("(primary)","(secondary)")))
        self.assertIsNone(primary_display_hint("unrelated screenshot failure --display=1 LCD (primary) 1398x2034"))

    def test_actual_primary_retry_and_png_dimension_check(self):
        import struct
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        from ios_runtime_smoke import capture_home
        error="Cannot choose between 2 displays. Specify one with --display:\n --display=3 LCD-1 (primary-1) 2007x2853\n --display=1 LCD (primary) 1398x2034\n"
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.png"
            result={}
            calls=[]
            def fake(*parts):
                calls.append(parts)
                if len(calls)==1:
                    raise RuntimeError(error)
                path.write_bytes(b"\x89PNG\r\n\x1a\n"+b"\x00\x00\x00\x0dIHDR"+struct.pack(">II",1398,2034))
            with patch("ios_runtime_smoke.cmd",side_effect=fake):
                capture_home("synthetic-device",path,result)
                capture_home("synthetic-device",path,result)
            self.assertNotIn("--display=1",calls[0])
            self.assertIn("--display=1",calls[1])
            self.assertIn("--display=1",calls[2])
            self.assertEqual(result["screenshot_dimensions"],[1398,2034])
            path.write_bytes(b"\x89PNG\r\n\x1a\n"+b"\x00\x00\x00\x0dIHDR"+struct.pack(">II",2007,2853))
            with patch("ios_runtime_smoke.cmd"):
                with self.assertRaises(ValueError):
                    capture_home("synthetic-device",path,result)

    def test_prefer_supported_conventional_phone_to_precreated_duo(self):
        from ios_runtime_smoke import choose_device_type

        types=[{"name":"iPhone 17 Pro","identifier":"phone"},{"name":"iPhone Duo","identifier":"duo"}]
        registered=[{"name":"iPhone Duo","deviceTypeIdentifier":"duo"}]
        self.assertEqual(choose_device_type(types,{"supportedDeviceTypes":["phone","duo"]},registered)["identifier"],"phone")
        self.assertEqual(choose_device_type(types,{"supportedDeviceTypes":["duo"]},registered)["identifier"],"duo")


class AndroidRenderedFrameCases(unittest.TestCase):
    def test_white_and_dark_blank_frames_are_rejected_but_branded_content_passes(self):
        import io

        from android_runtime_smoke import screen_quality
        from PIL import Image, ImageDraw

        def encode(im):
            buffer=io.BytesIO()
            im.save(buffer,format="PNG")
            return buffer.getvalue()

        for color in ("white","black","#05090c"):
            with self.subTest(color=color):
                self.assertFalse(screen_quality(encode(Image.new("RGB",(360,800),color)),360,800)["visible_content_pixels"])
        content=Image.new("RGB",(360,800),"#05090c")
        draw=ImageDraw.Draw(content)
        for i in range(18):
            # Varied contrast, repeated card details; deterministic synthetic pixels only.
            x=30+(i%3)*105
            y=130+(i//3)*80
            draw.rectangle((x,y,x+64,y+14),fill=(150+i*5,180-i*5,80+i*8))
            draw.rectangle((x,y+25,x+65,y+45),outline=(40,125+i*3,130+i*3),width=2)
        self.assertTrue(screen_quality(encode(content),360,800)["visible_content_pixels"])
        with self.assertRaises(RuntimeError):
            screen_quality(encode(content),1080,2400)

    def test_thin_light_content_not_averaged_out_by_coarse_sampling(self):
        import io

        from android_runtime_smoke import screen_quality
        from PIL import Image, ImageDraw

        image=Image.new("RGB",(1080,2400),"#05090c")
        d=ImageDraw.Draw(image)
        # Thin, deterministic synthetic lines over several dark panels.
        for j in range(8):
            y=280+j*230
            d.rounded_rectangle((90,y,990,y+180),radius=8,fill=(12+j,25+j,32+j),
                                outline=(29+j*6,61,70+j*3),width=2)
        for i in range(20):
            x=135+(i%3)*28
            y=320+i*75
            d.line((x,y,x+550-(i%4)*60,y),fill=(208,227,230),width=4)
        coarse=image.crop((54,240,1026,2160)).resize((72,128),Image.Resampling.BOX)
        pixels=list(coarse.get_flattened_data())
        self.assertLess(sum(max(rgb)>130 for rgb in pixels)/len(pixels),.004)
        encoded=io.BytesIO()
        image.save(encoded,format="PNG")
        result=screen_quality(encoded.getvalue(),1080,2400)
        self.assertEqual(result["sample_grid"],[144,256])
        self.assertTrue(result["visible_content_pixels"])
        self.assertGreaterEqual(result["light_fraction"],.004)

    def test_native_foreground_classifies_own_activity_without_returning_other_app(self):
        from android_runtime_smoke import foreground_state

        self.assertEqual(foreground_state("topResumedActivity=ActivityRecord{a u0 org.quantai.research.preview/.MainActivity}"),"preview")
        self.assertEqual(foreground_state("mResumedActivity: ActivityRecord{a u0 org.quantai.research.preview.other/.MainActivity}"),"other")
        self.assertEqual(foreground_state("secret unrelated content"),"unknown")
