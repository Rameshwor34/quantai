# Paired local equity-curve intake (M1241–M1248)

This adapter converts a strictly declared, user-owned/authorized paired equity/NAV curve into the existing native `external_strategy_validation` input. It uses generated examples only. No customer data, paid data services, broker credentials, trading, investment recommendation or independent source certification.

| Milestone | Deliverable and commercial/research value |
|---|---|
| M1241 | Exact paired CSV plus declaration JSON or standalone paired JSON envelope, bounded byte/count grammar, duplicate-key rejection and explicit user-authorized source/currency/nav-unit/basis declarations. Gives reproducible customer-side upload contract rather than guessing vendor fields. |
| M1242 | One-to-one identical canonical UTC strategy/benchmark timestamps, fixed declared daily observation time, strictly increasing unique dates and positive NAV anchors. Prevents positional mismatch, nearest-date joining and silently manufactured returns. |
| M1243 | Known no-flow declaration plus explicit zero strategy and benchmark reported external flows per row; rejects deposits, withdrawals, offsetting flows and missing/unknown controls. Turnover independently opt-in and measured per interval; initial anchor has no previous turnover. |
| M1244 | Strict nominal calendar or weekday continuity; any missing nominal slot blocks the entire normalized return series and native report, quantifying gap count without producing a disguised multi-day return. No interpolation, resampling or weekend assumption beyond declared clock. |
| M1245 | Exact rational adjacent NAV ratio, binary64 round-trip encoding with error bound and native numeric-domain checks; positive NAV, near−1 rounding and maximum native daily return checked. |
| M1246 | Reuse exact native external strategy validator on normalized bytes; match gross/net declaration, no fabricated turnover, use native cost-sensitivity withholding; exact endpoint return vs native compounding arithmetic. |
| M1247 | Canonical aggregate-only result receipt with source, declaration, normalized and native receipt SHA-256s, deterministic sample replay, independent digest verification of actual redirected LF output. |
| M1248 | Explicit atomic no-overwrite local normalized CSV publication only on opt-in and accepted complete curve; existing paths and blocked/tampered outputs refused; generated two-format sample files and 33 tests including CLI, flow, gap and exact receipt controls. |

## Contract and examples

- Sample CSV contents (text extension to avoid treating generated test fixture as raw data): `tests/fixtures/paired_equity_curve_synthetic.txt`, configuration `tests/fixtures/paired_equity_curve_config_synthetic.json`. Standalone JSON: `tests/fixtures/paired_equity_curve_synthetic.json`.
- Every number in standalone JSON is a canonical decimal **string**. No automatic date, currency, NAV unit, percent-return or turnover detection. Matching three-letter currency declaration is user-supplied (not external account registry validation); no FX conversion. Both NAV series declare same gross/net basis. Gross and net may be analyzed in separate valid files, not mixed in a paired comparison.
- Exact UTC timestamp format `YYYY-MM-DDTHH:MM:SSZ`, identical on both legs, fixed UTC observation time for every row. This intentionally does not assume local exchange DST-close rules. Calendar daily requires consecutive calendar dates, business daily consecutive Monday–Friday labels, permitting Friday→Monday. No exchange-holiday calendar is provided: a real skipped weekday (even a legitimate holiday) blocks conversion until a separately verified calendar-compatible adapter is available. The initial NAV observation is an anchor, not a return. End timestamp date labels each subsequent return.
- Currency-unit NAV must be strictly positive, including initial anchor. Explicit reported external flow for each leg must be exactly zero (no deposits, withdrawals or inferred adjustment). Source declaration and zero cells are reported unverified, not proof that off-file cash flows did not occur. This rejects flow-affected or flow-unknown equity curves rather than inventing time-weighted or money-weighted returns.
- Optional measured one-way strategy traded notional over initial interval NAV is a fraction, not guessed from return or chart. Initial anchor empty/null; subsequent intervals all supplied when declared or no turnover column/key at all. Native cost what-if available only gross + measured turnover; net or missing turnover correctly withheld.
- A source gap returns a structured blocked receipt with no normalized bytes or native metrics. Native schema/number domain is reused and checked; no multi-day return masquerading as one daily observation.

## Run

From the project checkout:

```powershell
python -I -B scripts/intake_equity_curve.py --source tests/fixtures/paired_equity_curve_synthetic.txt --format csv --config tests/fixtures/paired_equity_curve_config_synthetic.json
python -I -B scripts/intake_equity_curve.py --source tests/fixtures/paired_equity_curve_synthetic.json --format json
```

Both print aggregate-only UTF-8/ASCII JSON with exact LF end, no disk write. Source and metadata are bounded local files. User can redirect receipt stdout to an explicitly chosen new file, then verify against independent receipt SHA and original source:

```powershell
python -I -B scripts/intake_equity_curve.py --source tests/fixtures/paired_equity_curve_synthetic.json --format json --verify-receipt <local-receipt> --expected-receipt-sha256 <independent-sha256>
```

Use `--write-normalized <new-local-path>` only when explicitly choosing to create a private normalized return CSV. Existing file, source/config path or symlink/reparse destination blocked. Native exclusive same-directory temporary/hard-link no-replace writer; no unsafe fallback. Do not publish customer's NAV, output rows or receipt without appropriate authorization and source rights. Receipt verification does not establish data accuracy, no-flow truth, absence of leakage or actual execution quality.

Official [QuantConnect local backtest results documentation](https://www.quantconnect.com/docs/v2/local-platform/backtesting/results) describes local backtest JSON charts; [cloud results documentation](https://www.quantconnect.com/docs/v2/cloud-platform/backtesting/results) distinguishes benchmark closing prices from portfolio equity. **Raw LEAN result JSON is not currently accepted.** For an authorized source, export an explicit same-unit paired NAV curve with verified timestamp/basis/flow fields first. A raw benchmark price is not necessarily total-return NAV; no arbitrary price series is auto-converted or presumed flow-free. No external service or LEAN CLI invocation was made.

## Generated witness, exact arithmetic, reproducibility

Four paired anchors 2024-01-04, 05, 08, 09 at 21:00 UTC, gross USD, explicit zero flows, measured turnover 0.5,1,0.25 (no first interval). Strategy generated NAV 1000→1100→880→924; benchmark 1000→1020→1009.8→1009.8. Three exact returns 0.10, −0.20, 0.05, vs 0.02, −0.01, 0.0. Exact endpoint simple returns −19/250 = −7.6% and 49/5000 = 0.98%; native compounded-minus-exact strategy −1.38778e−17 and benchmark −1.73472e−18. Maximum absolute binary64 return encoding error 1.11022e−17 and turnover error zero. These are arithmetic synthetic witnesses, not a market strategy result.

Both source formats normalize to same exact 166-byte native CSV SHA-256 `b4145e17f633932cb8d0ad3d51d754cad18b0f7365fa4f090ed2d37905a0bddb`; exact native receipt SHA `c284b3c4c585f60c2c648c79f951eb1df355aec76dcf9657a41966d4c530296e`. Declaration canonical digest same `3b185dd0a587b142f4948648001f45171f5cf7af995fce4f4740eb31543bbae1` while raw content identity differs per format. Replayed twice each with exact LF bytes:
- CSV receipt 6,343 bytes SHA `9d04ea30e06e56903af09b07a9dc0d85b0bff4c1f061a07b79319bd8d767ede5`, embedded content `6c865cda2e28107e8078e959bbb9115a1a30221630338e17c87c5ba7e9193b9e`.
- JSON receipt 6,283 bytes SHA `6b4a10e9ddafda0d3c93632ce8b94e90816c7f5005c97581aa738338862f3c36`, embedded content `c7b561f82468ca5dce28cce87197be05a969ddd55ee6ed09168b0fbfa3698ab8`. Exact CLI verification against redirected generated receipt passed.

33 focused generated tests and Ruff passed, including no default normalized file, explicit temp normalized output creation, no overwrite, digest tampering, raw malformed JSON, offsetting reported flows, gaps, initial positivity, basis/currency mismatch, exact native validation and CLI replay. No actual customer artifact was generated; no strategy training/market data/trading.
