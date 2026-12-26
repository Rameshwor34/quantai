# Oil spot reference acquisition blocker and synthetic witness (M1633–1640)

Real price payload was **not acquired**. This is a source-acquisition blocker plus deterministic synthetic method witness; no actual oil data or real-world performance finding. No fee, credentials, repeated retries, bypass, redistribution or trades.

## Verified official sources and exact failed requests

Official EIA public history pages identify [Cushing, Oklahoma WTI spot FOB](https://www.eia.gov/dnav/pet/hist/rwtcd.htm) and [Europe Brent spot FOB](https://www.eia.gov/dnav/pet/hist/rbrted.htm), in nominal U.S. dollars per barrel, daily date labels. Both pages advertise full history XLS downloads; local existing Python has no Excel binary parser, so the official full daily history tables were requested as documented public data representations, not scraped into a simulated actual source. Both requests to EIA returned HTTP 403 on their first bounded request. No subsequent attempt to fetch alternate EIA paths. EIA [reuse policy](https://www.eia.gov/about/copyrights_reuse.php) generally permits use with acknowledgement but flags third-party resources; [EIA technical notes](https://www.eia.gov/state/seds/sep_prices/notes/pr_petrol.pdf) identify Refinitiv/LSEG upstream for WTI spot series. Commercial rights not cleared.

Independent official Federal Reserve Bank of St. Louis FRED distribution identifies the same published EIA series [DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO), [DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU): daily dollars/barrel, not seasonally adjusted, EIA attribution. [FRED export help](https://fred.stlouisfed.org/help/graphs/share-my-fred-graph/export-options) documents CSV data exports; [terms](https://fred.stlouisfed.org/legal/terms/) include usage and third-party restrictions. A separate single official FRED CSV request timed out; no retry. No comparison with earlier World Bank monthly file because that is the already captured same source vintage, not new daily data.

Exact failed acquisition receipts, stored privately outside Git checkout (no source files exist from these attempts):
- eia-oil-source-receipt.json SHA 04579651cef6453422f8c9794dd52e798a6c15bb73c4405f5c918a0efc8b91e1; WTI request start 2026-12-26T07:14:27.073408+00:00 and Brent 2026-12-26T07:14:27.303110+00:00, both HTTP403.
- fred-eia-oil-source-receipt.json SHA ef78197b8e46ee86be5acf7978da3502934411994785b8489d4aeeb0317ea7ce; request start 2026-12-26T07:14:53.631669+00:00; bounded request https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO,DCOILBRENTEU; TimeoutError. No response completion or source byte SHA asserted for failed requests.

No claim of a released snapshot, verified source data schema/coverage, receipt of oil prices, original market publication clocks, or current commercial permission. Web metadata is not a substitute for exact private source payload. A separate authorized successful public capture is required before any real data admission.

## Synthetic witness protocol

Deterministically generated fictional CSV uses expected header observation_date,DCOILWTICO,DCOILBRENTEU; this contract is a test hypothesis, not an observed FRED CSV schema. No actual EIA/FRED prices or dates claimed. Synthetic integer cents per barrel, signed numeric including negative and zero; empty or dot alternate missing markers, strict finite decimal bounds, canonical increasing unique dates, no annual/weekend label assumption beyond numeric date validation. Ratio percent changes only where both endpoints strictly positive; do not misclassify a negative hypothetical price as missing, take absolute value, log-transform, coerce to zero or divide through zero/negative. The hypothetical 2020 stress value is deliberately invented, not actual April 2020 WTI quotation.

Fixed 2019–20, 2021–23, 2024–26 fictional scenarios, not historical economic windows with data. Common-support spot spread Brent minus WTI and changes in cents, exact identity Δspread = ΔBrent − ΔWTI. Adjacent original CSV rows must be no more than four calendar days apart; both series require both endpoints, do not bridge a missing row or long gap. Percentage changes on stricter common positive-endpoint support, rounded to 1e-6 percentage point ticks. Count support/losses, sign counts, integer rounded means and nearest-rank 5/50/95 quantiles; suppress fewer than five synthetic observations. No market/execution calendar proof.

The generated fixture 79 invented rows (SHA e83c1d1ba33209054c6b51d7c328cb4c402e4123c1bf43607e7f1831fe4d51be) tests one negative and one zero WTI price; fictional stress window 32 labels, 28 common levels, 22 common dollar change pairs and 19 positive-percent pairs. Three dollar-change pairs survive but ratio withheld because of nonpositive endpoint; eight endpoint-missing pairs plus one long gap excluded. These are test assertions, not actual findings. No raw data or synthetic row export in aggregate.

## Reproduce blocked-status witness offline

```powershell
python scripts/audit_oil_reference_witness.py --blocked-eia-receipt "C:\private\eia-oil-source-receipt.json" --blocked-fred-receipt "C:\private\fred-eia-oil-source-receipt.json" --receipt "C:\private-output\oil-witness.json"
python scripts/audit_oil_reference_witness.py --blocked-eia-receipt "C:\private\eia-oil-source-receipt.json" --blocked-fred-receipt "C:\private\fred-eia-oil-source-receipt.json" --receipt "C:\private-output\oil-witness.json" --verify-sha256 <printed-digest>
```

Stdlib-only Python -I -S -B supported. Fresh output only; verify exact blocked receipt pins, regenerate fictional fixture and aggregate deterministically. Two runs and independent exact verification produced identical 9056-byte *synthetic-only* receipt SHA b7e5e31dbfc9aa0b155a87ea64e0c27cb0036808415e7ac64843e3c0b35ed161, inner 4e05fbf3c5df38a3cfe3611be5bcc92afddd5bcc9dba93cf19861850199a86a9. Actual oil price coverage unavailable. No return, strategy, trading, prediction, valuation or commercial claim.
