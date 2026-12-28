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
