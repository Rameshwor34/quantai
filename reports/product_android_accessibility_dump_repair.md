# Android native preview: fresh accessibility hierarchy

## Preserved failure (Jan 1)
For source `bf8e08d185b7502508ccff6d92041b77ba22b962`, exact PR merge checkout
`29eebb5b91162c7f0e975d9905d393782bbaa101`, [run 53121805743](https://github.com/Rameshwor34/quantai/actions/runs/53121805743)
passed 8,024 Python tests (26 leakage), one admitted optional skip, 364 browser
navigation checks and all retained generated market/ECB/Treasury journeys. All 323
historical artifact hashes stayed unchanged. Restored archive parity passed four
archive commitments/96 as-of cases/34,560 chart bins. Windows and iOS debug
receipts were independently verified (13 navigation frames plus iOS home).
Android compiled and booted, reached home, and retained four initial rejected
frames. Its later real failure screenshot shows the visible Start guided rehearsal
link; the accessibility lookup could not locate the exact label after 55s.
The screenshot did not establish a successful tap, so the native gate remains
failed, and the cross-platform aggregate was skipped. This is an intermittent
native accessibility/navigation evidence failure, not proof of a blank final UI.

- Failed Android artifact 18394638305 SHA-256
  `6108262cfa7bd40f17a63b213050b87955102de612e21bfa34edb93563ab241d`.
- Failure frame SHA-256
  `74f93bfd0a52500adfda5b0101c55dd52a351398af89a4e69e85c058e26d8f04`.
- All 17 available artifacts were checked against the API's size and SHA-256.

## Candidate repair and controls
The previous harness ran a dump command then read an existing fixed XML path.
[AOSP's dump command](https://android.googlesource.com/platform/frameworks/base/+/2940697c9c7d6edecc9ce1d14d9945d92139bf4e/cmds/uiautomator/cmds/uiautomator/src/com/android/commands/uiautomator/DumpCommand.java)
can log a failure and return without writing a new tree. If a prior file exists,
that can silently present stale controls. This is a confirmed harness weakness;
the exact cause of this hosted failure cannot be proved from the old receipt.

Every dump now removes only the harness-owned transient path, requires the
actual successful completion marker for that path and reads the new XML. Failed
or stale dump attempts cannot produce a successful marker or tap. On a failed
label lookup, the receipt records only bounded owned-node counts and exact versus
containing/clickable match counts, not arbitrary node text. A transient dump
failure after a visible screenshot rejects the frame and retries within the same
existing bounded frame attempts. No OCR fallback, hard-coded coordinates or
forced URL navigation are used; labels, ownership and pixel requirements remain.

The startup cover temporarily hides the WebView accessibility subtree. After
restoring its prior importance and removing the cover, the native host publishes a
subtree-content-change accessibility event when accessibility is enabled, following
[Android AccessibilityEvent's subtree change contract](https://developer.android.com/reference/android/view/accessibility/AccessibilityEvent#CONTENT_CHANGE_TYPE_SUBTREE).
This does not move focus, change app links, permissions, or readiness policy. It
is a candidate improvement to the cover handoff, not proof of the root cause.

Local native preflight tests exercise successful fresh dump, missing/error/wrong
path/mixed completion response without stale file access, and structural diagnostic
privacy. The exact failing Android emulator is only available on hosted CI;
local KVM is unavailable. A fresh hosted run must pass the original real native
navigation and screenshot gates before declaring a complete four-platform build.

## First repair run
[Run 53125444748](https://github.com/Rameshwor34/quantai/actions/runs/53125444748)
on `2291e3dd2c588fcc95812adec8ab4de052fad369` passed the Android runtime
journey. The independently pinned Android artifact 18396207970
(SHA-256 `471cf6ac190e71e6984ee242199fbbffb99ce18d6f6acddb2cc752f3bfa2a98a`)
reconciled all 11 native navigation frames with the receipt. This is successful
generated emulator evidence, not proof of the original failure's exact cause or
a deployed/physical-device release. The Python job separately failed Ruff B023
on four late-binding loop variable references in the new test mocks; no financial
tests executed in that run. Bind each mock's loop-local parameters explicitly,
rerun repository Ruff at the pinned version and all 36 preflight tests, then
repeat full CI without altering the substantive Android fix or weakening any gate.
