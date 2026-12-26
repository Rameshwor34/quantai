# Generated fictional session/TIF supplied evidence (M2465–2472)

Existing native paper engine supports DAY/GTC and explicitly expires DAY at a UTC calendar day, not a venue session. Existing provider-readonly profile supports DAY/GTC only. This separate generated supplied-observation audit models explicit fictional session intervals and bounded immediate decision windows under a deliberately declared test profile. It is not an exchange protocol, actual trading calendar, order engine, fill model or routing; all records supplied by a fictional fixture.

| Milestone | Acceptance and value |
|---|---|
| M2465 | Bounded canonical generated session schedule with unique venue/session identities and explicit UTC half-open intervals, including cross-midnight and separate later sessions; reject overlapping/unknown sessions. |
| M2466 | Strict supplied request/ack/fill/terminal identity and source/observation clocks, independently pinned local tape, exact review cut and prefix replay. ACK must be in declared open session. |
| M2467 | DAY deadline is the acknowledged session close, not UTC midnight; supplied fill allowed after midnight within same declared session; expired deadline alone never infers terminal. Explicit later observed terminal residual required. |
| M2468 | IOC claims require explicit bounded fictional immediate deadline (up to 5s, within session), supplied partial quantities only before deadline, separate explicit terminal residual. Unknown pending if deadline passes before observed terminal. |
| M2469 | FOK full supplied fill accepted only as one complete fill before deadline; explicit zero-fill terminal claim allowed, partial FOK contradictory and quarantined. No generated execution. |
| M2470 | GTC remains outstanding during known closed interval, no automatic expiry; separately supplied fill must be within declared open same-venue session. No out-of-session or deadline-boundary fill accepted. |
| M2471 | Exact per-order requested = supplied filled + explicit terminal residual + outstanding/unknown units at each review; exact duplicate idempotence, conflicting identity/clock/state quarantine and incomplete scope withhold; no inferred actual status/tradability from calendar. |
| M2472 | Independently recomputed prefix/full state commitments, aggregate-only bounded receipt, exclusive no-overwrite output and exact verification; twelve hand/adversarial tests covering all above plus malformed deadlines, overlap, future clocks and tamper. |

Generated overnight DAY requested5, acknowledged Jan11 23:58:01, supplied fill2 at Jan12 00:02 still within fictional session to 00:05; at 00:06 deadline passed, residual3 unknown, only source expiry observed 00:08 proves explicit terminal residual3. GTC requested3 remains outstanding closed between overnight sessions, supplied fill1 at 00:21 next declared session, later explicit cancel residual2. IOC requested4, supplied fill2 before exact 00:02:13 deadline, residual2 unknown until separate later terminal observation. FOK full3 supplied claim, separate no-fill explicit terminal3, adverse partial1 on another FOK quarantined and no fill counted. Exact duplicate delayed DAY terminal no new result. No fill probability, queue priority, real venue status, timezone/holiday assumptions or actual order; all session times fictional.

Run:

    python -I -B scripts/audit_paper_session_tif_evidence.py run --fixture scripts/fixtures/paper_session_tif_evidence.json --expected-fixture-sha256 5b458433338222113a1776fae9c8b188f06abbcea45b90c2b35b493ede990f0f --out session.tif.receipt.json

Verify same source pin using verify and --receipt/--expected-receipt-sha256 instead of --out. Generated claims only; no broker, account, real data, actual orders, money, credentials or network.
