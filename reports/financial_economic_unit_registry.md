# Q115 — exact typed native and transformed economic units (B54)

The audit at p. 19 requests explicit metric unit/scale and native plus transformed values to prevent 100× errors. This versioned local registry establishes a reusable exact conversion boundary; it is not a retrofit of every legacy calculation or proof of source meaning. A kind and exact context are mandatory, not inferred from a bare number or label.

Each normalized receipt contains the original integer/decimal/rational text, native unit, exact rational multiplier to the canonical unit, exact canonical value and unit, transformed exact value and unit, transformed multiplier, and semantic context. No floats/booleans, exponent escape, nonfinite input, excessive syntax/magnitude or declared nonzero resolution underflow; no clamping, implicit rounding or inferred scale.

| Semantic kind | Permitted unit family / critical distinctions |
|---|---|
| CPI index change | fraction/percent/bp; reference and calendar-month horizon |
| Simple total return | fraction/percent/bp; currency, time horizon, gross/net; complete loss allowed, below −100% rejected |
| Log reference change | log-fraction/log-percent/log-bp, reference, horizon; not simple return |
| Annual rate level / annual rate absolute change | separately typed fraction/percent/bp, reference, annual quote basis and change horizon; no annual effective-return inference |
| Period funding | fraction/percent/bp with explicit settlement period, no annualization |
| Probability | fraction/percent, event/horizon, [0,1] |
| Money amount | currency major/minor with explicit minor digits and integral minor amounts |
| Equity raw close | major/share or integral price ticks, declared currency/reference/scale, positive raw basis |
| Index level | points/ticks, named base/reference, not executable price |
| Share volume | integer nonnegative shares and native-share basis, horizon |
| FX quote | explicitly oriented quote major/base major, positive, no silent inversion |

Scale conversions are exact within the same semantic kind. Direct comparison requires the same kind and entire declared context (horizon, currency, instrument/reference, cost/quote/price basis), and recomputes both receipts. Thus equal numerical values are not enough: one-month CPI vs two-month CPI, annual quote vs settlement funding, log vs simple, EUR/USD orientation vs USD/EUR, different currencies or cost bases are withheld. No conversion of a rate level into realized return, a log return into arithmetic return, or an amount into another currency. Fractional ticks/minor target units that cannot be represented exactly are rejected, not rounded silently.

## Actual attributed public BLS unit witness

The standalone [unit-view CLI](../scripts/audit_bls_economic_unit_view.py) replays the exact pinned 2024–2025 government CPI archives already admitted in [B44](financial_bls_2025_release_gap_surprise.md), source body `3c251b7e07e8a1258221ebd9d977ff75175daeee45a81830db06ae3b6ba72361`. It does not alter B44's prior proxy results or the independently frozen [December 2026 prospective plan](financial_cpi_dec2026_prospective_freeze.md). Attribution and source terms as in B44: U.S. Bureau of Labor Statistics official archive, no market consensus or evidence of historical receipt.

All 24 fixed month labels retained; 22 one-month headline changes have exact native bp, fraction and percentage-change views. November 2025 two-month-only remains a distinct two-calendar-month metric; October absence is null and not converted to zero. For example 30 bp of displayed CPI change is exactly 3/10 percent and 3/1000 in fraction units, not a 30% change, a yield level, or a trading return. For every supported row the independent oracle verifies fraction = native bp/10,000 and percent = native bp/100. All actual values originate only from the fixed public archive fixtures; no new source, revision backfill, historic eligibility or performance claim.

```text
python -I -B scripts/audit_bls_economic_unit_view.py --archive-2024 scripts/fixtures/bls_cpi_u_release_2024.public.json --archive-2025 scripts/fixtures/bls_cpi_u_release_2025.public.json
```

Canonical body SHA-256 `4b4ab0223739efb5d4c30c908ff0de98098b3c95192ced5578ec23736d116c0d`. Generated independent cases exercise all twelve kinds and the exact transformed scales, refusals, horizon/basis conflicts and forged-receipt recomputation. Q115 remains partial: this is the shared conversion boundary plus a concrete source-adapter output; remaining legacy provider/model outputs require individually reviewed, versioned migration to the same typing (not a blanket reinterpretation of existing scores).

Verification at B53 base 21fa214ca70361185d3cf20ef7f80a4034c8d9b2: 28 focused generated/actual unit cases, 51 passing combined tests across unit and BLS gap/prospective suites, zero skips/fails; full repository Ruff clean. Two fresh CPI view CLI runs byte-identical, stdout SHA-256 `74c3600b8584b45d2e8fd813ccdd16b093c3bec9c2f4c3dc651509e6c158db76`; exact local JUnit SHA-256 `618d32c2a782a5e800578cccdd5ce782f08fad6bed3e877d555b96dcfd86bd0a`. One existing AnyIO deprecation warning. No full hosted CI.
