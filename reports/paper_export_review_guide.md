# Offline synthetic neutral export discrepancy review (M1449–1456)

This is a bounded fixed scenario **review report**, not execution, repair, broker reconciliation or external communication. It extends M1417–1424's strict neutral importer by classifying and prioritizing independently observed synthetic discrepancies, including cases where final money agrees despite different event history. Input is the hand-enumerated generated export and independently pinned generated paper trace, unchanged. The explicit altered examples are not market or brokerage evidence. No real order, account, credential, network access, paid dependency, strategy recommendation or actual operational incident.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1449 | Exact externally pinned fixed-plan, baseline export, generated source pair and expected native receipt; fixed transformations with old-value preconditions and copied input. | Audit scenario reproducibility and evidence provenance, no source mutation. |
| M1450 | Full known contiguous row-level comparison after first mismatch, using explicit sequence, exact order identity and semantic event kind; no comparing unrelated order fields. | Detects multiple differences beyond one generic mismatch flag without causal misalignment. |
| M1451 | Explicit bounded severity taxonomy and known discrepancy, unknown coverage, combined, invalid and exact-clear review statuses. | Distinguishes a genuine comparable difference from lack of evidence; deterministic human review priority. |
| M1452 | Exact aggregate signed, absolute and max-absolute numerical deltas by comparable field, integer lots/cents and source-clock nanoseconds. | Escalates redistributed fills/fee deltas hidden by netting; detects subsecond clock differences. |
| M1453 | Independent complete ledger delta checks for cash, quantity, fees, principal, held instrument count/absolute lot difference and order-state counts. | Separates lifecycle differences from final ledger differences; same money is not sufficient evidence. |
| M1454 | Quarantine gap suffix already established by importer, retain known differences before gap, complete ledger delta null when coverage unknown; structural failure stage distinct. | Prevents misleading mismatch counts and financial totals when source evidence is absent or invalid. |
| M1455 | Ten fixed control/adversarial cases, privacy-redacted aggregate evidence and source/trace commitments, no raw order/event ID, symbol, timestamp or field-level values in receipt. | Bounded evidence review without exposing raw exported account-like records; no automatic repair or escalation message. |
| M1456 | Exclusive local output, independently pinned exact recomputation, 13 focused tests, two deterministic repeat CLI witnesses. | Portable, reproducible acceptance evidence. |

## Review contract

Severity identifies review priority, **not financial loss or an incident impact estimate**. Critical includes order identity, lifecycle state, instrument/side, quantities, principal, cash/quantity/holding/state ledger and unexpected known row. High includes explicit fee, fee ledger, price/limit, observation-clock, terminal reason, time-in-force and declared horizon. Unknown is missing or unconfirmed coverage, independent of confirmed discrepancies. Invalid neutral exports get a critical structural review flag but known-comparable discrepancy remains null (no valid comparable history proven). Validation stage is redacted to schema/field, lifecycle/sequence or source-comparison; no exception text, identifier or raw source value returned. Severity counts are category findings, not count of different rows or monetary dollar value. Affected-row count deduplicates categories and counts known rows only.

Each explicit known row compares against expected sequence ordinal, with exact neutral semantic identity and kind. An identity or kind mismatch prevents comparing non-comparable subordinate fields, not guessing an alignment. For matching identity/kind the comparator can report signed, absolute and maximum absolute differences for quantities, cents, or nanoseconds; difference means observed minus expected. Integer arithmetic prevents rounded comparisons. Evidence uses category, affected count, first/last known ordinals and trace commitments; ordinal is a neutral declared sequence position, not an order ID. The generated plan is inspectable separately; no raw event or order content is attached to the receipt. Trace hashes bind reproducibility but are not a privacy/anonymity guarantee or external authenticity signature.

Complete ledger deltas exist only when the neutral source declares complete and every declared sequence is available. They compare aggregate integer cash, fees, side principal, requested/accepted/executed/rejected/unacknowledged/residual lots, count of changed instruments and absolute net lot difference, and state counts. If source coverage is prefix-only or a sequence is missing, actual known row differences remain reportable but full ledger delta is null. A prefix that contains every expected row still lacks a declared complete claim and is held as missing coverage; do not fabricate a missing sequence ordinal. A source gap never means an order, fill or financial difference is known to exist. Complete match clears the review only for this synthetic pinned evidence, never permission to trade.

## Actual fixed generated cases

| Case | Review decision | Evidence summary |
|---|---|---|
| BASE | clear exact | 24 unique matching lifecycle rows, no findings. |
| FEE | hold discrepancy | +1¢ explicit fee at known ordinal 9; +1¢ complete fee ledger, -1¢ cash ledger. |
| REDISTRIBUTED-QUANTITY | hold discrepancy | Two differing known fill rows; signed lot delta zero, absolute lot delta two; gross absolute 2,000¢, fee absolute 4¢; complete ledger totals unchanged. |
| CLOCK | hold discrepancy | One comparable source observation clock +500,000,000 ns, no monetary change. |
| STATE | hold discrepancy | One explicit terminal state changes from cancel to expiry; order-state count differs, money unchanged. |
| IDENTITY | hold discrepancy | Two known cancel rows refer to wrong order identities; subordinate fields not compared. |
| GAP | hold missing evidence | First missing ordinal 9, eight known matching rows; 15 suffix unique rows quarantined; complete ledger delta null, no known discrepancy. |
| FEE-AND-GAP | hold discrepancy and missing | Explicit +1¢ fee observed before missing ordinal 11; full ledger delta unknown. |
| PREFIX-CLAIM | hold missing evidence | All 24 known matching rows but prefix-only declaration; no missing ordinal fabricated; full ledger null. |
| INVALID-PRINCIPAL | hold invalid export | Schema/field validation failure (explicit generated principal violates quantity × price); comparable discrepancy unknown, no numerical ledger delta. |

No case repair is attempted, and baseline hash remains unchanged. The fixture case transformations are explicit planned examples, not automatically changing user-supplied records.

## Verification

- Fixed plan file SHA-256: `0d7e03cb76c367cff584fc716ad0b420b050d1f11debd884de1fb07969042190`
- Canonical plan body: `205d50fdea171e23a18761c74c0f35b3897cdc2eb9d3d9a5aacab52607429f43`
- Exact M1417 neutral import receipt body: `56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12`
- Two independent isolated `-I -B` CLI outputs byte-identical, 13,522 bytes, file SHA-256 `7e1835593e28bb8e75df9376df3e2ca1c94ec1b5aeefb14c907b48951bfa58ae`
- Independently verified review receipt body `028519ae63cc997f2464473cdd1696a841cf6901e2aacfa8268552bfdae863d8`
- 13 focused tests passed, 1.75s; Ruff clean.

## Reproduce locally

```powershell
python -I -B scripts/review_paper_export.py run `
  --plan scripts/fixtures/paper_export_review_plan.json `
  --expected-plan-sha256 0d7e03cb76c367cff584fc716ad0b420b050d1f11debd884de1fb07969042190 `
  --export scripts/fixtures/paper_neutral_export.json `
  --expected-export-sha256 fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --expected-paper-receipt-sha256 3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a `
  --out review-new.json
```

Verify with same pins, replace `run` by `verify`, replace `--out review-new.json` by `--receipt review-new.json --expected-receipt-sha256 7e1835593e28bb8e75df9376df3e2ca1c94ec1b5aeefb14c907b48951bfa58ae`. No existing output overwrite or raw trace materialization.
