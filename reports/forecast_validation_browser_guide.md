# Private forecast-validation browser workflow

The **Validate forecasts** route (`/forecast/`) complements the native research-only CLI. A browser running the local static site or HTTPS can calculate descriptive probability scores over user-supplied paired binary forecasts. It does not train or deploy a model, request market data, submit a trade, authenticate timestamps or establish commercial data rights.

## Input and controls

1. Declare a fixed integer horizon in 1–10,080 minutes, a canonical UTC second cutoff in 1900–2199, and a contiguous issue-group block length in 1–32.
2. Choose or drop one local ASCII CSV (1–4,096 rows, 512 KiB maximum), or use the independently hash-pinned generated fixture.
3. Require the exact header `instrument,issue_utc,target_utc,label_available_utc,label,model_probability,baseline_probability`; strictly increasing issue/instrument keys and exact timestamps; no reordering or imputation. A label and its first-availability timestamp must be both present or both empty. The target must be exactly the declared horizon after issue. A probability is blank for abstention or a literal decimal inside [0,1], verified before binary64 conversion.
4. Every issue must be at or before cutoff. Only labels available by cutoff and predictions from both models enter paired scores. Inspect issued and eligible coverage separately; a different support or selection process may change model ranking.

## Report and uncertainty

- Brier on original probabilities; clipped log diagnostic at epsilon 1e-6; fixed ten-bin descriptive ECE. Hollow calibration markers identify bins with fewer than 20 paired rows; the exact counts and undefined values appear in tables.
- Brier skill is withheld for no support, zero/rounded-zero baseline Brier or nonfinite ratio.
- Noncircular contiguous issue-cluster blocks, row-weighted loss-gap percentile sensitivity, all supplied groups including zero-paired groups, seed 271828, 1,000 planned draws. Require at least 12 paired groups and total groups at least four block lengths; withhold if fewer than 95% valid draws. The browser reproduces CPython integer-seed MT19937 and getrandbits/rejection randrange for this bounded contract; 2,500 exact mixed-range draws and Python decoded score/interval parity are tested. Numerical tolerance is relative 1e-10, absolute 1e-12, not bitwise floating-point equivalence. An interval is not a guarantee of inferential coverage.
- Changing declarations discards the result. The explicit clear/cancel button discards the report and selected file. Neither this route nor its calculation library writes user data to persistent browser storage or makes network requests. JavaScript garbage collection is not a secure-erasure promise.

## Aggregate export

The browser exports a distinct `quantai-external-forecast-validation-browser-envelope-v1` document containing the decoded native-schema aggregate body and SHA-256 of the sorted-key ECMAScript JSON UTF-8 body. Native Python float serialization differs; this is not a native CLI receipt. No raw input rows, instruments, source filenames, or paths are exported. Endpoint timestamps, counts, input digest and scores remain and should be reviewed before sharing.

The generated fixture comes from `tests/fixtures/external_forecasts_synthetic.txt` (SHA-256 `2f4e3253997e649729b2e9a40439a7fbce8de4eaeac094094a06026bca0940a4`), 33 issued rows, 17 issue groups, 27 paired rows at the declared cutoff. It is generated evidence only. There is no claim about a real security, crypto instrument or profitable strategy.

## Reproduce locally

`node apps/web/tests/extension-web-v29.cjs` after installing the existing locked web dependencies validates the browser engine. `pytest tests/test_external_forecast_validation_web_parity.py` independently compares decoded arithmetic and resampling against Python. The optional `--browser` mode requires built static output under the existing base-path convention and a local Chromium instance; it never deploys. See the native `scripts/validate_external_forecasts.py --help` for its separate exact-byte receipt interface.
