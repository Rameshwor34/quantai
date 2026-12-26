# QuantAI navigation and landing IA (M1481–1488)

This is an information-architecture upgrade of the existing terminal, not a new research result or another isolated tool. All 19 current page paths remain unchanged. A single typed route catalogue groups six domains: Research, Data, Validation, Risk, Paper, Evaluation. Desktop uses concise category disclosures and a global task search; mobile uses one bounded vertically scrolling all-tools directory. Current page and group remain visible independently of search. Native links have prefetch disabled so browsing private tools cannot start an unsolicited route request. Explicit user navigation loads the destination and restores content focus; the optional session-storage key contains only the chosen path for focus recovery, never private input or search values.

The landing retains the full Backtest Lab and adds a prospective design-partner path: synthetic Guided Rehearsal → private Project Launcher → source-free Buyer Readiness Review. Historical recorded evidence and reference methods are separate cards; stored snapshots and synthetic examples are labeled. Navigation and the guide do not constitute data rights, a buyer evaluation, production readiness, pricing, financial advice or trading permission.

| Milestone | Addition / value |
|---|---|
| M1481 | Single typed inventory of every existing route and six task categories; prevents hiding tools in a crowded header. |
| M1482 | Desktop categorized disclosure and mobile all-tools directory with bounded vertical scroll; no horizontal overflow. |
| M1483 | Global task/name/evidence-mode search and explicit no-results/reset; makes confusing workflows discoverable. |
| M1484 | Current route/group indicators, keyboard Tab/Escape, focus restoration and outside dismissal; accessible navigation. |
| M1485 | Explicit historical/stored/synthetic/local source/aggregate review modes and all-link no-prefetch; avoids misleading evidence and unsolicited private-route loads. |
| M1486 | Landing buyer workflow and historical/method cards with existing Backtest Lab anchor retained; supports prospective global partner evaluation without customer claims. |
| M1487 | Route inventory/coverage and base-path/quality regression contract; protects legacy links and static-host portability. |
| M1488 | Actual responsive Chrome at 1280, 1536 and 390px with private offline search, keyboard and real route transitions; build-tested usability. |

No route paths changed, no new deployment, no customer records or live trading. Landing cards should be treated as entry points for local evidence work, not sales/valuation claims.


### Existing mobile table regression repaired

The committed optional v7 browser contract was reproduced against a completely unchanged copy of the parent source: six mobile routes passed width/heading/label tests, but Risk Studio reported exactly 120 rows mounted beneath a closed details element (2095 total DOM elements), failing the existing zero-dormant-row assertion. The source was MissingTailWitness, whose 120 interval rows were eagerly rendered. Replace only that table with the existing lazy EvidenceTable component, preserving every date and bound, accessible headings and 100+20 pagination. The final combined stage passed unchanged full v7 --browser (Risk Studio dormant rows 0, 1566 DOM elements), including legacy keyboard/menu focus, chart fallback and malformed catalog recovery checks; expanded v40 opens and pages the exact interval table and verifies collapse unmounts it. No legacy assertion was weakened.
