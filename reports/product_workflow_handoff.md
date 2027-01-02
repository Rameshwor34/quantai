# Product workflow receipt handoff — 2026-12-28

**Scope:** Q286 local onboarding and evidence handoff, Q291 local privacy boundaries,
Q293 failure recovery, and Q298 keyboard/status presentation. The original financial
audit remains the acceptance boundary. All four remain partial evidence gates; no
actual customer/pilot, market/profit, rights, production, native-device, independent
screen reader, WCAG certification, or measured customer time saving is claimed.

## User-visible change

The Project Launcher already validates distinct strategy, binary forecast and fixed-basket
valuation families using separately declared inputs. It now computes and displays the
SHA-256 of each exact UTF-8 **downloadable aggregate receipt file** in its own collapsible
review control; this is distinct from the input data hash or the embedded body hash.
A deliberate copy action is optional: unsupported browser/native clipboard access
shows an honest manual-selection fallback. The digest is not stored in the exported
privacy-reduced project manifest, and the checksum controls are excluded from printing.
The explicit next-step card explains how to download receipts and navigate to Evidence
Desk, where each file is selected manually with a declared family and local/externally
obtained *expected receipt file* SHA-256. The aggregate receipt may be sensitive; a
producer-computed checksum is not independent provenance. The redacted project manifest
is not an admissible desk receipt. Nothing is auto-uploaded or transferred across routes.
Downloads and deliberately copied OS clipboard values are outside the browser cleanup
boundary; workspace reset is not a secure erasure guarantee.

Evidence Desk reciprocally links to Project Launcher and explains receipt versus source
pins. Existing numerical calculators, receipt wire schemas, result hashes, unit meanings,
financial research claims, source rights and admission rules remain unchanged.

## Real browser journeys (synthetic inputs only)

Use the existing pinned Python Playwright browser QA dependency, and build the root or
Pages static export with an empty API base. Run:

```sh
python apps/web/tests/browser_workflows.py --base / --receipt /tmp/workflow-root.json
python apps/web/tests/browser_workflows.py --base /quantai/app/ --receipt /tmp/workflow-pages.json
```

The first root attempt preserved two tester failures (an accessible-label prefix matched
both the receipt-family selector and the filter). It is not a rendered-view failure;
the corrected test uses the exact visible receipt-family name. Both 390px and 1440px
root journeys then passed all eight cases:

- Keyboard-start and run all 10 guided synthetic steps, including three registered
  negative controls; independently validate redacted envelope content SHA, status and
  no clearances; clear and verify zero steps.
- Generate three distinct project-family receipts. Download exact JSON and compare the
  displayed receipt SHA-256 independently against the file bytes. Validate the redacted
  manifest and each separately reported observation unit (strategy 6 paired observations,
  forecast 33 issues/27 paired, fixed basket 1 snapshot). The clipboard fallback appeared
  in the headless environment and was usable by manual selection. No independence claim.
- Deliberately click the actual Evidence Desk link, confirm empty destination, and import
  all three downloaded receipts while offline. Independently verify the redacted desk body
  commitment, exact three-family counts, zero source replays and zero authorization. Reject
  both duplicate and wrong-pin receipts without losing previous admitted items; then reset
  local workspace and verify no receipt remains. Filter does not mutate admitted rows.
- Download and manually choose one generated CSV with explicit declarations and matching
  pin; confirm exact synthetic origin and six paired rows, clear the result.

After initial route resources were loaded, these in-memory calculations and receipt
operations attempted **zero HTTP requests** in the actual offline browser, made no
localStorage/sessionStorage changes during each measured workflow, and had no horizontal
page overflow or uncaught JavaScript errors. The targeted root print probe independently
passed on both widths: actual downloaded receipt hashes agree with the visible output
checksum, no file checksum in redacted manifest or printed card; mobile and desktop
screenshots inspected to confirm legible cards/next-step presentation and no blank view.
The headless clipboard fallback was verified, not a claim of native clipboard behavior.

The controlled elapsed times in the receipt reflect local machine load, browser automation,
network-idle waits, generated input sizes and synthetic scope; they are not human timings
or a fair competitor benchmark. The paired user/independent analyst experiment in Q285
remains an external gate. No five-times performance or usability claim is made.

Receipts are in `reports/product_workflow_handoff_receipts.json`. Hosted CI retains the
actual root and scoped workflow receipts alongside the normal navigation sweeps; workflow
QA never bypasses input pins, hides a failure, or accesses user/customer files.


## Scoped build and cross-scope result

The separate `/quantai/app/` static build passed all 8 identical workflow journeys,
including the explicit checks that receipt-file hashes are absent from the redacted
manifest and printed view. Combined root and Pages: **16/16 full user journeys passed**
(8 per build; 4 journeys at each of 390px and 1440px), plus 2/2 root-targeted print
and 2/2 visual screenshot checks. Both builds reproduced byte-identical redacted
rehearsal, project manifest and Evidence Desk summary digests across these widths.
The first root test-run locator failures are retained in the receipt, not erased.
All 16 full journeys used only generated sample files; no HTTP request during local
processing, no observed browser storage change, no unexpected retained report after
clear. The browser clipboard copy path explicitly presented manual fallback in this
headless environment. Both static builds compiled and passed TypeScript checks.
The actual hosted fresh CI of these additional workflow tests remains pending.

## Hosted confirmation of the exact handoff revision

[Hosted web-build job 161527897702](https://github.com/Rameshwor34/quantai/actions/runs/52233954339/job/161527897702)
for `92c5f4fb37c146e048c37a94247ffc255f08050f` independently ran the official Chromium
151.0.7922.34 against the exact root and `/quantai/app/` static production exports:
132/132 navigation/recovery checks for each build and 8/8 private workflow checks for
each, for **264/264 navigation and 16/16 workflow checks** total. All hosted web-build,
Python lint-and-test and Gitleaks jobs passed; native runtime is a separate gate. A
redundant local rerun first encountered a missing Chromium wrapper target, then began
with the existing verified Chromium 158 binary but recorded two timeouts (BTC-X heading
locator and Mine page load) and was stopped during resource contention. These are not
rerun as passing browser cases; the complete independent hosted sweep on this revision
is the positive evidence. The later safe-area candidate changes UI geometry and adds
explicit nonzero-inset browser probes; it requires its own checks.
