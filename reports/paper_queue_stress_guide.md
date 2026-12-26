# Fixed generated queue, capacity and fee sensitivity (M1617–1624)

This is a **synthetic sensitivity study**, not empirical calibration. It reuses and independently verifies the M1584 generated microstructure proxy from the read-only 007cd273 checkpoint, keeps the original fixture and native zero-fee engine unchanged, and applies explicitly declared hypothetical changes. No actual venue data, matching, broker access, actual fee, real trade, market impact, estimated fill probability, return edge, investment recommendation, paid dependency or live capability.

## Eight acceptance-tested milestones

| Milestone | Addition | Research/industry relevance |
|---|---|---|
| M1617 | Strict bounded fixed-plan, independent source file and M1584 BASE receipt pins, exact rederive unchanged baseline. | Transparent source provenance and reproducible sensitivity comparisons. |
| M1618 | Rational capacity multiplier, integer floor per quote side with disclosed removed capacity and discarded fraction. | Liquidity proxy sensitivity without inventing market depth or rounding up supply. |
| M1619 | Fixed ex-ante queue-ahead, ACK delay, cancel delay and tighter mark freshness, preserving input price, source, intent and observation clocks. | Separates hypothetical mechanism changes from silent relabeling/data rewrites. |
| M1620 | Run native deterministic proxy per case and independent M1584 FIFO/capacity/clock/limit checks. | Verifies generated allocations and no cross-symbol or stale fills. |
| M1621 | Explicit per-lot fictional fee overlay for the same zero-fee native fills, independent side and instrument fee/principal/quantity/cash identities. | Measures transparent mechanical cost sensitivity without fabricating execution. |
| M1622 | Independently check fee-aware buy reservations, nonnegative cash, sell fee/holdings at each known event and fill; null feasible ledger on any breach. | Does not mislabel impossible same-fill economics as feasible or infer alternative trades. |
| M1623 | Native and fee audit exact causal prefix, suffix delta reconciliation, nine fixed cases and no calibration/selection. | Prevents future contamination and validates cost/quantity flow arithmetic. |
| M1624 | Bounded aggregate receipt, pinned independent exact verification, exclusive fresh output, 11 focused tests and manifest. | Repeatable local audit evidence; zero spend and no network. |

## Mathematical scope

For generated quote side capacity C and declared numerator n, denominator d, use C' = floor(C n/d), 0 <= n <= d. Record original, retained and removed capacity and sum of discarded per-row fractional remainders as integer numerator over d. This transformation affects only explicitly declared capacities, not observation/market time, source, prices or order intent. Extra synthetic queue-ahead is fixed per submitted order, ACK/cancel delays add integer milliseconds to existing assumed delays, optional freshness cap is strictly tighter. These are sensitivity assumptions, not fitted values. M1584 native causal allocation, integer cash and inventory constraints remain unchanged.

Fee overlay is a separate **same-fill mechanical accounting** exercise. For hypothetical fee f cents per explicit filled lot, total fee = f × sum filled lots; side and per-instrument fee/quantity/principal sums are reconciled. Mechanical cash = initial cash − exact buy principal + exact sell principal − hypothetical fee. Each acknowledged buy requires remaining lots × (limit price + f) reserved; sells use observed inventory and fees deducted from exact simulated proceeds. Independently check at every trace event and after each fill that cash and reserve are nonnegative/feasible, sell fees do not exceed sale principal, holdings and sell reservations remain valid. If any violation occurs, feasible fee-aware ledger is null; signed mechanical cash is only an accounting diagnostic, **not an achievable portfolio/fill path**. No changed native acceptance, new simulation under fees, alternative trades, empirical commission, actual return or performance conclusion.

Each case independently replays prefix and full; native and fee overlay traces must have identical earlier prefix. Suffix mechanical cash difference exactly equals − incremental buy principal + incremental sell principal − incremental fee. BASE must equal the M1584 independent receipt. Altered cases can change filled populations; smaller cost/greater cash is not better execution or investment. No scenario selection or calibration.

## Actual generated nine-case sensitivity

| Case | Native hypothetical fills (lots) | Native cash cents | Mechanical fee cents | Mechanical same-fill cash cents | Fee-aware ledger |
|---|---:|---:|---:|---:|---|
| BASE | 10 | 4703 | 0 | 4703 | feasible |
| HALF-CAP | 6 | 4701 | 0 | 4701 | feasible |
| NO-CAP | 0 | 5000 | 0 | 5000 | feasible |
| QUEUE-PLUS | 6 | 4701 | 0 | 4701 | feasible |
| ACK-DELAY | 1 | 4900 | 0 | 4900 | feasible |
| CANCEL-DELAY | 12 | 4503 | 0 | 4503 | feasible |
| FEE-LOW (2 cents/lot) | 10 | 4703 | 20 | 4683 | feasible on same trace |
| FEE-INFEASIBLE (600 cents/lot) | 10 | 4703 | 6000 | -1297 | null, infeasible |
| COMBINED | 0 | 5000 | 0 | 5000 | feasible on same trace |

The deliberately extreme fee-infeasible case flags insufficient fee-adjusted buy reserve, negative fee-adjusted cash and sell fee exceeding principal; no alternative fills or portfolio computed. Fee-low and fee-infeasible both retain exactly the same native BASE trace; overlay alone changes. Combined case uses half capacity, extra queue 1 lot, ACK +2ms, cancel +1ms, fee 5 cents/lot, freshness 3ms. The original fixture remains unchanged.

## Verification

- Base checkout 007cd273dc05eb8a47be68c3f80cfcad7528dba9 (read-only).
- Source fixture file SHA-256 497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd
- M1584 BASE receipt body cb3e08e7dc0807507489bb6daec9caef8ac1cd062b28a257137df76830b59bbf
- Plan file SHA-256 1ac628568ff6c63b6c5aae31b66f08c4e7f362668c51a6a9d886ace030f3aeb0
- Canonical plan body 420830a431f6e6024ea0c7be3d108ccf670b6b56d39ef552fec38c85c9176174
- Two isolated CLI outputs byte-identical 39,701 bytes, SHA-256 fc76385af97176b676eb7779d26dcc4c9abfe46a74acecca242cfd90a0971c11
- Independently verified body d944e31e2530cf99382b4f97a1570b79170e1e5ee44b8428fe5bdd307a933c77
- 11 focused tests passed (0.66s final repeat), Ruff clean.
- Manifest lists integration-relative file hashes and independent input/receipt evidence; no source payload or credentials.

## Local reproduction

```powershell
python -I -B scripts/audit_paper_queue_stress.py run `
  --plan scripts/fixtures/paper_queue_stress_plan.json `
  --expected-plan-sha256 1ac628568ff6c63b6c5aae31b66f08c4e7f362668c51a6a9d886ace030f3aeb0 `
  --fixture scripts/fixtures/paper_microstructure.json `
  --expected-fixture-sha256 497b3eb9f90ca41119e71ceba90d7a3d1d98e4e04d30d19332a6ade8f3360edd `
  --expected-base-receipt-sha256 cb3e08e7dc0807507489bb6daec9caef8ac1cd062b28a257137df76830b59bbf `
  --out queue-stress-new.json
```

Verify with same inputs, replace run with verify and output arguments with --receipt queue-stress-new.json --expected-receipt-sha256 fc76385af97176b676eb7779d26dcc4c9abfe46a74acecca242cfd90a0971c11. No existing output overwritten, no actual financial actions.
