# QuantAI thirty-second extension: M1241–M1280

**Date:** 26 December 2026. Continues [M1201–M1240](extension_1240_milestones.md). Global, local-first research/product scope: no paid subscriptions, customer uploads, real orders, actual broker connection, external deployment, or claim of investment advantage.

| ID | Deliverable | Industry or research value |
|---|---|---|
| M1241 | Bound independent paired-equity input files and declarations | Reproducible customer-owned inputs |
| M1242 | Strict chronological identical UTC anchors | Prevent temporal benchmark misalignment |
| M1243 | Exact currency and NAV-basis agreement | Avoids incomparable capital bases |
| M1244 | Explicit zero-flow assertion and row-wise validation | Prevent deposits from masquerading as performance |
| M1245 | Exact rational adjacent NAV returns | Auditability before float conversion |
| M1246 | Optional measured turnover with empty anchor | Keeps supplied execution costs distinct |
| M1247 | Native strategy validation and normalized CSV/JSON parity | Reuses established statistics rather than inventing metrics |
| M1248 | Independently pinned repeated receipt and hostile input tests | Portable and defensible intake |
| M1249 | Independent instrument and venue quote maps | Avoids cross-symbol price substitution |
| M1250 | Explicit source signals and global causal clock | Prevents simulated row-order artifacts |
| M1251 | Shared cash and pending reservations | Portfolio-aware capacity constraints |
| M1252 | Shared gross exposure limit and inventory checks | Limits independently valid but jointly excessive orders |
| M1253 | Halt collision, stale exposure and residual cancellation | Prevents simulated execution on unusable evidence |
| M1254 | Source-specific fills and exactly conserved quantities | Auditable synthetic execution |
| M1255 | Unavailable terminal source-aware NAV remains null | Avoids fake mark-to-market valuations |
| M1256 | Prefix-invariance and independently pinned replay CLI | Reproducible multi-instrument paper research |
| M1257 | Private browser Project Launcher route | Useful self-service customer workflow |
| M1258 | One to three distinct input families, explicit declarations | Transparent evaluation assumptions |
| M1259 | Computed and supplied source pins | Detects substituted inputs |
| M1260 | Aggregate native strategy, forecast and portfolio receipts | Consistent private analysis |
| M1261 | Exact per-family coverage and withheld states | Avoids misleading pooled counts |
| M1262 | Atomic all-or-nothing validation | Prevents silently partial projects |
| M1263 | Redacted completion export and print | Shareable local evidence without raw input |
| M1264 | Python/TypeScript parity and real offline browser control tests | Verifies functional and privacy expectations |
| M1265 | Exact pinned portfolio and stress scenario admission | Reproducible confidential what-if analysis |
| M1266 | Independent currency and instrument multipliers | Cross-market risk is not one homogeneous shock |
| M1267 | Baseline versus no-op consistency | Checks valuations against a control |
| M1268 | Native currency-only comparison | Isolates FX effects |
| M1269 | Cash, position and instrument overlay attribution | Explains changes in portfolio value |
| M1270 | Cross-term and exact residual identities | Quantifies interacting shocks without double count |
| M1271 | Complete-or-null unavailable valuation policy | Prevents unwarranted precision |
| M1272 | Independent scenario/output pins and no-overwrite CLI | Reliable private risk evidence |
| M1273 | Independently pinned native project manifest | Detects altered review inputs |
| M1274 | Revalidated aggregate receipt structure and coverage | Trustworthy customer-facing summaries |
| M1275 | Default removal of raw identifiers, paths and financial metrics | Minimizes unintended disclosure |
| M1276 | Optional original-source recomputation with additional pins | Stronger independent reproduction |
| M1277 | Explicit sensitive-metric opt-in | Avoids unapproved disclosure |
| M1278 | Deterministic HTML with no script or external links | Portable offline reporting |
| M1279 | Fresh output and independent HTML verification | Detects changed review artifacts |
| M1280 | Actual mobile/desktop offline browser and print checks | Functional printable product evidence |

## Bounded evidence

- [Equity curve intake](equity_curve_intake.md): generated four paired anchors, three returns (+10%, -20%, +5%) and (+2%, -1%, 0%); exact endpoint returns -19/250 and 49/5000. 33 focused tests. This is a strict neutral adapter, not a claim that arbitrary broker/LEAN exports are supported.
- [Multi-instrument paper replay](multi_paper_guide.md): generated ALPHA/BETA example, 18+1 quote envelopes, six simulated fills (nine lots), final engine cash 3467 cents, engine NAV 5937 cents, source-aware terminal NAV withheld; gross cap 5000 cents respected. 15 focused tests. No actual execution or market performance evidence.
- [Project Launcher](private_project_launcher_guide.md): three direct native parity cases, two withheld cases, 15 hostile controls; deterministic redacted manifest, offline desktop/mobile interactive witness. Integrated TypeScript and production export generated 16 pages, launcher first-load 127 kB.
- [Private portfolio stress](private_portfolio_stress_guide.md): generated baseline 20700 minor units, combined scenario 203143/10, difference -3857/10; exact attribution residual zero, stale/missing totals null. 45 focused tests. Hypothetical sensitivity, not forecast or trade advice.
- [Private project HTML review](private_project_html_review_guide.md): 16 focused tests; default generated aggregate-only HTML 8104 bytes, original-source explicit-sensitive variant 9297 bytes; offline browser checked responsive layout and print without remote requests. No actual customer data.

The unchanged committed public artifact export was verified: 323 files, SHA-256 ca394278b44105a1eedb839d0cbef6f64d702713a9831a4de28c9b13f5beb418. Full integrated test/selection and hosted status recorded separately below after verification.

## Integrated validation and exact independent witnesses

Exact clean code revision 1eea90957cf0edbeaef22b17df474d7f3cd6c17e: 2,653 Windows unit passes and two explicitly allowed Windows symlink privilege skips; 26 mandatory leakage tests passed without skips. Total 2,679 passes of 2,681 exact test identities, zero failures. Unit identity SHA 39f6c7bf9b666349448ccd6d414bca7ac6f212012f8d08bc2b8a164fec8a41d9; leakage d6fe0b5300bc7364a646678e1a135495bf37108b0b36353fa616295735f66bd9. Validation receipt d463450f2d45391067be958286d36872b76bfe2500fce3ae383287b8ec2bb4bd; selection reconciliation e61bedd5bd2ff21484f51fd9e806eda7b1c78627a673f53f0e7567d46e131a6a; skip-policy 2777521914292b807763a7166d068d1e4ef4bfd7a0bc69eb0a3ecd3caec2d056. Ruff, all 32 Node contracts, TypeScript, 16-page production build, 139 CLI smoke checks, evidence registry and static asset snapshot passed.

Independent integrated generated replays (each run twice and byte-identity independently verified): CSV equity receipt 6343 B SHA 9d04ea30e06e56903af09b07a9dc0d85b0bff4c1f061a07b79319bd8d767ede5; JSON 6283 B SHA 6b4a10e9ddafda0d3c93632ce8b94e90816c7f5005c97581aa738338862f3c36; identical normalized 166 B SHA b4145e17f633932cb8d0ad3d51d754cad18b0f7365fa4f090ed2d37905a0bddb. Paper 4273 B SHA 2ed79b174bc2fc3febf117bfc2cb1533bab4acaa4aacb60da4e32abb7698a24c; stress 24135 B SHA 01ac6ca9f6e6026f58280805c2bc543954878646455474625c4b51ffc585c02f; private HTML 8104 B SHA 994b7f3a5a1de3a879ff39de01f2e548d0160a2414e83a7c1bc90a550f8e7259. No actual customer data.

Previous [M1240 hosted CI](https://github.com/Rameshwor34/quantai/actions/runs/51902836051) succeeded: 2,570 Linux passes and one skip; 2,571 exact collected identities match Windows. Downloaded aggregate validation receipt f3394a9d6eae5f1ec78a57c7fbbf2c978264f00e15f0336f3ff7c6ecb797b4f5 structurally verified (raw JUnit not downloaded). Selection reconciliation f18f6163bc158895be505af235b8cc36bfad48570b4d4b76374ce2675e95e4ab; exact source package extraction and verification both edc5f8c93d2f55c4cee132eb82d9dc2afa21d0a0fa3067afbb529cea5f600079. Deployment job skipped. M1280 hosted CI pending at publication.
