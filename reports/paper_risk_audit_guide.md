# Offline multi-instrument paper risk limit audit (M1369–1376)

This is an **independent shadow audit** of the exact existing generated M1256 paper simulator baseline. It does not enforce a broker limit, alter a baseline fill, create a counterfactual portfolio, send an order, liquidate holdings, or authorize trading. There is no real market evidence, paid dependency, exchange connection, credential or recommendation. The useful engineering result is checking where an explicit prospective risk policy would have blocked baseline native activity.

## Eight acceptance-tested milestones

| Milestone | Added | Research/industry value |
|---|---|---|
| M1369 | Strict immutable plan, independently pinned generated signal and quote source files, source mapping validation. | Reproducible policy and protection against silent threshold/source changes. |
| M1370 | Independent integer long-only ledger reconstruction; reconcile baseline cash, quantities, side principal and fees. | Detects inconsistent risk exposure/timing accounting without trusting summary alone. |
| M1371 | Source-aware bid valuation from latest comparable exact applied quotes at observed clock, no wrong feed/future/stale/missing substitution. Cash + held lots only. | Fail-closed NAV, not a fake mark or optimistic carry-forward. |
| M1372 | Exact inclusive daily loss and running peak drawdown thresholds using integer products; separate causal pre/post samples. | Avoids boundary rounding and prevents baseline fills from erasing a risk breach. |
| M1373 | Loss latch across UTC day boundary; same-day loss cannot self-clear; unknown data pause; two complete observations below both limits for recovery. | Explicit, deterministic and auditable recovery discipline; no override route. |
| M1374 | Shadow gate before native event using current observable source mark and pre-action portfolio; cross-tab native open/rejected outcomes and unchanged baseline fills at blocked clocks. | Shows where an additional control would matter without claiming the alternative execution outcome. |
| M1375 | Exact causal prefix at 10 seconds, independent baseline replay, generated multiday recovery oracle. | Verifies future append cannot modify prior decisions; checks the separate recovery state machine. |
| M1376 | Bounded aggregate receipt, no per-order raw records, exclusive fresh local output, independently pinned exact recomputation; 14 tests. | Reproducible evidence with no network or spend. |

## Contract

For long-only cash-funded USD lots, NAV = cash + sum(quantity × latest same-source fresh observed bid), integer cents. A missing held mark means null NAV. Zero holdings do not require a mark. A current source context must be independently admitted, exactly projected, and present in the native applied-quote trace; a more recent conflict, invalid observation, or unapplied quote defeats comparability. Age is limited by the strictest explicit policy/source/native freshness cap. No actual settlement or liquidation prices implied.

Given positive reference R and complete observed NAV V, breach is inclusive exactly when (R - V) × 10,000 ≥ R × threshold_bps. Day reference is the first complete positive observed NAV each UTC date (pre-action first, then post-action if necessary). It is not exchange session opening NAV or official close. Peak is the running complete observed high-water across the generated replay, including earlier days. Process known pre and post marks causally; if either mark breaches, latch. Zero NAV also latches; null NAV pauses without inventing a denominator or changing reference. A loss latch does not clear on the same UTC date even if NAV improves. On a later date recovery requires two consecutive complete observations below both thresholds, one tick per observed clock; a new loss restarts that day's latch, any missing mark resets recovery progress, and peak never resets. A data-only pause can recover within the same day after two qualifying samples. No manual override parameter or reset API.

A gate at each baseline-native event uses previous circuit state and currently observable marks on **pre-action** baseline holdings. It hypothetically blocks all native submissions (including sells) and flags fills that baseline still produced. Native rejections are cross-tabulated, not counted as hypothetical successful alternative executions. Actual baseline remains unchanged; subsequent shadow diagnostics follow baseline holdings/cash, not an invented blocked portfolio. Therefore the counts are not an estimate of avoided loss, actual protection, prevented trades or achieved returns. The multiday recovery witness uses a direct generated NAV oracle, not multi-day native market evidence.

## Verified generated evidence

Policy: 50 bps daily loss, 100 bps peak drawdown, 10s additional mark-age cap, two complete recovery samples. Existing source pair remains unchanged. For the exact base replay: 25 observation clocks, 18 known NAVs and 7 unknown, lowest known post-action NAV 5,937¢; final NAV null. Actual simulator ledger unchanged: ending cash 3,467¢, ALPHA 2 lots, BETA 1 lot, 18¢ fees. Four native submissions would allow (two native open, two native rejected); four would block (two native open, two native rejected). Four baseline-generated fill events occurred during hypothetical block. These are diagnostics only. At the prior cutoff there were 11 observation clocks, all known, 5,938¢ NAV; future append leaves the exact risk trace unchanged. Direct multiday recovery oracle allowed-vector: true, false, false, false, false, true, false, false, true.

- Plan file SHA-256 `74b97457d84a893bec51a780cce6c3eacc77febdf786bd94e1116a2e55153b7b`
- Plan canonical body `c5163d639cd4f119b522feed79e15dd58b4c2e51a582319319a156c476fc5730`
- Two independent `-I -B` CLI receipts byte-identical, 2,966 bytes, SHA-256 `00e32fe9a6a9be0cb8ac03f91d804999da240a8e53b8f3c1efe664541157f446`
- Independently verified receipt body `43dfc55dc73f7ab1a9eed4c08fc9827d12109b323b16fdf0d53b4570712996e7`
- Baseline canonical receipt unchanged `3b1488eab6af438db86dcca0977d002b7fa918bcd77e67cdfb22e2360be4809a`
- 14 focused tests passed, Ruff clean.

## Reproduce locally

```powershell
python -I -B scripts/audit_paper_risk.py run `
  --plan scripts/fixtures/paper_risk_plan.json `
  --expected-plan-sha256 74b97457d84a893bec51a780cce6c3eacc77febdf786bd94e1116a2e55153b7b `
  --signals scripts/fixtures/multi_paper_signals.json `
  --expected-signals-sha256 67d0f3611546989efbcccf0e88a17e2b2b804811c7dbab556516b311c3dc587d `
  --quotes scripts/fixtures/multi_paper_quotes.json `
  --expected-quotes-sha256 3e2bb6c35e329a383250dfce9f9fdbb9837c50a1514eecd468570f0a6bd14cd0 `
  --out risk-audit-new.json
```

Verify with same arguments, replace `run` with `verify`, and replace `--out risk-audit-new.json` with `--receipt risk-audit-new.json --expected-receipt-sha256 00e32fe9a6a9be0cb8ac03f91d804999da240a8e53b8f3c1efe664541157f446`. The output is aggregate and bounded. No raw trace persisted or new source access required.
