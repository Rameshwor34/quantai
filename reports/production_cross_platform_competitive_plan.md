# QuantAI product readiness and competitive acceptance plan

Owner direction (2026-12-28): make QuantAI production and research ready across web,
desktop, Android and iOS, eventually offer monthly subscriptions, study the strongest
comparable research tools, and make every visible navigation path clean and reliable.
The original 320-item financial-validity audit remains the evidence boundary. The
objective is a trustworthy research and education product, not live trading, mining,
individual investment advice, or unsupported financial performance promises.

## Competitive baseline: documented capabilities, not invented rankings

The comparison covers representative strong products in distinct segments, not an
exhaustively proven global ranking. Capabilities below are described in their official
documentation, not measured against QuantAI on identical hardware.

| Benchmark | Why it matters | Product response |
|---|---|---|
| [QuantConnect / LEAN](https://www.quantconnect.com/docs/v2/lean-engine/getting-started) | Mature multi-asset research, local/cloud engines, robust simulation and broker ecosystem | Strong reusable run schema, cost-aware research, reproducible local/hosted parity; intentionally no live orders |
| [NautilusTrader](https://nautilustrader.io/docs/latest/concepts/overview/) | Deterministic event-driven Rust engine; high-resolution history and execution simulation | Benchmark event/cost/clock semantics and discrete outcomes; never invent fills from OHLC |
| [Microsoft Qlib](https://github.com/microsoft/qlib) | End-to-end ML research workflow, data, model, validation and portfolio research | Reproducible causal feature admission, registered splits and comparable baseline results |
| [vectorbt PRO](https://vectorbt.pro/features/optimization/) | Large parameter exploration, OOS testing, rejection, robustness and asset allocation | Matched parameter study, trial accounting, holdout discipline and measured time-to-result |
| [QuantRocket](https://www.quantrocket.com/docs/) | Data sourcing, notebooks, event/vectorized backtests and multiple research engines | Rights-reviewed source adapters and clear source provenance; not a broker integration |
| [OpenBB Workspace](https://docs.openbb.co/workspace) | Flexible, integrated analyst dashboards, governed data access and interactive research | Guided analysis, typed APIs, local-first data handling, modular report tools, explicit source boundaries |
| [Portfolio Visualizer](https://www.portfoliovisualizer.com/analysis) | Approachable factor, portfolio optimization, risk, allocation and simulation interfaces | Clean portfolio workflows, comparable benchmark/cost basis and explanatory views |
| [TradingView](https://www.tradingview.com/pricing/) | Polished web/desktop/mobile experience, charts and subscriptions | Touch-friendly navigation, approachable visual analysis and coherent platform entitlement architecture |

None of the competitor engines is assumed to lack a feature just because the feature
was absent from a visited page. Competitor code, data, proprietary calculations and
branding are not copied or distributed. Current comparison is documentary; a numerical
superiority claim requires an executed, reproducible, matched benchmark.

### The 5× ambition is a measurement target

1. **Time to trustworthy evidence:** pre-register a representative set of 12 comparable
   tasks (ingest, validate data support, reproduce a return study, adjust costs, interpret
   uncertainty, export an auditable result). Measure elapsed time, manual steps, mistakes,
   successful completion and cold/warm conditions. Target median time at most one-fifth
   of the best independently measured comparable workflow on tasks QuantAI supports.
2. **Research scale:** compare fixed identical panels, seeds, model settings, transaction
   assumptions and hardware across applicable engines. Record peak memory, paired outcome
   equivalence and throughput. Target 5× speed or efficiency improvements only on
   separately defined workloads without dropping validation or changing semantics.
3. **Integrity is non-negotiable:** exact reproduction, leakage resistance, missing/ambiguous
   inputs withheld, no invented data or silent failures; target all mandatory checks,
   not an arbitrary multiplier. Negative research outcomes and unavailable evidence remain visible.
4. **Product quality:** zero verified broken internal routes or empty/error-only views on
   the supported QA matrix; keyboard/focus, narrow responsive widths and recovery flows.
   Measure setup, task completion, usability and signed build coverage per platform.
5. **Commercial value:** measure user retention, paid conversion, time saved, support
   costs, reliability and data licensing scope with consented customers. No measured
   adoption, market rank, pricing success or commercial readiness has yet been established.

## Application architecture and platform path

Keep the existing Next.js React/TypeScript static research UI and Python/FastAPI
backend/validated calculations where applicable. Avoid a rewrite just to mirror
someone else's technology. The user cited Bidur Sapkota's
[web application testing, deployment and modern trends](https://www.bidursapkota.com.np/blogs/web-application-programming-complete-guide/testing-deployment),
[HTML/CSS architecture](https://www.bidursapkota.com.np/blogs/web-application-programming-complete-guide/html-css),
and [backend Express course](https://www.bidursapkota.com.np/blogs/mongodb-express-node-complete-guide)
as guides. Apply their useful principles: explicit layers, readable navigation/contents,
worked examples and expected outputs, responsive accessibility, API schemas, tested
validation/error paths and independent deployment checks. Keep QuantAI's original visual
identity; don't copy another site's design, code or text.

| Platform | Concrete packaging target | Verification required |
|---|---|---|
| Website | Existing root and GitHub Pages sub-path static export, explicit route and API base configuration | Real browser direct-load/reload/click at desktop and mobile widths; styles/assets, data errors, route 404 and loading |
| Desktop | Installable browser app first, then native desktop package based on the same root export, e.g. [Tauri Next.js](https://v2.tauri.app/start/frontend/nextjs/) | Signed supported-platform artifacts, offline demo, file import/export, keyboard and package runtime tests |
| Android | Root export plus a native mobile shell, e.g. [Capacitor React integration](https://capacitorjs.com/solution/react) | Android SDK signed internal test APK/AAB, device/emulator route and local-file tests, real Play review and billing checks |
| iOS | Root export plus native mobile shell, device document picker/share, safe local workspace, offline demo | Apple toolchain and signing, device/TestFlight QA, privacy and StoreKit purchase/restore, app review |

Web installability via a manifest and browser-supported install flow is not a native
app-store binary. [PWA install guidance](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable)
supports HTTPS or localhost, valid icon/scope/start URL. An offline mode must never
cache private source files, portfolio records, authentication, subscriptions, protected
API responses, or old research facts as current. Native app review requires meaningful
functionality beyond a thin website wrapper; treat device-native local evidence import,
private review/export, offline generated examples and supported navigation/accessibility
as acceptance tasks, not promises that stores will approve.

## Monthly subscription path (not enabled or charged)

Design one identity and authoritative server-side entitlement abstraction; no secrets
or trust in client-supplied subscription flags. Default digital subscription route on
Android is the [Google Play payments policy](https://support.google.com/googleplay/android-developer/answer/9858738)
and [verified purchase/entitlement workflow](https://developer.android.com/google/play/billing/security).
For iOS use the applicable [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)
and StoreKit/IAP, including the multiplatform access and in-app purchase conditions.
Exceptions/changeable regional rules must be checked again before release; do not evade
store rules. Do not embed direct web checkout where disallowed. Pending, expired,
revoked or unverifiable entitlements must not grant paid access; authenticate receipt
to the account, verify behind server credentials, make notifications idempotent, handle
restore/renew/cancel/refund, and provide transparent term and cancellation UI. Test
sandbox purchase failures and replay protection before billing launch. This is planning;
no payment provider connection, actual pricing, legal entity enrollment, store listing,
charge, or publishing action has been taken.

### Seller and host eligibility gate (2026-12-29)

[Google's published country table](https://support.google.com/googleplay/android-developer/answer/9306917?hl=en)
allows Nepal developer registration but not Nepal merchant registration. Do not
assume native Play monthly sales for a Nepal-based seller. A free [consumption-only
Android companion](https://support.google.com/googleplay/android-developer/answer/10281818?hl=en)
can be evaluated for users with existing subscriptions purchased elsewhere, without
in-app purchase links or checkout. Seller identity, rights, payment-provider product
acceptance and payout route remain unverified. Apple 3.1.3(b), 3.2.1(viii) and 4.2
require separate app review; do not assume Android policy applies to iOS. Keep the
public noncommercial research site separate from commerce: [GitHub Pages' limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
prohibit commercial SaaS hosting. No actual provider, hosting plan, financial service
or subscription is approved or connected.

### Market Terminal phase 1 (2026-12-30)

The bounded local observation-tape path, described in [the market terminal review](product_market_terminal_replay.md),
bridges market-data intake to a usable read-only watchlist and point-in-information-time
replay. Unobserved, stale, gapped and conflicting data are withheld rather than
marketed as live. An authorized, source-specific read-only adapter must be separately
evaluated before any current market display or feed integration. No live order,
wallet, brokerage, payment, commercial rights or deployment is added by this phase.

## Production/research acceptance order

- Finish verified navigation and root/scoped builds, installable manifest and safe fallback
  UI; then build/test mobile and desktop packaging on supported toolchains. Do not silently
  assume successful native builds because the web export works.
- Consolidate and expose useful research capability through supported product interfaces;
  don't count isolated scripts as customer-ready features. Preserve authenticated actual
  source availability, missing labels, rights and test results. Confirm role/access,
  structured errors, bounded inputs, secrets, dependency advisories, rate/budget limits,
  deletion/export and stated privacy boundaries before adding accounts/billing.
- Independently verify financial constraints and data coverage against the 320-item tracker.
  At the reviewed 101-milestone branch, 80 items have scoped verified implementation,
  200 partial evidence/integration gates, 34 external blockers, 4 inherent boundaries and
  2 preserved negative results. Among 36 P0 items only 4 are scoped verified; 20 require
  external evidence, 9 are partial, 2 inherent and 1 preserved negative. Do not market
  financial or commercial readiness until applicable release gates are satisfied.
- Obtain rights-cleared data, actual customer validation, independent replication, build
  and operational evidence and applicable legal/store review. No main merge, deployment,
  spending, external communications or transaction is authorized by this plan.


## First product implementation checkpoint (2026-12-28)

- Added a responsive, branded route loader, friendly 404, recoverable route error screen,
  and a root-layout failure screen with independent inline styling. Fresh-document recovery
  links deliberately avoid relying on a failed client navigation. The missing route remains
  HTTP 404, not a result page. The Pages publication builder now copies the exported 404
  to the project root, so an unknown deep link has a styled static host fallback.
- Added a scoped standalone web app manifest, original QuantAI icon at 192 px and 512 px,
  and safe-area maskable 512 px icon. The manifest's app scope and icon dimensions are
  checked in both the publish script and browser test. No service worker, offline claim,
  native app binary, payments, subscriptions or access-control bypass was added.
- Baseline local browser smoke: 41 distinct catalog routes at both 390 px and 1440 px,
  plus clicks into each non-home route, 122/122 basic navigation observations. Candidate
  stricter browser verification: **131/131** checks: 82 direct loads, 40 directory clicks,
  6 actual home-action clicks followed by reload, intentional 404/recovery, manifest
  and deliberate HTTP 503 data-load failure/retry. Actual browser Chromium 158.0.8127.0;
  Playwright 1.62.0, localhost static Pages base `/quantai/app/`. All normal route views
  were non-empty after network idle (minimum 991 visible text characters), with no
  uncaught JavaScript errors, failed local requests or document viewport overflow.
  Slowed source-preflight RSC response by 1.2 seconds twice; existing content persisted
  in samples, and a loading panel was also observed in a separate mobile transition.
  The 404 maintained a styled header and visible recovery actions. Browser screenshot
  inspection covered home, validation, risk and the mobile recovery screen. See
  `reports/product_navigation_subpath_receipt.json`. No actual store/device/production
  run is implied. Root-path export testing proceeds separately.
- The browser QA script is executable on a built export and now wired to hosted CI (first
  hosted run still pending). Reproduce locally using the pinned isolated optional
  `apps/web/tests/requirements-browser.txt`; `python -m playwright install chromium --only-shell`,
  then `python apps/web/tests/browser_navigation.py --base /quantai/app/ --receipt /tmp/navigation.json`.
  A supported existing Chromium executable may be passed with `--chromium`. For the
  cloud run the Playwright CDN download was inaccessible; a registry-distributed headless
  Chromium was used with its normal browser security settings intact. The CI workflow
  requests the Playwright-pinned Chromium, not that local fallback. Browser receipts are
  synthetic localhost QA, not evidence of production service availability or app store approval.

Initial root-path follow-up: the root export compiled and its manifest plus all 323
public evidence files verified. The same real Chromium matrix passed 130 of 131 checks;
one 390px directory click into Forecast timed out while the link was present. Three
isolated preceding-route-to-Forecast attempts succeeded, so the timeout is intermittent,
not evidence the original issue was eliminated. In the prior Pages build, actual mobile
browser touch activation placed focus into the search input, which could invoke a
soft keyboard on real devices; the headless browser does not emulate the hardware
keyboard overlay. The follow-up retains the initial failed observation and changes
mobile browse to defer search focus on touch, while keeping keyboard and desktop
focus/navigation. Test the changed behavior and full root/Pages matrices before
claiming closure; the role of autofocus in the timeout itself is unproven.


Hosted CI of the first navigation commit revealed five intermittent click timeouts on
both desktop and mobile under official Chromium 151 (run 52225823578, web-build job
161502086040). The static build, 77 web tests, byte/data and manifest checks passed;
the browser check failed, so the commit is not a green release. The initial root
focus-specific follow-up succeeded on 131/132 local checks, including all directory
clicks and explicit touch/keyboard focus. One Market Data Intake desktop direct load
reported a React hydration error #418 despite rendering content and receiving HTTP
200. Eight isolated repetitions of BTC-X → Market Data Intake did not reproduce
it. Retain the original failure, and do not infer its cause from those retries.
The follow-up keeps the directory in a bounded scrolling overlay rather than expanding
its sticky header in document flow, and prevents late route-focus restoration when
a user has already reopened the directory. Browser QA isolates direct document tabs,
records error URLs, uses explicit real scrolling before genuine directory clicks, and
retains actual click/reload and hydration checks; no force-click or skipped failures.
See `reports/product_navigation_root_focus_receipt.json` for the intermediate matrix.


Overlay root verification: **132/132 checks passed** on real Chromium 158.0.8127.0:
82 fresh direct documents, 40 actual scrolled and clicked directory destinations,
6 home action/reload paths, deliberate 404, manifest/icon verification, deliberate
503 data retry, and touch-open/keyboard focus/Escape/scroll reset. Every directory
opening measured zero document-layout displacement. The normal pages had at least
991 readable characters and no uncaught JavaScript errors, failed local HTTP requests,
or document overflow. Independently checked all 323 public artifacts and root manifest.
The earlier two partial failures remain on record. The repeated scoped export still
requires verification and hosted CI must pass separately. See
`reports/product_navigation_root_overlay_receipt.json`. CI now retains failure receipts,
checks both root and Pages builds and only uploads the root build artifact after its
browser check succeeds. No live deployment was performed.


Scoped Pages follow-up: **132/132 checks passed**, matching the root matrix, for
264/264 combined observations across the two distinct static builds. All directory
clicks measured zero document layout displacement; no normal-route HTTP or JS errors,
empty view, or document overflow. The touch/keyboard focus and failure/recovery checks
passed in both builds. Prior failing root and hosted observations are preserved above;
this local evidence does not establish the new hosted CI is green. The original hosted
run's full lint-and-test and secret-scan jobs passed, only its browser job failed.
See `reports/product_navigation_subpath_overlay_receipt.json`.


Hosted independent confirmation: [CI run 161](https://github.com/Rameshwor34/quantai/actions/runs/52227959415)
for overlay commit `709c91ca` passed the web-build job using official browser Chromium
151.0.7922.34, with 132/132 Pages and 132/132 root checks, matching the local Chromium 158
matrix. Its browser receipts were uploaded (Pages artifact 18024085103 SHA-256
`4b2ae92a9e6e0980a721872354ecdae050d99cdd90654d0ff7762ac13fb2b86d`; root artifact
18021554818 SHA-256 `61e904e815b53be0024fda6748d7ed9461308822851179dcfefbb59cfed22f56`).
This is independent hosted browser verification, not a production or device test.

Native source preview: the pinned Capacitor 9.2.1 and Tauri CLI 2.13.1 generators
ran locally to create Android, iOS (Swift Package Manager) and desktop sources from the
same verified root build. Exactly 525 root files (16,317,562 bytes) matched byte-for-byte
in the Android and iOS copied assets, with only two expected official Cordova shim files
added. Desktop config schema validated; its frontend points to the same verified root
stage, has no native bridge permissions, limits local resource requests and disables
release bundling. Android app backup and cleartext HTTP disabled, Internet-only manifest,
Google Services removed, target SDK 37 explicitly declared; the official Gradle 9.8.2
wrapper JAR hash independently matched the [Gradle release checksums](https://gradle.org/release-checksums/#9.8.2)
and complete distribution SHA-256 pinned. The native original QuantAI icon and 11 Android
and 3 iOS launch images were generated and checked nonblank. iOS declares no usage-description
permissions or arbitrary transport allowance. Source generators and preview integrity/privacy
checks are reproducible in `apps/native/`; all generated native projects, staged assets,
credentials and intermediates remain ignored. See `reports/native_source_preview_receipt.json`.
The native project uses provisional `org.quantai.research.preview`, Node >=24, Android
SDK37 (minimum 26), Java21, iOS target16 and desktop Rust1.92+, plus platform SDK and
WebView dependencies. Native compiler/device tests, Rust transitive lock, release signing,
store/legal rights, billing and paid access remain **unverified**. CI generates and verifies
source previews only; no signed or executable native binary or deployment is claimed.


The hosted overlay run's browser and secret-scan jobs passed, but its Python unit job
failed one old source-string check that demanded `.focus()` rather than the new
`.focus({preventScroll:true})` despite the real keyboard/escape browser regressions passing.
That assertion now checks the deliberate prevent-scroll focus and stale-directory guard;
the five legacy checks plus six native stage boundary tests pass. Six stage tests include
linked/private path, scoped root, unknown/modified stage, payload tamper/extra and byte-budget
rejection; four native policy tests reject remote/mobile plugins, remote/bridge desktop config
and release activation. Native npm audit returned zero known advisories for the locked npm
packages as checked on 2026-12-28; this does not cover native SDK/Rust/Gradle runtime risks.
The repository size guard reported 0.971 GB, below 10 GB; no original public artifacts changed.
The new combined hosted CI must pass before a release/merge decision.

### Web-only connection-loss recovery (candidate)

A failure to open a research route should not show an empty browser error or masquerade as
current financial evidence. The web build now registers a narrowly scoped, network-first
service worker on normal HTTPS web hosts (plus the isolated HTTP test loopback) only. The
native Capacitor/Tauri host protocols, local hostnames and runtime hints are excluded.
The worker intercepts only same-origin top-level GET document navigations inside the exact
manifest base, requests the network without browser cache reuse, preserves actual online
responses (including genuine 404/503), and returns an evidence-free branded status-503
document only on failed network transport. The recovery card is responsive, keyboard
focusable, contains explicit retry and home actions and explains that a previous file or
calculation is not restored. Its form has no input fields. No Cache Storage, background
sync, raw/private files, token/user data, resource caching or stale financial data is added.
This is offline **recovery after worker activation**, not offline access to arbitrary
web research pages or a completed PWA-install/store/product acceptance.

The design follows the [ServiceWorker fetch event](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerGlobalScope/fetch_event)
and [Fetch Standard](https://fetch.spec.whatwg.org/) and uses browser-enforced local scope.
The static publisher and root-native stage now reject missing or altered worker bytes
relative to the reviewed public source, while the native runtime guard prevents registration.
Local executable Node tests validate actual worker event handling on root and Pages scopes,
network-failure status/recovery markup, genuine online 404/503 passthrough, same-origin
path/method/document constraints, no worker storage access, and native deny conditions.
Twenty local publication/native-stage pytest cases, browser handler unit test, JavaScript
syntax/Node unit checks and full Ruff passed. A new real Chromium scenario on **both**
root and Pages exports requires actual registration and scope, empty Cache Storage,
offline Project Launcher document recovery, visible controls with no horizontal overflow,
online retry to the real Project Launcher and unmasked actual 404.
The official hosted browser build and actual scenario results remain pending; no
production deployment or native-preview acceptance is inferred from mocked worker tests.

Hosted confirmation: [run 52262031513](https://github.com/Rameshwor34/quantai/actions/runs/52262031513)
on commit `62747ef8` passed the web-build, lint/unit and secret-scan jobs. Both browser
artifacts were retrieved independently and the ZIP, individual JSON SHA-256 hashes,
and all result records verified. Chromium 151.0.7922.34 passed 135/135 navigation and
8/8 generated workflow checks per build (270 and 16 combined). Each exact active worker
reported the expected scope/script and empty Cache Storage; the actual offline direct
document returned 503 with the visible branded recovery controls, retry returned 200
and the Project Launcher heading, and the online unknown route returned true 404.
The full artifact identities and exact selected recovery records are preserved in
`reports/hosted_web_offline_recovery_review.json`. This does not yet verify a real
offline client-side link click, installability on actual devices or production traffic.

### Actual offline-click defect and narrow-screen verification

The exact pre-fix hosted root export (artifact 18035598660; commit `62747ef8`) was
retrieved and independently exercised with integrity-verified Chromium 158.0.8127.0.
The expanded matrix passed 176/177 checks including **41/41 distinct 320 CSS-pixel
direct routes**, no document overflow, and all previous online checks. The new real
offline home-link click failed twice: after the actual 'Validate local files' click,
the static Next router navigated to `/project-launcher/index.txt` instead of the clean
canonical route, despite direct offline document recovery passing. The exact prior
receipt hashes and failures are preserved in product_click_native_input_regression.json.

Correction: the existing web-only active worker redirects **top-level GET
documents** requesting an exact known static router `index.txt` path to its
canonical route, dropping internal query parameters; ordinary RSC requests remain
untouched, as do unknown text files. The explicit worker route list is checked
against the single catalog. No global link-click handler is needed: the worker-only
correction independently passed all three actual root Chromium cases (direct offline
document, genuine offline link click and direct internal router-payload recovery).
Each offline result was the canonical route at 503 and Retry returned the real
Project Launcher at 200. The internal payload direct online case also rendered the
actual route at 200. This preserves ordinary navigation handlers and avoids
intercepting application-specific click behavior. The expanded hosted gate adds
all 320px routes, actual offline click and canonical payload recovery on both builds.
No claim of corrected scoped/hosted runtime until those independent reruns.

Local source and boundary verification: 15 publication tests (including actual autocrlf checkout), 32 native QA helper tests, one browser handler test, v50's two generated examples and 18 hostile controls, worker route-catalog/no-cache tests, TypeScript typecheck and Ruff passed. The verified candidate root export retains all 323 committed public demo bytes (snapshot SHA-256 ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418).

### Independently verified corrected hosted web and Android

On exact review revision `d698da1` the official hosted Chromium 151.0.7922.34
matrix passed **178/178 navigation and 10/10 synthetic workflow checks at each
base**: 356/356 and 20/20 combined. All 41 routes at 320 CSS pixels passed in each
export. Real offline button activation opened the canonical 503 recovery screen,
retry returned the actual Project Launcher 200, and a direct internal payload
request redirected to the canonical route both online and offline. Both receipt
formats verified character lengths, invalid format disabling, exact local
matching review and reset, zero offline HTTP and unchanged browser storage.
Downloaded root and scoped artifacts were independently hashed and parsed;
see `reports/product_click_native_input_regression.json`. A local concurrent
repeat's timeouts remain recorded, rather than discarded.

The exact Android API35 hosted debug app independently passed all six navigation
screens plus five system-picker/receipt checkpoints with the actual app-rendered
16/32/48/64 pin length checks, enabled review tap, result and clear. The preceding
revision independently passed the same full receipt journey. All 22 PNG hashes
and pixel metrics were recomputed; structured evidence in
`reports/native_hosted_debug_evidence.json`. Native debug tests do not establish
physical-device release readiness; Windows and iOS full interaction gates remain
pending. No market, customer or production deployment claim.

### Real accessibility defect identification and regression gate

Pinned axe-core 4.14.1 (dev-only dependency and exact script hash) ran against the
retrieved d698 hosted root export, eight representative routes at 390 and 1440
CSS pixels plus each open tool-directory state. Across 18 rendered states it
detected 19 node occurrences in two distinct rule types: visible tool-button
text did not match the accessible name (18 repeated state observations) and a
horizontally overflowing comparison table was not keyboard-focusable (one state).
The mobile and desktop controls now derive accessible names from their visible
text, retaining their expansion state, focus restoration and actual navigation.
The comparison table wrapper is a named, keyboard-focusable scrolling region.

The real corrected local production root build passed **18/18** representative
states with zero detected tagged WCAG A/AA violations. At 390px the comparison
region had a measured client width of 324px, scroll width of 418px, tabIndex 0,
and an actual keyboard ArrowRight moved scrollLeft from 0 to 32. The gate waits
for asynchronously rendered comparison data before scanning home. The remaining
606 incomplete observations are gradient-related color-contrast checks and
require manual review. This is not a conformance certification or a claim of
screen-reader or physical-device usability. Exact baseline/candidate receipt
hashes and per-state counts are recorded in
`reports/product_accessibility_regression.json`. The pinned accessibility
script is now part of both hosted static base QA paths; it never ships as
a runtime dependency.

After the accessibility correction, targeted actual root Chromium navigation
reruns passed all 12 checks: six home-action/route reloads and touch/keyboard
directory focus, both synthetic safe-area geometry cases, and three offline
document/client-click/internal-payload recovery cases. The evaluated lockfile
npm advisory response reported zero known vulnerabilities at check time; the
axe script is not included in the static export. The full dual-base hosted
regression remains required on the new revision.

### Latest exact hosted repeat and matched workflow timing

Both `bf3485f` and `58212e3` independently passed the complete hosted root and
scoped static browser matrix: 356 navigation checks, 20 synthetic workflows,
36 representative automated accessibility states, zero detected tagged
violations, and 590 incomplete gradient-contrast observations per base.
Latest Windows native UIA and owned cleanup also passed all 21 helper and seven
rendered checkpoints; Android repeated all 11. See
`reports/product_accessibility_regression.json` and
`reports/native_hosted_debug_evidence.json`. The iOS full simulator route remains
queued.

The first internal performance study used the same exact browser workflow script,
two independently downloaded hosted static exports (`d698da1` and `bf3485f`),
five matched repetitions in alternating order on the same cloud computer and
Chromium 158.0.8127.0, at 390 and 1440 CSS pixels. **99/100** real generated workflow
checks passed, with 49 matched successful task pairs and zero differences in
non-timing outcome fields. The remaining desktop guided-rehearsal completion
wait timed out once on the newer revision. Ten separate targeted diagnostic
retakes (five per revision) all completed the ten local steps, no HTTP during
offline work, no storage change; the original primary timeout is retained and
its cause is not established.

For the four entirely successful matched pairs, the sum of the ten measured
task elapsed durations had descriptive medians 90,006.5 and 72,424 ms;
the median paired after/before ratio was 0.81996 (range 0.563269–1.039479).
This is **not** a user wall-clock duration, repeatable performance gain or a
competitor comparison: shared cloud CPU and one failed pair constrain inference.
The failed pair is not used to claim speed. The reusable analyzer
`scripts/summarize_browser_workflow_pairs.py` rejects missing/invalid receipts,
retains failures and non-timing output mismatches, and reports complete pairs
separately from individual successful task pairs. Raw receipts, exact artifact
hashes, protocol, diagnostic states and summaries are preserved in
`reports/product_paired_workflow_timing.json`. No 5×, customer usability,
market return or production-performance claim follows.
