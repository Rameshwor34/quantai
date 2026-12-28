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
Matrix jobs fail independently; obsolete same-PR platform jobs cancel rather than duplicating work.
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
