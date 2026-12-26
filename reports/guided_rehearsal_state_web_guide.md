# Guided Rehearsal async state correction / M2785–2792

Existing /demo-tour route, unchanged synthetic protocol. Test-first: prior isolated static build carried identical page SHA-256 9141ef80727a3114d2b6677268cb8e65d1161cc1ac58ff28dc942c9fb639c678. Offline Chrome v75 generated all ten steps, delayed/rejected export digest, cleared rehearsal, but obsolete export error reappeared. Exit 1: "obsolete export error polluted cleared rehearsal". No customer data.

1. M2785: Reproduce actual stale error after clear in unchanged built UI, not inferred from code alone.
2. M2786: Guard both success and error from export by current generation and active export identity; stale results cannot pollute reset UI.
3. M2787: Synchronous active-run guard prevents multiple calls from starting the same synthetic stage, with generation check preserving accurate execution count and prior passed steps on genuine error.
4. M2788: Single-flight export ref and disabled button, visible pending status; when user advances, cancel obsolete partial report output. Explicit repeat export still allowed.
5. M2789: Clear invalidates all pending operations. Pagehide and unmount invalidate jobs without promising secure erasure. On persisted pageshow reset generated evidence, not falsely retain stale completed progress.
6. M2790: Existing full synthetic receipt protocol, exact ordered stages, disconnected counts, authorization false, route cards and print/summary unchanged. No new readiness score or commercial claims.
7. M2791: Retain all 10 synthetic actual module steps, three negative controls, nine hostile progression controls and deterministic exact export. Browser regression checks delayed rejected export after clear, delayed success after new step, single pending export and simulated persisted page transitions.
8. M2792: Actual offline Chrome 320/390/768/1280/1536, keyboard first step, incomplete vs complete, repeat export, print, clear/cancel and no HTTP/storage; unchanged v36 browser regression and exact generic quality/base-path, TypeScript, static build.

No external calls, deployment, customer contact/data or trading. Actual history events were explicitly simulated in test; no claim of full BFCache browser navigation coverage.
