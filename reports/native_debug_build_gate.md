# Native debug compilation gate — 2026-12-28

Scope: a new development-only CI candidate, after the verified native source-generation
milestone. No production deployment, app-store publishing, paid services, release signing,
financial-data upload, or real trading. The standard GitHub-hosted runners are free for
public repositories according to the [GitHub hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
The checkout, download and upload actions use full pinned commits. Only verified root
web assets and small build receipt/Cargo lock artifacts move between jobs.

| Platform | Hosted target | Actual gate when executed |
|---|---|---|
| Android | Ubuntu 24.04, existing SDK37 platform, JDK21 | Gradle-pinned `assembleDebug`; independently verify every root web file inside the resulting APK ZIP, no extra public files beyond two expected Cordova shims |
| iOS | Standard `xcode-27` macOS runner | Generic iOS simulator Debug build with code signing disabled; match every copied public file in the built `.app`; check Mach-O executable header |
| Windows desktop | Windows 2025 runner; Rust 1.92.0 | Resolve and retain Cargo.lock, compile Tauri local debug PE executable with no bundler or signing; validate output format/hash, stage checked before compile; no claim of extracting embedded assets |

Source basis: [Capacitor Android](https://capacitorjs.com/docs/android), [Capacitor iOS](https://capacitorjs.com/docs/ios), [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/), [Xcode 27 standard runner](https://blog.github.com/changelog/2026-10-15-xcode-27-runner-image-generally-available/), and [Ubuntu 24.04 runner inventory](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md).
No Android SDK names are fabricated or locally aliased; the job checks for the official runner-installed `android-37.0` or `android-37` platform and lets the official toolchain report the actual compiler result. A missing platform or compiler is a blocker, not a pass.

The pre-existing hosted exact web/browser and native source checks remain prerequisites.
Matrix jobs fail independently; running native jobs finish, while newer pending candidates may supersede older pending jobs.
The binary verifier has two additional synthetic unit cases (ZIP entries and PE header),
plus the four prior source policy cases. These are unit cases, **not compiled app evidence**.
At commit preparation, the platform-specific compilers were not available on the local cloud
computer. The new hosted debug jobs must actually execute successfully, and subsequent
emulator/physical device tests must measure native deep-link, reload, accessibility, offline,
local file and permissions behavior. Production signing/billing/licensing are not part of this gate.


## First actual hosted compiler results — 05:22 UTC

[Review CI run 163](https://github.com/Rameshwor34/quantai/actions/runs/52229900301),
revision `834dfb52e20881bf7f25d0f2c81dcd96bcf763b3`, completed lint-and-test,
web-build including native source-only preview, and secret-scan successfully.
The Xcode 27 iOS debug simulator compilation succeeded; its unsigned `.app`
contained all 525 expected frontend files byte-for-byte, with only the two
official Cordova shims. Windows Rust 1.92.0 compilation succeeded; the resulting
16,962,048-byte PE executable SHA-256 was
`4f2387a0023847084a013aa62c41c21fb721f508f304f442287258a8e63eb9cb`.
The exact Windows CI Cargo.lock (98,728 bytes, SHA-256
`2f6a2113249447bf9cca17a809ea1ce96283acc6a105c2cb15b5c635619da437`) was recovered from
the published workflow receipt archive and checked against its artifact SHA-256.
All 388 nonlocal package entries are crates.io registry dependencies with checksums;
one root package is local. That exact lock is now reused instead of resolving fresh
versions during debug compilation. This is reproducibility evidence, not a native
vulnerability audit or proof of embedded Windows assets matching every file.
Android failed **before application compilation** while official Maven Central
returned HTTP 429 during Gradle classpath artifact resolution. Do not treat this
as either a successful build or a confirmed Android code or SDK defect. Do not
substitute a mirror or aggressively retry; allow provider cooldown. See the exact
artifact-reconciled observations in `reports/native_hosted_debug_evidence.json`.

The next candidate adds bounded native runtime tests on the same CI-only host.
Windows launches the actual debug binary with an ephemeral WebView2 profile and
loopback CDP port for Playwright verification of the home, guided rehearsal, actual
menu click, three-family generated project, and route reload. The iOS runner creates
a disposable compatible simulator, installs and launches only the CI preview, checks
two app-specific home text markers with local Vision OCR, captures the screenshot,
and deletes the simulator. These tests are pending real hosted execution; local
syntax and marker checks do not prove runtime success. No native release binary,
store submission or physical-device claim is made.


## Android normal hosted retry succeeded — 05:39 UTC

[CI run 164](https://github.com/Rameshwor34/quantai/actions/runs/52232470190),
revision `372173d7a6f2066291d7b9ff3f887146137edec5`, Android job 161525213718:
`BUILD SUCCESSFUL` in 1m2s; actual debug APK 9,588,946 bytes, SHA-256
`f4c0bcb73126481303860a9bd65336e38f73cfcf810a3b31427f7b6e6747b9db`. All 525 frontend
files matched this run's verified staged bytes; only the two expected Cordova shims
were extra. The observed packaged manifest permissions were Internet and the app-specific
`DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`, not new user-sensitive permissions. The
artifact archive digest independently matched, and the exact receipt is recorded in
`reports/native_hosted_debug_evidence.json`. This was a later normal build from the
same official dependency repositories; the earlier HTTP 429 failure remains recorded.
Android, Windows and iOS simulator have now each compiled in hosted CI, with APK/iOS
asset byte verification; Windows was a PE/header and pre-compile asset-stage check.
These builds occurred on successive review revisions, not a single all-platform release,
and none establishes installation, physical-device navigation or store release readiness.
Running native platform jobs are allowed to finish when a later commit arrives; new
pending jobs may supersede other pending candidates, to limit duplicate compilation.

## Windows compile succeeded; actual runtime gate failed — 05:43 UTC

[Windows job 161525213742](https://github.com/Rameshwor34/quantai/actions/runs/52232470190/job/161525213742)
compiled a 16,962,048-byte debug executable (SHA-256
`de27d8850994d42fea34c29e77bf2638160e13b57c256a7d0a5065e9d37d0be0`). The runner
started the process but could not find the expected local WebView2 target during the
bounded startup wait. The independently retrieved artifact ZIP matched the published
SHA-256 `18d6988202183bc5a2d4731192ac1bfa5bed905f3574e72fa9faba533fd5b2a7`; its
runtime receipt is explicitly failed, with zero route checks and no screenshot. Its
Cargo lock matches the tracked exact lock after CRLF-to-LF normalization; both raw
digests are retained. Do not diagnose a blank native UI, nor claim it rendered, without
an observed target. The web smoke and native compiler result remain separate gates.

The next candidate removes the unnecessary desktop development-server URL; only local
staged assets are configured. The pinned Tauri 2.13.1 resolver already supports
`/path/index.html` for exported directory routes, so no speculative replacement router
is added. The smoke now reports whether its isolated loopback CDP endpoint responded,
what type of target was returned, and opted-in debug CI process page-load milestones
without URL query strings or debugger connection details. A direct loopback opener
avoids inherited HTTP proxies. Trace messages compile into debug builds only, require
both CI and a dedicated trace environment flag, and do not grant any bridge capabilities.
The exact prior failure remains unchanged. New native runtime success must be observed
in hosted CI, not inferred from local config/diagnostic unit tests.

References: [Tauri config](https://v2.tauri.app/reference/config/), [Tauri 2.13.1 asset resolver](https://docs.rs/crate/tauri/latest/source/src/manager/mod.rs),
[official Microsoft WebView2 debugging](https://learn.microsoft.com/en-us/microsoft-edge/webview2/how-to/debug-visual-studio-code),
[Playwright WebView2](https://playwright.dev/python/docs/webview2).

## iOS screenshot proves home render and exposes a native safe-area defect — 05:52 UTC

[iOS job 161525213791](https://github.com/Rameshwor34/quantai/actions/runs/52232470190/job/161525213791)
compiled the iOS simulator bundle and matched all 525 staged frontend files, then
created, booted, installed and launched an iPhone 18 Pro (iOS 27.2) disposable simulator.
The independent download of [artifact 18025652588](https://github.com/Rameshwor34/quantai/actions/runs/52232470190/artifacts/18025652588)
matched its published ZIP SHA-256 `5825cd4681781294b630d82bd84f69e571f21376c551290d08bde4e0b6165d88`.
An actual 1206×2622 screenshot (SHA-256 `e50e715c8915f2262f085c2bae57645f750996700d8176f3d42156189d9c6acf`)
visibly shows the QuantAI landing heading, four research action links and correctly
rendered body. The status bar, however, obscures the sticky header branding and Browse
tools control. This is a genuine device-form-factor UI defect, not a black screen.
The original automated test remains failed because executing the interpreted Swift OCR
helper timed out after 45 seconds. The simulator was deleted successfully. No native
link activation or physical-device pass is claimed.

The candidate explicitly enables the standard viewport-fit cover behavior and uses
safe-area variables for the header, left/right app content, footer, focused skip link and
absolute tool directory. A resize observer measures the actual sticky header so the
menu stays within the usable screen when it wraps or the window rotates. The mobile
safe-area geometry browser probe uses known synthetic insets, including portrait and
landscape; actual iOS safe-area behavior must still be checked on a new simulator
screenshot. The OCR helper is compiled once before simulator start, retains a bounded
launch and receipt, and now requires the visible Browse tools marker below an explicit
normalized top band as well as the rendered home heading. It does not claim exact
native safe-area measurement or button interaction from text recognition alone.

Sources: [WebKit safe-area guidance](https://webkit.org/blog/7929/designing-websites-for-iphone-x/),
[Next.js viewport metadata](https://nextjs.org/docs/app/api-reference/functions/generate-viewport),
[Capacitor native system bars](https://next.capacitorjs.com/docs/apis/system-bars).

A second Windows run, `92c5f4fb37c146e048c37a94247ffc255f08050f` [job 161530205033](https://github.com/Rameshwor34/quantai/actions/runs/52233954339/job/161530205033),
compiled but the temporary WebView2 profile still had a locked file during cleanup,
preventing the old script from writing its runtime receipt. This newer log is explicit
that WebView2 created a profile; it does not establish that the app rendered. The
new diagnostic changes separately preserve startup and cleanup outcomes.

## Android native navigation candidate

Use official [Android SDK system-image tools](https://developer.android.com/tools/sdkmanager),
[AVD manager](https://developer.android.com/tools/avdmanager), [emulator command line](https://developer.android.com/studio/run/emulator-commandline),
and [GitHub standard Linux runner hardware acceleration](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
The new Android gate installs the official `system-images;android-35;default;x86_64`
AOSP image on a standard public CI runner and boots a newly created disposable AVD;
API 35 is a compatibility target, not the API 37 target SDK. No Google account, physical
device, real client data, GPS/camera access or release credentials are used. The script
refuses any pre-existing device, verifies emulator identity / API level, uses a single
explicit emulator serial, installs only the generated debug APK, and chooses actual
tap coordinates from visible app-owned accessibility nodes. It checks home, guided
rehearsal first generated step, native Back, local project launcher and generated project
result; captures native screen PNG digests and retains failure receipts. The isolated
AVD is stopped and deleted, and tests do not enable the remote debugging bridge.
The two new parser unit cases reject foreign and invalid/zero-area nodes. They do
not establish that the emulator boots or that native app screens pass; only hosted
execution and actual screenshots can establish those facts. No store publication,
physical-device or licensed financial product claim follows from this gate.

The subsequent [iOS job 161530205732](https://github.com/Rameshwor34/quantai/actions/runs/52233954339/job/161530205732) selected a different iPhone Duo simulator on the same 27.2 runtime and failed at app launch (NSPOSIXErrorDomain code 3, no process handle). No screenshot was captured. The revised selection prefers the previously observed compatible iPhone 18 Pro when the runtime supports it; a synthetic test checks that pre-created device inventory cannot override that choice. This is a repeatability correction, not proof the failure was caused by the model or that a future launch passes.

## Windows diagnostics separate local load from inspection transport — 06:03 UTC

[Windows diagnostic job 161533484989](https://github.com/Rameshwor34/quantai/actions/runs/52235102486/job/161533484989) for `ebe979c091df402085d1edf038b9a8a401160b3d` compiled the debug app, observed `native-start`, `native-setup`, actual local root HTTP page-load `Started` and `Finished`, and the process remained alive until cleanup. The isolated CDP endpoint returned zero responses (`URLError`) during the bounded startup wait. Exact independently downloaded ZIP SHA-256 `0be30d7470c0a85d8c92742c0ed3b1afd51d47c836fcfc2f79fd2ec428499fd3`; the runtime receipt is still a failure with zero text/render/route checks. This is evidence that the app initialized and the WebView loaded a local root document, not visual verification. The outstanding issue is the inspection transport; avoid disabling browser security or assuming a blank screen. The next separate gate should use Windows' own accessibility automation against the CI-owned native window and actual cropped screenshots without requiring CDP. Retain all transport failures.

### Browser safe-area probe caught a second concrete defect

The first production root candidate compiled and typechecked with all 46 static pages and 323 unchanged data files. The first synthetic-inset probe timed out waiting for a header measure and observed the landscape footer before scrolling had completed. After instrumenting the harness and checking the actual final scroll, its real Chromium 158 rerun passed landscape but identified a material portrait navigation defect: synthetic top inset 62px, sticky header actual height 148.5px, cached measured height 86.5px, and absolute directory bottom beyond the 34px reserved bottom inset. An independent browser diagnostic showed the header Browse tools control was at y=71px (inside the safe area), so this is specifically a menu-height measurement race, not a blank route. The failure receipts and subsequent correction are retained in `reports/native_safe_area_validation.json`.

Measure the header content and border only; add the live top safe-area inset separately in CSS for directory height and scroll padding. This does not depend on a ResizeObserver notification when only the safe-area padding changes. Observe the inner content in addition to the header for wrap/resizing. The exact corrected production export and new actual iOS screenshot require reruns.

The next old-source iOS diagnostic run ([job 161533485485](https://github.com/Rameshwor34/quantai/actions/runs/52235102486/job/161533485485)) again selected iPhone 18 Pro / iOS 27.2 and timed out executing interpreted OCR after taking the screenshot. This is before the compiled OCR helper and safe-area correction; neither later fix has passed hosted testing yet.

### Hosted responsive geometry passed; unrelated landing harness regression

[PR run 52237817347 / web job 161540127096](https://github.com/Rameshwor34/quantai/actions/runs/52237817347/job/161540127096) for `a45e1d4` ran the published-scope static export on Chromium 151.0.7922.34. Independently downloaded navigation artifact 18027545858 matched the published ZIP SHA-256 `fd69168fcb8f99a7f8ec9b1bafc61ee31f2b7fffea419e3ef585deef6a656c0c`; the internal JSON SHA-256 was `eb23c8097b6189287a87766f2aa3dfbb3611788c26b0f2d070c4b5c6dbd9e7e1`. Both synthetic safe-area cases passed with actual header measurement equal to the calculated value (169px portrait with 62px top inset; 86.5px landscape with 44px side insets), a directory ending within the reserved bottom inset, actual Project Launcher navigation and footer placement. This is browser geometry with synthetic insets, **not native physical device verification**. Exact selected receipts are in `reports/native_safe_area_validation.json`.

The overall navigation gate was 132/134, not green: both delayed Source Preflight landing checks failed because Playwright 1.62 passed the Request as a second positional argument, replacing the default recording list. The production export, normal routes, lint-and-test and secret-scan passed, but native jobs did not start. Correct the test harness using a single-positional-argument closure; a regression runs against the installed pinned Playwright argument mapper with two separate lists, three synthetic requests and actual async continuation mock, not a browser. Local full browser retest was blocked by the fresh cloud environment's npm integrity errors and official browser download unavailable; no alternate unverified package source or browser was used. Hosted checks must run on the new revision.

### Corrected hosted web gate passed on both deployment scopes

[PR run 52243150608 / web job 161557042376](https://github.com/Rameshwor34/quantai/actions/runs/52243150608/job/161557042376) for `71efd46` passed 134/134 navigation and 8/8 workflow checks on each of the root and `/quantai/app/` static exports: 268/268 whole navigation and 16/16 workflow checks combined. Both injected portrait/landscape safe-area cases passed on each export; actual directory links arrived at Project Launcher, header measurement reconciled, menu and footer avoided reserved bounds. All four delayed Source Preflight checks intercepted real local `index.txt` requests, sampled nonblank content and completed reload. Exact independently retrieved browser ZIPs and receipt digests are in `reports/native_safe_area_validation.json`; 323 public demo artifacts retained snapshot `ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418`. Native source-preview staging matched 525 exact frontend files on Android and iOS. This is no claim of a physical OS cutout, actual native UI or screen-reader conformance.

### Independent Windows native UI Automation candidate

The prior native CDP smoke repeatedly saw Tauri/WebView local document-load traces but no usable loopback target; it did not establish either successful navigation or an actual blank page. The separate Windows-only CI test `apps/native/windows_uia_smoke.ps1` uses the Microsoft [.NET UI Automation element](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.automationelement?view=netframework-4.8.1), [Invoke and other control patterns](https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-control-patterns-overview), [per-thread DPI context](https://learn.microsoft.com/en-us/windows/desktop/api/winuser/nf-winuser-setthreaddpiawarenesscontext), and [client-area screen capture](https://learn.microsoft.com/en-us/dotnet/api/system.drawing.graphics.copyfromscreen?view=netframework-4.8.1). It requires hosted Windows CI, a newly launched exact preview executable, and a process-owned window handle; searches only its subtree, selects enabled unambiguous visible actions, acts through Invoke/Value/ScrollItem patterns, and never uses browser debugging flags, global mouse/keyboard input or desktop-tree discovery. It takes only foreground preview client-area screenshots with same-window ownership checks before/after, physical coordinate alignment, nine interior root-window checks and nonblank pixel sampling, and stores PNG hashes and observed synthetic markers. It exercises home, actual guided rehearsal activation, generated step, shared directory/search activation, Project Launcher and generated result. Cleanup targets only the owned process tree and its unique preview profile; a locked profile or failed actual action is a failed gate. The CDP step still independently executes even if the UIA step fails and is not marked optional. Static local policy/unit tests passed (14/14 native Python checks), but Windows PowerShell/.NET UIA and runtime are not present in this Linux cloud environment; the nine native helper boundary cases and all actual UI interactions must run on the hosted Windows VM. The source candidate is not evidence of a successful Windows UI test until then.

### Android actual runtime prerequisite failure, not an app-render failure

The [`71efd46` Android job 161559566679](https://github.com/Rameshwor34/quantai/actions/runs/52243150608/job/161559566679) compiled the 9,594,314-byte APK and matched all 525 public frontend files (stage SHA `4f56cf824ad18d4db9b240381b9e42ce433f6a21096e9c494e602e62fd1c4ef5`); independently retrieved artifact 18028702301 matched ZIP SHA `2458d97334fd0c9d6a059cc56acc105c488c820052374c72d968a670ab49b078`. The official emulator executable failed at the initial `-version` call with exit 127: QEMU could not load `libpulse.so.0`. The runtime receipt contains no boot/install/route checks. The candidate installs Ubuntu Noble's official [libpulse0 client library](https://packages.ubuntu.com/noble-updates/amd64/libpulse0/filelist) (no audio daemon or added app permission), records its installed package version, checks the expected library file and leaves all API35 AOSP/identity/actual route requirements intact. This must be rerun; no Android render or usability pass is implied.

### iOS launched successfully, screenshot command needed the actual primary display

[`71efd46` iOS job 161559567271](https://github.com/Rameshwor34/quantai/actions/runs/52243150608/job/161559567271) compiled the exact 525-file simulator preview, compiled the Swift Vision helper, booted the iOS 27.2 iPhone Duo, installed the preview and returned a successful process launch. `simctl io screenshot` then failed with an explicit two-display ambiguity, not a screenshot showing a blank app: display 3 LCD-1 (primary-1) 2007×2853 and display 1 LCD (primary) 1398×2034. No screenshot or OCR result existed. The runner deleted its owned simulator. Independently retrieved artifact 18028533895 matched ZIP SHA `eab928e8f6a3b7f3eeda542c6beeb093746bc40dfeed0cc9613921bcfb2da320`; see the exact nested receipts in `reports/native_hosted_debug_evidence.json`.

The correction prefers an available compatible conventional iPhone when the known preferred iPhone 18 Pro is absent. If Apple's [simctl command](https://developer.apple.com/documentation/xcode/xcode-command-line-tool-reference) reports an ambiguous display, select **only** the unique `(primary)` entry explicitly listed by the actual error, retry with that `--display=<id>`, preserve its dimensions and validate the PNG header against them. Multiple/no exact primary records fail closed; unrelated errors do not trigger a retry. The actual compiled OCR and home/nav-marker requirements remain unchanged. The iOS cleanup gate now also fails for unconfirmed owned simulator deletion or OCR temporary-file cleanup instead of passing when cleanup has failed.

The independently retrieved Windows artifact 18028438204 (ZIP SHA `e6f0de1f9bc2617740ee5348b0764d6ec57570193017658bce5af5c9078fe8f9`) confirms old CDP zero responses and the incomplete owned temporary profile cleanup, not lack of actual rendering. The new CDP cleanup retries only the existing uniquely created CI profile directory after its own process cleanup, accounts for transient lock release, and still fails with a bounded diagnostic if any files remain. No global process discovery or termination was added. All 18 local native policy/diagnostic cases passed, including the new simulator-primary parser, actual command-shape/PNG dimension mock, conventional-phone selection and owned cleanup retry/negative controls. These are unit tests, not a simulator or Windows visual pass. Hosted execution of these fixes is still required.

### Native screenshots identify startup and Back defects; Windows actually renders

Two independent Android API35 hosted emulator runs ([f02 run](https://github.com/Rameshwor34/quantai/actions/runs/52244775157/artifacts/18028789207) and [c908 run](https://github.com/Rameshwor34/quantai/actions/runs/52245732005/artifacts/18029923935)) compiled and installed the debug APK, tapped the visible Start guided rehearsal action, rendered a readable dark rehearsal and displayed the generated first-step result. Both initial home screenshots, however, were white in the application content area even though the accessibility tree contained the home marker. Both native-Back tests then failed to recover the home marker; the project route was not exercised. White-frame duration is unknown. Independently downloaded artifact ZIPs, internal receipt and PNG hashes, actual dimensions and candidate pixel sample metrics are preserved in `reports/native_hosted_debug_evidence.json`. Both white frames fail the candidate gate; all four actual dark rehearsal/result frames pass it.

The Android source candidate introduces a dark branded native startup cover with explicit bounded retry, reveals the preview only after a fixed local DOM readiness check and Android WebView's documented visual-state callback, and retains normal OS Back except for an actual preceding same-origin local WebView history entry. No forced home navigation, new bridge privilege or network capability is introduced. The actual smoke now requires fresh app-owned accessibility markers around a nonblank screenshot, records rejected frames and classifies foreground ownership before/after native Back. Twenty Python cases, two generator boundary cases and fifteen pure Java history-policy cases passed; Java source syntax was independently parsed and full Ruff passed. Android SDK compilation and corrected full emulator navigation remain future hosted gates, not successful outcomes.

Separately the [actual Windows UIA artifact](https://github.com/Rameshwor34/quantai/actions/runs/52244775157/artifacts/18030346861) contains three independently inspected readable native client-area screenshots (home, Guided Rehearsal, first generated result) and nine passing native ownership/boundary helpers. The eight-minute UIA step timed out before confirmed project navigation or cleanup; its CDP transport independently failed. The partial receipts and hashes are preserved. This proves those specific native screens rendered, not a complete Windows runtime, accessibility, store or production release gate.

The Windows timeout left the last validated screen but not the precise failing action. The next candidate writes an atomic phase checkpoint before each actual control search, invocation, screenshot and cleanup, retaining the last completed phase and elapsed durations even when the external runner interrupts the process. It uses Microsoft's documented [PropertyCondition](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.propertycondition), [AndCondition](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.andcondition) and [OrCondition](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.orcondition) to restrict prefix and ID tests to known local UI control types, rather than enumerating the full WebView tree for directory links/inputs. The hosted UIA step has a 13-minute bounded budget (previously eight); all actual route, pixel, ownership, ambiguity and cleanup gates remain required, and CDP still runs independently. The 21 local native Python checks and full Ruff passed; 13 native helper cases and the new Windows UIA walkthrough still require the real hosted runner. The earlier timeout's exact cause remains unproven.

The 3d0 Android repair candidate did **not** reach native compilation: [hosted web-build job 161574358300](https://github.com/Rameshwor34/quantai/actions/runs/52248610135/job/161574358300) failed closed while generating Android source, because the real pinned Capacitor package has an Activity lifecycle override rather than the earlier empty test fixture. The official [Capacitor 9.2.1 template](https://github.com/ionic-team/capacitor/blob/9.2.1/android-template/app/src/main/java/com/getcapacitor/myapp/MainActivity.java) establishes the exact expected superclass, imports and edge-to-edge initialization. The corrected installer accepts that one structure with whitespace variations, preserves its existing edge-to-edge initialization in the custom Activity, and rejects both the obsolete empty stub and modified lifecycle logic. Three generator boundary tests, 21 Python checks and full Ruff passed. The actual hosted scaffold, SDK build and complete runtime route tests remain required.

### Real iPhone 18 Pro launch passed; three hosted defects localized

* [f111 iOS job 161579517130](https://github.com/Rameshwor34/quantai/actions/runs/52249618052/job/161579517130) succeeded in iOS 27.2: actual debug app compiled, installed and launched, OCR recognized both home and Browse tools, navigation clear of conventional status band, and owned simulator cleanup completed. Independently inspected 1206x2622 screenshot shows legible branded app home; artifact 18031447410, exact ZIP and PNG SHA-256 in the evidence JSON. This is a real simulator home-render pass, **not** a button journey or iOS release pass.
* [a855 iOS job 161581228399](https://github.com/Rameshwor34/quantai/actions/runs/52250049785/job/161581228399) compiled and launched on iPhone Duo; its exact 1398x2034 primary display screenshot instead has the app pane on the left and status clock/Wi-Fi on the right. The top-band test failed and owned simulator cleanup was unverified; that receipt stays negative. Candidate OCR records bounded rectangles locally and requires the exact independently inspected Duo primary display geometry plus actual time label in the separate right strip and a positive gap to the wholly left-paned Browse tools label. Unknown multiframe geometry or missing/overlapping clock/navigation remains rejected; the conventional top-band threshold is unchanged. Cleanup retries only the exact newly created simulator, attempting deletion even if shutdown times out, and optionally confirms its absence from simctl's own list.
* [f111 source-only gate](https://github.com/Rameshwor34/quantai/actions/runs/52249618052/job/161577593015) passed the corrected Capacitor generator and exact 525-file payload, with branded background and both Java host hashes independently confirmed. Android SDK compilation then failed in both f111 and a855 because the inherited Capacitor 9.2.1 `onDestroy()` is public: the candidate matches that visibility without changing cleanup behavior. A regression assertion checks the generated Java source.
* Windows f111/a855 UIA helper failed before launching route actions. Microsoft's [PropertyCondition implementation](https://github.com/dotnet/wpf/blob/main/src/Microsoft.DotNet.Wpf/src/UIAutomation/UIAutomationClient/System/Windows/Automation/PropertyCondition.cs) confirms the constructor normalizes a managed ControlType to its integer ID for the native provider. The corrected self-test still verifies exact property and hyperlink control type, now comparing the actual normalized integer ID. Prior c908 real three-screen partial run repeated, and its separate CDP profile cleanup completed; f111/a855 repeated that successful cleanup but no CDP endpoint. UIA full route and CDP remain separate failing/pending gates.

### Native iOS button-journey gate added (candidate, not a run yet)

A real iPhone 18 Pro home screenshot is insufficient to prove route activation. The independent CI-only XCUITest uses Apple's [XCUIElement query/tap and screenshot APIs](https://developer.apple.com/documentation/xcuiautomation/xcuielement) and [XCTest result attachments](https://developer.apple.com/documentation/xcuiautomation/xcuiscreenshot). It adds exactly one test-only target and scheme to the freshly generated pinned Capacitor 9.2.1 SPM project, never a user-maintained or published app target. Actual actions are restricted to unique visible, enabled, hittable app-owned links/buttons. The synthetic route exercises home, Start guided rehearsal, Run next step, the actual QuantAI home link, Validate local files, and Run generated examples; it captures six actual app-wide screenshots only after route-specific visible markers and a content-pixel gate. The second independent Python gate validates the exact named successful test, six unique safely exported XCUITest PNGs, image dimensions, hashes and independently computed nonblank pixel metrics. App public-stage bytes and executable identity are checked before and after the actual test. It uses only a disposable CI-created simulator, separate from the independent OCR home gate, and confirms scoped cleanup; no raw private files, credentials, physical devices or release signatures.

Local verification: the official upstream SPM project from tag 9.2.1 (SHA-256 `f2c009eab59aad4489ef38162bd64241a36ece91e11d31d616c305c6c98fda54`) with only generated bundle ID substituted parsed successfully with the independent OpenStep parser before/after patch. Exactly 13 new target objects were added (38 → 51); original production target, build phases and other original objects unchanged except the required root/group/target references. The test scheme XML was parsed and references exactly the generated UI test target and the existing app macro expansion. Both Swift files passed a local syntax parser; Swift/XCTest platform typechecking, Xcode test target build and actual six-screen execution still require hosted macOS CI. Three local tests cover project anchors, exact test-count/identifier checks, nonblank attachment admission, partial receipts, duplicates, path traversal and blank frames; full Ruff passed.

### Actual Android startup, native Back and project result now visibly render

[2042 Android job 161599832398](https://github.com/Rameshwor34/quantai/actions/runs/52255728287/job/161599832398) compiled the corrected host, verified the APK payload, installed/launched the real API35 emulator, captured an actual clean dark home, successfully navigated to Guided Rehearsal, executed one generated step, returned to home using the actual native OS Back (preview remained foreground), activated Project Launcher, and executed the generated example. The project result accessibility marker was present on all final capture attempts. Independently downloaded [artifact 18033418119](https://github.com/Rameshwor34/quantai/actions/runs/52255728287/artifacts/18033418119) matches ZIP SHA-256 `1f6461e9e1702433fc98dbdee6413b51a02dc6a7d0638be045bf7ffc4b8b99da`; its rejected final PNG was independently inspected: the status, Project Manifest and actual generated strategy result are visibly legible. The original hosted automated gate still failed because all eight identical final frames had sampled light fraction 0.003472, under its 0.004 threshold; no native complete pass is asserted.

The fix does **not** lower qualification thresholds: double the coarse sample in both axes (72×128 → 144×256), retaining the same dark/light/palette/dominant-color cutoffs and fresh app-owned markers. A deterministic thin-line-on-dark regression demonstrates text-like detail averaged away by the coarse grid but admitted by the finer grid with unchanged thresholds. Six actual repaired journey screens including the final result pass independent replay of the exact recorded image bytes; both previously known all-white startup frames continue to fail, and the prior passing dark frames also pass. The two independently inspected actual iOS home screenshots likewise pass. Exact old receipts, rejected-frame hashes and new per-image replay metrics are preserved in the evidence JSON. Native SDK full automated walkthrough still must rerun; this is independently verified actual rendering of the six exercised screens, not store/device or financial acceptance.

### Windows provider tests passed; checkpoint writer fixed without weakening the route test

[2042 Windows job 161599832330](https://github.com/Rameshwor34/quantai/actions/runs/52255728287/job/161599832330) compiled and passed all 13 actual .NET UIA boundary helpers, confirming the corrected integer control-type comparison. The app window launch advanced to the next phase, but the second atomic checkpoint write failed in the PowerShell call to File.Replace with an invalid path-form argument. The exact artifact 18034866279 (ZIP SHA `c19e39f84e02ab5005b48cd5eaeaee7ea501a2cd463834a1cc7c4ac49af27484`) retains only the initial checkpoint and no new route checks. CDP remained independently unavailable with cleanup complete. The candidate moves atomic replacement into a typed C# helper passing the documented [null destination backup parameter](https://learn.microsoft.com/en-us/dotnet/api/system.io.file.replace?view=netframework-4.8.1) without PowerShell's string argument conversion; it uses a unique same-directory pending file. Two actual filesystem self-tests exercise creation and replacement before native launch, and a checkpoint failure cannot bypass owned preview process/profile cleanup. The local 25 native Python policy/marker cases and Ruff passed; the 15 Windows-specific helpers and actual route need the next hosted run.

[2042 iOS job 161599832411](https://github.com/Rameshwor34/quantai/actions/runs/52255728287/job/161599832411) independently repeated the iPhone 18 Pro iOS 27.2 home render pass. Artifact 18033509910 exact ZIP SHA `39d4133a7156d1c8ab852ff0add127c625a8da292fd46e785f3011d36f600df9`; its 1206×2622 screenshot shows the same clean home/navigation and passes the newer pixel replay. OCR markers all true, simulator shutdown/delete both confirmed on first attempt. This is a second complete home gate, not yet an actual multi-route iOS XCUITest result.

### Android complete synthetic navigation gate passed twice; native file chooser is next

[e9d Android job 161607844211](https://github.com/Rameshwor34/quantai/actions/runs/52257849169/job/161607844211) and [4e Android job 161608124660](https://github.com/Rameshwor34/quantai/actions/runs/52258304924/job/161608124660) both compiled, installed and passed the complete actual API35 synthetic-navigation test. Independently downloaded ZIPs [18035556227](https://github.com/Rameshwor34/quantai/actions/runs/52257849169/artifacts/18035556227) SHA `153a621c6bbbf118452ac731eedffce343033855bce5b065975ac34d53a8bd87` and [18035426607](https://github.com/Rameshwor34/quantai/actions/runs/52258304924/artifacts/18035426607) SHA `da355083531b8edd4f31733f35e62f7cde6c5fef8c771827f822aba831da4b7c`. Runtime JSON hashes respectively `e0b949a2db2cce55af81212ca1485c967ffa2ce8247d11600244fda80f0f38be` and `fbf37fea143f3693b3fc0834d6f87d745354f67659a828409255fad135256110`. All 12 actual screen-image hashes matched their receipts, each passed an independent replay of the unchanged-threshold 144×256 pixel gate, and each was generated on the first capture attempt with no rejects. Both actual native Back checks and scoped emulator cleanup passed. The complete synthetic generated Android workflow now has two hosted passes, not just visually reviewed partial evidence.

An actual user-selected document is a distinct native workflow not exercised by the above tests. The candidate extends the Android CI journey without changing the six existing navigation checkpoints: after their independent `navigation_passed` result, stage only the exact previously bundled 1,093-byte generated redacted Source Preflight diagnostic (SHA-256 `96a75c72733a9b43e86a996f0274ee5408fb0db49bc55a10068a8fbe1ed1093a`) in the freshly created CI emulator's Downloads location and independently read back those exact bytes. Then return home using native Back, activate Source Preflight, choose the file via the actual Android system [document picker](https://developer.android.com/training/data-storage/shared/documents-files), enter the separately known synthetic pin through the real control, explicitly review the receipt and clear the result. No DOM upload injection, content URI injection, application storage permission, real user file access, or live data. Picker actions require an exact resumed approved DocumentsUI picker component (or Android resolver), package-owned unique exact-label controls, in-display bounds and ownership rechecks before every tap. Unknown/ambiguous activity or missing control fails rather than selecting another file. The selected state matches a positive exact label, not the empty-state substring. Native route and manual local receipt gates are separately represented so a picker regression cannot erase already verified navigation. Four added local helper/boundary tests and all prior local tests pass (29 total), full Ruff passed; real picker operation still requires hosted Android execution.

### Actual systems exposed two further specific accessibility differences

The 4e Windows artifact [18036716394](https://github.com/Rameshwor34/quantai/actions/runs/52258304924/artifacts/18036716394) independently matched ZIP SHA `16158b291088a491a101368efd3e60c03af22f7c17e5ac217f4fa9c6a0ba9170`. The actual Windows UIA JSON SHA `84834d06c7aaabe68e74a37f64d55c7251d49829e57c689b1af14b21694566af` recorded 15/15 helpers and three verified screens (home, Guided Rehearsal, generated first step); the typed atomic writer now works. It specifically rejected the found directory control because no InvokePattern was exposed, not because there was proof of an actual blank window. The failure was recorded at open-shared-directory in 0.043 seconds; runner subsequently timed out in incomplete cleanup. The candidate permits only reviewed disclosure patterns for that one directory button (Invoke if present, otherwise ExpandCollapse when collapsed or Toggle when off), with granular phases and a bounded helper thread as recommended for [InvokePattern](https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.invokepattern.invoke?view=netframework-4.8.1). Direct actual home-brand/Validate local files route and generated project result are exercised before the separate shared directory search/link journey, so even a later disclosure defect cannot erase earlier route proof. Cleanup bounds the exact process-tree helper, terminates only the owned app if needed, and persists scoped cleanup phases; actual provider/17-helper and complete route rerun pending. No global input, coordinate clicks, WebView URL forcing or CDP requirement relaxation.

The 734a Android artifact [18036840780](https://github.com/Rameshwor34/quantai/actions/runs/52260582845/artifacts/18036840780) matches ZIP SHA `045091a6315a16945353592039ccb511c2ce7a784674ecd5c146d5cac5307d4b`, runtime JSON SHA `3cb31e5c7ea2d01c7deaa9e193ef54d9fee11f6e263b5ad2248104a8d9ec98f6`. The six-screen route passed again, then the actual Android DocumentsUI picker opened and selected the exact staged synthetic receipt, returning to the app with file name and Receipt selected status visible; independently inspected screenshot is clear. The prior test could not find the expected aria-label for the empty pin field even though the visible label was "Separately supplied expected SHA-256". No review result yet. The corrected selector admits only a unique app-owned editable control: exact accessible label if present, otherwise unique EditText spatially associated with the actual observed visible label. An exposed 64-character pin must match exactly; where WebView does not expose the value, the actual successful pin-matched local review remains required. Tests reject hidden/unrelated/ambiguous fields. Local 31 native policy/marker cases and full Ruff passed. Preserve this partial file-picker result, not full private-file or production acceptance.

### First actual iOS full-route attempt: accepted in-test frames, outer watchdog expired

[Job 161610455644](https://github.com/Rameshwor34/quantai/actions/runs/52258956983/job/161610455644)
compiled the exact UI-test app (525 verified root frontend files and two Cordova shims),
booted iPhone Duo on iOS 27.2, and ran the actual named XCUITest. The log observed
three attachment additions after in-test branded-pixel and accessibility checks: home
(51.98s), guided (70.14s), and guided-result (82.60s). The actual QuantAI home link
was tapped at 85.87s and AX queries for the return-home marker followed. The 480s outer
watchdog interrupted the run (reported elapsed 479.740s); the XCResult Info.plist was
not finalized, so none of those three attachments can be independently verified.
The earlier separate home screenshot is included in artifact 18037073148; the full
navigation receipt remains **failed**. Both owned shutdown and deletion returned zero.
Exact ZIP, receipt and screenshot hashes are recorded in native_hosted_debug_evidence.json.

The candidate keeps all six actual markers, app ownership, screenshot checks, exact
single-test pass and pre/post executable/payload requirements. It expands the overall
test command budget from 480s to 1200s for process startup, AX interaction and result
finalization; records build/boot/test elapsed times; and requests a bounded graceful
interrupt of only its owned xcodebuild before killing that process if necessary.
A timeout remains a failure even if the process exits zero during the grace period.
Unfinalized result bundles are reported explicitly. Three new local watchdog contract
tests and the three prior source/receipt tests pass. Actual full iOS rerun required.

### Android actual pin-input and Windows source-byte follow-up

In [Android job 161626207660](https://github.com/Rameshwor34/quantai/actions/runs/52263561792/job/161626207660),
six-screen navigation and actual system file selection passed again. The unique edit
control was found and received the known pin; the exact failure screenshot shows its
prefix visibly entered, but the review action remains disabled-looking and the view
says Awaiting local receipt. The accessible complete value was not exposed and the
expected local review never appeared. Do not presume the accepted pin length or
exact cause. The candidate exposes a non-secret character count and explicit format
feedback, disables capitalization/correction, and the real emulator harness now
enters the fixed pin in four chunks with **app-rendered** progress observations,
requires format accepted and the actual enabled unique review button, then the exact
pin-matched local review and clearing. No raw file or pin is silently accepted.

[Windows job 161626208412](https://github.com/Rameshwor34/quantai/actions/runs/52263561792/job/161626208412)
failed **before** compilation at the exact worker byte check. The old exported worker
and Linux source matched (3941 bytes); a fresh isolated Git clone simulation with
autocrlf=true and the prior attributes produced 4014 CRLF bytes. The narrow explicit
LF worker attribute produces the exact 3941 bytes in the same simulation, preserving
the unchanged fail-closed publication check. Actual Windows checkout bytes were not
captured, so the cause is consistent with rather than proven by the hosted failure.
A new actual checkout unit test independently enforces this policy and rejects CRLF
worker modifications. Exact receipts and failure screenshot hash are in
product_click_native_input_regression.json. Native rerun remains required.

The new preflight UI independently passed the actual local production root static
export browser task at 390 and 1440 CSS pixels (Chromium 158.0.8127.0). Both tests
observed 0/16/32/48/64 app-rendered character counts, invalid-format disabling,
the actual enabled control, matching generated receipt review and clearing, zero
offline HTTP requests and unchanged browser storage. This verifies the shared
web input controls, not the Android native keyboard or system-picker rerun.

### Actual Android complete local receipt gate

[Run 52265273945, job 161635334540](https://github.com/Rameshwor34/quantai/actions/runs/52265273945)
on `9c766b2` completed the exact file-picker/local-receipt gate as well as all six
navigation screens; artifact 18037998272. The newer [run 52267715466, job
161639576583](https://github.com/Rameshwor34/quantai/actions/runs/52267715466) on
`d698da1` repeated **all 11** rendered checkpoints and the real Android system
document chooser. The exact synthetic diagnostic bytes were staged, selected in
DocumentsUI, and the actual app/UI value and incremental lengths 16/32/48/64
verified. The actual enabled review button was tapped; the exact local review
was confirmed and cleared. Both emulator cleanups completed. All 22 screenshot
hashes and pixel metrics were independently recomputed from downloaded artifacts.
The complete structured receipts and artifact/JSON hashes are preserved in
`reports/native_hosted_debug_evidence.json`. This is Android API35 debug emulator
evidence only; no physical-device, signed store distribution, purchasing,
customer-file, or screen-reader conclusion follows.

The newer Windows job 161639576707 cleared source verification and compiled a
native debug executable, entering the actual UI Automation step. The complete
Windows interaction and iOS XCUITest outcomes are not yet established here.

### Actual Windows native route and directory success; cleanup timeout remains

Exact revision `d698da1`, [run 52267715466 job
161639576707](https://github.com/Rameshwor34/quantai/actions/runs/52267715466),
artifact 18038548953: the native Windows executable actually compiled, 17/17
provider helpers ran, the six direct home/guided/generated-result/home/project/
generated-project-result checkpoints rendered, and the independent shared
directory search and Guided Rehearsal rendered. The actual provider exposed
Expand for the disclosure. All **seven** foreground client PNG byte hashes and
sampled pixel-color/light metrics were independently recomputed. The app process
was confirmed exited. The last checkpoint was `read-owned-trace`; profile
deletion was not confirmed and the hosted UIA step actually timed out after 13
minutes. Its premature `passed:true` checkpoint is therefore not a final pass.
The subsequent separately owned WebView2 diagnostic observed local native page
load, received no debug endpoint responses, and independently cleaned its profile.
These are different lanes: the real native UIA navigation worked despite absent
debugging transport. Exact receipts and failure bounds are preserved in
`reports/native_hosted_debug_evidence.json`.

Candidate correction: remove optional trace reading from mandatory UIA cleanup;
independent failure-only diagnosis still captures traces. Admit cleanup only for
an exact GUID-named direct child of the hosted CI temporary directory, rejecting
reparse-point roots. A separately launched owned deletion helper has a 15-second
watchdog and at most three attempts; only that helper can be killed for timeout.
Require the app to exit and the isolated directory to be gone, as well as both
native navigation gates and no recorded checkpoint error, before writing a true
final result. The diagnostic WebView2 route now runs only when the required native
UIA gate fails; it never overrides a failure. Four new native helper assertions
test admitted and rejected paths and actual owned nested-directory deletion on
Windows. Actual native cleanup rerun is still required; the prior navigation
success and whole-job failure are both retained.

### Latest Windows full native gate and independent cleanup completed

On exact revision `58212e3`, [run 52272809453 job
161657345542](https://github.com/Rameshwor34/quantai/actions/runs/52272809453),
artifact 18042736058 independently downloaded and hashed: all **21** native
boundary helpers, seven rendered navigation/directory checkpoints, actual
provider Expand, exact foreground ownership, app process exit and isolated
profile deletion all passed. Cleanup finished in 0.648 seconds, one bounded deletion
helper attempt (exit 0, no timeout), final phase `complete`. All seven PNG
byte hashes, dimensions and sampled color/light metrics were independently
recomputed. Failure-only CDP diagnostic was correctly skipped after the required
UIA gate passed. The previous bf Windows run 52271840829 independently repeated
seven actual rendered checkpoints with updated accessible names, but retained
the old cleanup timeout; both receipts remain in the evidence file.

The same current revision repeated the complete Android API35 native synthetic
file-selection/review/clear path, all 11 checkpoints and cleanup; prior bf also
passed. All 22 additional PNG identities/pixel metrics independently confirmed.
This is a verified debug-emulator/hosted desktop test, not signed distribution,
physical-device or production service acceptance. The full iOS simulator route
remains queued; no iOS full pass is asserted.
