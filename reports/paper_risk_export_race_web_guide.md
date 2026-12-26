# Paper Risk Review export race / M2745–2752

Existing route /paper-risk. Test-first: previous already built static workspace had byte-identical paper-risk page (SHA-256 532cedf0516c750472ee3dc936df13aaf45591552ffee1c345ea57302d04ce43). v74 browser test, synthetic generated fixture, offline localhost, delayed digest then file replacement: on original route, old visible card was removed but the stale JSON was nevertheless downloaded. Exit 1, assertion "stale report download after replacement". No actual receipt/customer data.

1. M2745: Reproduce concrete stale async output race using real browser and delayed digest, not inferred from source only.
2. M2746: Every input/pin invalidation increments generation token and clears active export state; new audit preserves its own generation rather than canceling itself. Clear and replacement cancel the visible audit.
3. M2747: Guard export completion and errors with both generation and export job identity. No obsolete download/error attached to a changed input. Cancellation is logical, not guaranteed JavaScript memory erasure.
4. M2748: Prevent concurrent duplicate export via synchronous ref, disabled button and visible pending status with cancellation explanation. Successful explicit repeat export remains supported.
5. M2749: Replacement/invalid native receipt clears obsolete pin, input picker reset for same-file retry, exact lowercase SHA length and separate pin required. No new source inference.
6. M2750: Preserve native review, aggregate receipt, redacted export, print privacy, known/unknown NAV and shadow-only scope. No original trace replay, avoided loss, alternative execution or real account claim.
7. M2751: v74 retains generated fixture and 31 hostile frame/pin/reseal controls, deterministic exact export. Additional actual test for obsolete pending success and pending failure after input/pin changes and stale pin replacement.
8. M2752: Real offline Chrome 320/390/768/1280/1536, generated fixture, repeat exact export, print privacy, wrong pin retry, replacement/drop, clear, no HTTP/storage; unchanged v38 actual and Node regression. Generic web quality, TypeScript, static export tested separately.

Only generated fixture tested; no orders, external calls, customer data or deployment. Existing redacted JSON bytes unchanged for admitted receipt.
