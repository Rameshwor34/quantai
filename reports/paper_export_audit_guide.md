# Offline neutral synthetic paper lifecycle export interoperability (M1417–1424)

This is a bounded local comparison of explicitly generated exported order events to an independently pinned existing generated paper-replay receipt. It is **not broker integration**, an API connection, actual order history, live execution, authenticated third-party data, actual execution quality, investment advice, or permission to trade. The neutral format does not represent any real broker. Inputs must be user-supplied synthetic records or the checked-in hand-enumerated generated fixture; a self-declared synthetic label and SHA-256 hash do not establish external trust. No live data, accounts, credentials, network access, paid service or new dependencies.

## Eight acceptance-tested milestones

| Milestone | Addition | Industry/research value |
|---|---|---|
| M1417 | Strict versioned neutral source export, event/order IDs, declared coverage, clock and sequence semantics, explicit starting cash and symbol universe; separate file/source/expected-paper receipt pins. | Stable vendor-neutral research interoperability contract with traceable evidence, not guessed vendor mapping. |
| M1418 | Explicit causal sequence and source observation clocks; exact duplicate delivery idempotence; event-ID/sequence conflicts, out-of-order unique events, unknown fields rejected. | Prevents silent double fills and ambiguous ordering. |
| M1419 | Explicit submit, acknowledgment, partial, executed, cancel, reject, expiry transitions; no inferred fills from quotes and no synthesized acknowledgment or cancellation. | Audit-ready order state with exact delta quantities. |
| M1420 | Independent integer accounting of requested, accepted, executed, rejected, unacknowledged, open and closed residual lots. | Distinguishes acceptance from submission/execution; partial lifecycle evidence is not a terminal status. |
| M1421 | Exact buy/sell principal, explicit fee, cash and holdings reconciliation, order limit and observed ledger underflow gates. | Detects malformed records and unit/accounting errors. Does not reconstruct broker reservations or infer actual fees. |
| M1422 | Declared explicit contiguous sequence gap: keep only known prefix, quarantine all later unique rows, no invented missing evidence or complete totals. | Clear incompleteness reporting and conservative causal accounting, rather than silently repairing a history. |
| M1423 | Independently reconstruct exact expected native source receipt and lifecycle semantics from explicit native result events. Compare prefix, declared horizon, full ledger and first mismatch ordinal; mismatch is recorded, never overwritten. | Reproducible cross-format regression and transparent difference localization. |
| M1424 | Bounded aggregate/digest-only local receipt, exclusive output, pin verification plus exact recomputation, 15 focused tests. | Portable deterministic audit evidence without raw order event disclosure in reports. |

## Neutral source rules

The only accepted schema is `quantai.neutral-paper-export.v1`, mode `synthetic-export-only`, clock semantics `simulated-observation-utc`, sequence semantics `contiguous-complete-local-export`. The latter is an explicit fixture assumption, not a universal vendor sequence protocol. Required coverage is complete or prefix, with declared final expected sequence. An identical redelivery (same complete event object/ID/sequence/time) is idempotent even if delivered later. Distinct source rows must advance sequence and must not reverse source clock. Equal source clock is resolved only by explicit sequence. No sequence repair by sorting, clock translation, or inferred missing rows. Unknown post-gap lifecycle state is not interpreted. A structurally invalid row is rejected even if after a gap. Known-prefix cash and quantities are marked as prefix, complete totals null when sequence/coverage is incomplete.

Each source event includes exact event ID, source sequence, order ID, kind and UTC source observation clock. Submit additionally fields symbol, side, requested lots, integer limit cents per lot and TIF. Acknowledgment has no fabricated fields; it explicitly accepts all requested lots (a partial acknowledgment protocol is deliberately unsupported). Fill explicitly carries positive delta lots, price cents per lot, gross and fee cents. Partial must leave a positive residual; executed must complete it. Cancel/reject/expire require explicit reason token. Acknowledgment or rejection must follow submit; fill/partial/cancel/expiry must follow accepted order; no further transitions after terminal. Accepted state comes only from ACK, never inferred from fill. A source export can be complete as a row horizon yet retain open or unacknowledged orders; no implied terminal state. Source comparison uses normalized timestamp meaning, same native observation clock, not actual market timestamps. Expected lifecycle adapter derives partial/complete label from explicit native fill quantity and remaining lots, without inventing fills. Native accepted/rejected and halt cancellation come from explicit native results.

Accounting:
- requested = accepted + rejected + unacknowledged;
- accepted = executed + closed unfilled + open accepted unfilled;
- cash = initial cash - buy principal + sell principal - explicit fees;
- held lots = explicit buys - explicit sells, no short positions or negative cash.
- Buy/sell price within submitted limit; no inferred quote, queue depth, capacity, passive fill, or spread.
- The import validates observed cash and inventory, not reservation/risk-policy suitability, venue fees, amend/replace, multiple accounts, or actual trading readiness.

The expected source replay is pinned separately by exact signal/quote file hashes and a canonical paper receipt hash. The comparison binds all three pins and recomputes native replay before interpreting lifecycle equality; it does not trust an unverified expected aggregate. A complete valid export may disagree with the expected source. The comparison returns mismatch and first known differing ordinal, retains independently reconstructed observed totals, never changes raw rows. Known prefix agreement does not imply unobserved suffix agreement.

## Verified generated witness

The hand-enumerated explicit fixture includes 26 rows, 24 unique lifecycle rows and two exact redeliveries. All 24 known semantics match independently recomputed M1256 receipt; complete ledger matches. Requested 19 lots, accepted 11, explicitly filled 9, rejected 8, unacknowledged 0, cancelled unfilled 2, open residual 0. Explicit event counts: 8 submits, 4 acknowledgments, 4 rejections, 4 partial fills, 2 completing fills, 2 cancels. Initial cash 6,000¢, buy principal 5,000¢, sell principal 2,485¢, fee 18¢, ending cash 3,467¢, ALPHA 2 and BETA 1 lots.

Adversarial tests: remove sequence 9 (all redeliveries): exact first eight rows known, no fills yet, 15 later rows quarantined, complete ledger null. Truncate to one submit: 4 unacknowledged lots, neither accepted nor rejected. Change one valid explicit fee from 2¢ to 3¢: mismatch at sequence 9, independently observed cash becomes 3,466¢, never corrected to expected cash. Additional tests reject conflict, backwards clock/sequence, over-limit fills, inconsistent partial label and unsupported live-mode schema.

- Export file SHA-256 `fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb`
- Canonical export body `7c2bfdc3e86d2304545aebee710a098a1d10cef959d83e1489c7f5dd7ce04ce6`
- Independent expected native receipt body `3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a`
- Expected and observed canonical semantic trace SHA-256 `03b08708814cfd944c1f13d8e51e10260cc5b3adb184b845ec1ebfacf0a12e35`
- Two isolated CLI receipts byte-identical, 2,274 bytes: SHA-256 `fe847790d16b73b0e7e9a27408e08e491c65bb594b9f1f493547e5503bc5aea5`; independently verified body `56361c4f5be5389206e76a3197263bcfd8c20adb9fa1f6b061c31fb11c1f1e12`
- 15 focused tests passed (0.91 seconds), Ruff clean.

## Local replay

```powershell
python -I -B scripts/audit_paper_export.py run `
  --export scripts/fixtures/paper_neutral_export.json `
  --expected-export-sha256 fa099f5a1af8f07ed448a0d08a26df263c4c6a9e29bce9bdef70e94378bd9ffb `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --expected-paper-receipt-sha256 3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a `
  --out paper-export-new.json
```

Verify with identical input arguments, replace `run` with `verify` and `--out paper-export-new.json` with `--receipt paper-export-new.json --expected-receipt-sha256 fe847790d16b73b0e7e9a27408e08e491c65bb594b9f1f493547e5503bc5aea5`. No existing output is overwritten. Report only aggregates/digests, no raw event or order ID. No actual exchange connection or financial action.
