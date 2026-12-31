# QuantAI native preview bootstrap

This source-only bootstrap reuses the verified **root-path** static research terminal for
Android (Capacitor), iOS (Capacitor with Swift Package Manager), and desktop (Tauri).
It is not a signed app, store release, financial service, or subscription implementation.
The application identifier `org.quantai.research.preview` is provisional for local testing.
Do not publish it without a final unique identifier, data-rights review and release authorization.

## Local development

Use Python 3.12 with the project's locked Python dependencies (including Pillow), and
Node 24 or newer (the pinned Capacitor CLI requires Node >=24). Install the isolated pinned
QA tools with `python -m pip install -r apps/native/requirements-qa.txt` from repo root.
In `apps/web` run `npm ci`, then in `apps/native`:

```sh
npm ci --ignore-scripts
npm run build:web
npm run stage:web
npm run scaffold:android
npm run scaffold:ios
npm run scaffold:desktop
```

Choose one or more platform commands. The generator refuses to overwrite an existing native
project. Root staging verifies the exact published 323 evidence artifacts and install manifest,
rejects symlinks/non-web files and unexpected roots, checks all catalog page static assets,
and refuses to replace a modified or unrecognized stage. A previously verified pristine stage
may be refreshed. The web build uses blank API and base-path variables; never stage the
GitHub Pages subpath build. For an already verified root build:

```sh
node bootstrap.mjs android --source /absolute/path/to/root-export
```

`PYTHON` can select the correct Python executable. The bootstrap disables optional CLI telemetry,
uses local assets (no remote server URL, no external navigation allowlist), and generates icons
and splash images from existing QuantAI branding. Android does not enable cleartext HTTP or
app backup, and requests Internet permission only; desktop declares no native bridge permissions,
uses a local-resource CSP and leaves bundling disabled. Android uses the official Gradle 9.8.2
wrapper and independently published JAR/complete-distribution SHA-256 pins ([Gradle checksums](https://gradle.org/release-checksums/#9.8.2));
the preview omits Google Services integration and explicitly targets the template SDK 37.
Run `npm run verify:preflight` after all three source scaffolds to independently verify the
source manifest, permissions, Gradle pins, payloads, native branding and Tauri configuration schema.
Generated directories and verified
public payloads are ignored so private data, build intermediates and platform credentials are not
committed. Do not place user datasets or secrets in `web` or native assets.

## Acceptance gates still open

The source generators and exact mobile web payload copied successfully in Linux; native compilers,
SDKs and real devices are separate requirements. The Android SDK 37/Gradle 9.8.2/JDK supporting Java 21 (minimum SDK 26), macOS Xcode with
iOS target 16.0,
and Rust >=1.92/native WebView toolchains must be installed on supported hosts. The Windows hosted compiler generated a verified registry/checksum-pinned Cargo.lock now
reused by desktop builds; a native dependency vulnerability/rights review remains required. Run actual local device/browser tests
for deep links, reload/navigation, file import/export, offline generated workflows, keyboard,
responsive layout, memory, privacy, permissions and accessibility. Test iOS and Android signing
and distribution in approved test channels only, without selling or collecting financial data.
The web-only CI receipt and native source bootstrap are not an APK, AAB, IPA, signed desktop
installer, approved store listing, subscription system or claim of production readiness.

## Hosted debug compilation gate

The review CI `native-debug` matrix downloads the same verified `web-root-out` artifact
from its prerequisite web/source-preview job, repeats the root staging and native source
generation, then invokes platform compilers on standard public GitHub-hosted runners.
Android `assembleDebug` uses the independently pinned Gradle distribution and Java 21;
iOS uses the Xcode 27 runner with a generic iOS simulator target and no code signing;
Windows builds a Tauri debug executable with Rust 1.92.0, no bundle or signing, and records
its resolved Cargo lock. The evidence artifact contains only small build receipts and the
Cargo lock, not downloadable native binaries or release installers. APK and simulator
app receipts compare the actual packaged asset bytes to the verified stage; desktop
receipt checks the PE executable and records the pre-compile stage (not an extracted
embedded asset proof). No physical-device or native runtime execution is claimed. Review
any runner or compiler failure openly; do not bypass, loosen SDK/security checks, or sign
an app merely to obtain a passing workflow. All platforms remain subject to actual device
UI/private-file QA, licensing and store gates.


### Runtime-smoke extension

The first official hosted build produced an unsigned iOS simulator executable (all 525
frontend files matched) and a Windows debug PE (16,962,048 bytes). Android was stopped
by Maven Central HTTP 429 during classpath resolution before compilation; no alternate
mirror or dependency substitution was used. The Windows-generated Cargo.lock is now
retained exactly with 388 registry packages and checksums plus one local root package.
See `reports/native_hosted_debug_evidence.json` for exact artifact digests and failed-platform scope.

The subsequent CI candidate launches a newly created disposable iPhone simulator and uses
Apple's local [Vision text recognition](https://developer.apple.com/documentation/vision/recognizing-text-in-images)
to look for two distinctive QuantAI home markers in a screenshot, then shuts down and
deletes that CI-owned simulator. It launches the actual compiled Windows preview with
isolated WebView2 data and a loopback-only debugging connection, following the official
[Playwright WebView2 testing guide](https://playwright.dev/python/docs/webview2). It checks
home, guided rehearsal, real directory click to Project Launcher, generated calculation and native
reload. Only synthetic local files and debug receipts/screenshots are involved. The CDP
flags apply to the CI child process only and are never in the release app config. A screenshot
text check is not an iOS route-navigation test; the Windows smoke does not observe errors before
CDP attachment. Neither is an actual physical-device, signing/store, legal or financial validity claim.

The first Windows native launch smoke reported no matching WebView2 target after 90s,
with no route checks. The build succeeded; the runtime did not pass. The local-only
desktop generator now omits a `devUrl` entirely. Debug-only synthetic-CI tracing records
native setup/page-load events and sanitized loopback CDP target classes so a missing
connection can be distinguished from wrong origin, invalid navigation or a real render
failure. It does not change the content security policy, bridge permissions, release
config or navigation pass requirements. See the exact receipt and failure above in
`reports/native_hosted_debug_evidence.json` and `reports/native_debug_build_gate.md`.

The iPhone 18 Pro simulator actual screenshot rendered the home view but exposed a
system status-area overlap at the navigation header. The responsive web client now
accounts for top/bottom/side safe areas and the measured sticky header; a synthetic
portrait/landscape layout probe plus a new real simulator screenshot must demonstrate
it. The Swift Vision helper is compiled once before booting the simulator and verifies
the Browse tools label as well as the home heading. The initial OCR timeout is retained.

The Android candidate uses a newly created CI-only API 35 AOSP x86_64 emulator with
hardware acceleration, no Google account, and the existing debug APK. Actual taps are
selected from visible QuantAI-owned accessibility-tree bounds: home → guided rehearsal
→ generated step → native Back → local project → generated project. Screenshots and
compact receipts are retained; this does not enable remote debugging, introduce a new
bridge capability, or imply release/physical-device readiness. If the official system
image, KVM, boot or an actual route fails, the job fails rather than claiming a pass.

A separate Windows-only hosted accessibility smoke now uses the operating system's UI
Automation patterns on the newly launched preview's own window rather than treating a
missing CDP endpoint as a black screen. It invokes actual visible controls and verifies
the generated step and project result, saves client-area screenshots only after foreground
and ownership checks, and fails on ambiguous controls, missing markers, blank pixel
samples or cleanup failure. The prior CDP gate still runs independently. This is a native
UI automation candidate, not yet a screen-reader, native release, or successful runtime
claim until the real hosted job produces its receipt.

Actual hosted Android runs revealed early white frames despite an accessible home marker
and failed native Back after the first generated rehearsal result. The source candidate
adds branded, bounded startup/retry and same-local-origin native history navigation.
Runtime capture requires actual nonblank pixels and fresh preview-owned markers. The
repair requires a hosted Android SDK build and complete emulator walkthrough. Actual
Windows UI Automation has rendered home, rehearsal, and the first generated result;
project navigation and cleanup remain unverified after a hosted timeout.

The corrected Android synthetic-navigation gate has two independently verified hosted
API35 passes: six actual app screens, native Back, generated results and scoped cleanup.
An additional CI-only `--exercise-local-receipt` gate is now required in the workflow to
exercise Android's real system document chooser with the exact bundled public synthetic
preflight receipt, independently typed pin, local review and clear. The earlier six-screen
navigation result is recorded separately. No system storage permission or arbitrary file
selection is requested; local tests reject unknown or ambiguous picker controls. This
manual-picker candidate does not imply successful user-file, physical-device or store QA
until the actual hosted result is recorded.


### Actual debug-preview evidence and compiled-package policy

The hosted review revision `9947bbd` completed the web suite and actual Windows,
Android and iOS navigation/generated result preview tests. The independently
verified receipts and sampled nonblank frames are recorded in
`reports/product_9947_native_validation.json`. The Android emulator exercised
the actual system file picker using the bundled generated receipt, and the iOS
simulator executed its named XCUITest. These are development-preview tests, not
physical-device, store, subscription, privacy certification or financial validation.

Source-only permissions checks are not enough to establish what dependency
merging emitted into a compiled APK. The hosted Android gate now requires the
official [APK Analyzer](https://developer.android.com/tools/apkanalyzer)
to decode the actual debug APK manifest. The previously observed compiled
permission dump is documented separately. The gate checks the merged package and
SDK identity, the narrow Internet and package-local signature permission set,
backup/cleartext policy, and exported-component boundaries. It records the binary
manifest and decoded XML digests and rejects unexpected metadata.
The compiled iOS check reads the actual simulator bundle Info.plist, including
its identity, usage descriptions, transport exceptions, background modes and
file-sharing boundary. The Windows check verifies x64 PE32+ dynamic-base/NX
header flags. These are additional fail-closed build metadata checks, not proof
of runtime network privacy, signed entitlements, exploit resistance, source
rights or store approval. The historical debug-build receipts remain unchanged.
A new actual hosted run is required for evidence that the strengthened checks
pass on current compiled artifacts.

### Reproduce hosted native artifact checks

For the exact previously downloaded debug receipt ZIPs, use the read-only
`review_debug_artifacts.py` helper with separately verified artifact digests:

```sh
python apps/native/review_debug_artifacts.py --source-commit <full-source-sha> \
  --windows <windows-zip> --windows-sha256 <zip-sha256> \
  --android <android-zip> --android-sha256 <zip-sha256> \
  --ios <ios-zip> --ios-sha256 <zip-sha256> --receipt <output.json>
```

The helper does not extract or execute any archive member. It bounds ZIP sizes,
refuses duplicate/unsafe paths and verifies screen sequences, stage consistency,
PNG hashes and independently recomputed pixel metrics. It reproduced the prior
72 navigation-frame checks and three separate iOS home hashes across three actual
hosted revisions; see `reports/product_native_artifact_verifier_reproduction.json`.
Navigation actions, OCR and cleanup remain assertions in the original CI receipts;
the compiled executable is not part of these ZIPs. This tool does not establish
store, signing, physical-device or security certification.

### Current official reference data

The Market Terminal includes a user-triggered HTTPS read of four ECB daily FX
reference series and a pinned, local CSV fallback. Windows content policy admits
the exact ECB HTTPS origin in addition to local resources, with no new bridge
permissions or remote application navigation. There is no streaming trade
feed, account credential, or real transaction. Browser/device connectivity and
file downloads require separate actual-platform validation; a successful build
is not proof of those operations. See [source and validation scope](../../reports/product_official_fx_refresh.md).
