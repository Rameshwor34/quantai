# Datasets

Every data source QuantAI uses or plans to use, with its licence, size and status. Raw data is never
committed: `data/` and `artifacts/` are git-ignored, and each file a run reads is recorded with its
SHA-256 in `data/manifest.yaml` (the admission gate: named source, usable licence, point-in-time
timestamps, measured coverage, SHA-256). Only aggregate results are published.

**Licence warning for any commercial use.** The two real data sets behind the published real-data
results are **non-commercial**: Coin Metrics community data (CC BY-NC 4.0) and Elliptic (CC BY-NC-ND
4.0). Selling or licensing QuantAI with results or models built on them needs a commercial data
licence from the owner, or a rebuild on data whose licence allows it. The code itself is MIT.

## Used in the published results

| Dataset | Source | Licence | Size | Used for | Status |
|---|---|---|---|---|---|
| Coin Metrics community archive | [github.com/coinmetrics/data](https://github.com/coinmetrics/data) (`csv/<asset>.csv`, 2,258 files, data to 2026-05-23) | CC BY-NC 4.0, attribution "Coin Metrics, Inc." | 183 MB (all CSVs); `btc.csv` 2.5 MB | Real point-in-time crypto panel (monthly top-40 by reported spot volume, 79 assets ever in the universe, 9 that stopped trading); BTC price + difficulty for H4 | Used. `scripts/build_coinmetrics_panels.py`. Built panel 4.0 MB parquet |
| S&P 500 historical components | [github.com/fja05680/sp500](https://github.com/fja05680/sp500) | MIT (repository) | 2.8 MB | Point-in-time S&P 500 membership; survivorship measurement (§4.8); candidate list for the real equity panel | Used. SHA-256 of the copy used on 21 Dec 2026: `5e882cf7…e29a48` |
| Synthetic demo panels | QuantAI generator (`scripts/build_demo_data.py`) | CC0 | 30 MB | §4.1–4.7 demo results and the public web app | Used. Labelled SYNTHETIC everywhere |

How BTC difficulty is obtained: Coin Metrics' community file has no difficulty column, but its
`HashRate` (TH/s) is defined from the mean daily difficulty and the block count, so
`D = HashRate × 10¹² × 86400 / (BlkCnt × 2³²)` recovers it exactly (86.39 T on 2024-04-19 and 18.60 T on
2021-01-01, the published values; pinned in `tests/test_coinmetrics.py`).

## In the guide's register, code ready, not yet run on real data

| Dataset | Source | Licence | Size | Job | What is needed |
|---|---|---|---|---|---|
| Elliptic Bitcoin data set | Kaggle `ellipticco/elliptic-data-set` | CC BY-NC-ND 4.0 | ~690 MB unzipped (153 MB zip) | BTC-X core, H3 | Kaggle host. `python scripts/download_kaggle_anon.py --only elliptic` then `QUANTAI_ARTIFACTS_DIR=artifacts/real python scripts/run_btcx.py --data elliptic`. Never publish rows |
| S&P 500 daily prices | Yahoo Finance chart API (unofficial) | Terms of use; research only | ~50 MB for ~770 tickers | Real equity panel (H1, H2, ladder) | Yahoo host. `python scripts/build_real_panels.py` now downloads every ticker that was a member since 2016 (771), not today's 503, and writes per-year coverage |
| Delisted assets archive | Kaggle `rodas86/arandkei-historical-delisted-assets-archive` | CC BY 4.0 | check page | Fill prices of delisted S&P names | Kaggle host; loader not written yet |
| US stocks & ETFs to 2017 | Kaggle `borismarjanovic/price-volume-data-for-all-us-stocks-etfs` | check page | ~500 MB | Long history, coverage check | Kaggle host |
| S&P 500 holdings 2000–2024 | Kaggle `devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024` | CC0 | small | Cross-check of the fja05680 membership | Kaggle host |
| S&P 500 2013–2018 | Kaggle `camnugent/sandp500` | check page | ~30 MB | Negative control (survivorship by design) | Kaggle host |
| BTC 1-minute bars | Kaggle `mczielinski/bitcoin-historical-data` | check page | ~300 MB | Regimes, intraday costs | Kaggle host |
| Binance full history | Kaggle `jorijnsmit/binance-full-history` | check page | ~12 GB | Crypto cross-section with delistings | Kaggle host and 12 GB disk; Coin Metrics panel used instead |
| Elliptic++ | GitHub `git-disl/EllipticPlusPlus` | check repo | large | Wallet-level graph | Not started |
| Ken French daily factors | Dartmouth data library | free for research | 178 KB | Factor-adjusted alphas | Dartmouth host |
| mempool.space difficulty / hashrate | mempool.space API | free API | <100 KB | Cross-source check of the Coin Metrics difficulty | mempool.space host |
| G-Research Crypto Forecasting | Kaggle competition | competition rules | large | Optional external validation | Read the rules first |

"Kaggle host", "Yahoo host" and so on mean that the cloud build environment used on 21 Dec 2026 could
not reach that site; the desktop can. Everything in the second table is fetched by scripts that
already exist; nothing needs to be hand-copied.

## Where the raw files live

- Desktop: `C:\Users\LENOVO\Desktop\quantai\data\` (git-ignored).
- Cloud build of 21 Dec 2026: `data/raw/coinmetrics/`, `data/raw/real_cm/`, `data/open/` in the build
  checkout, with copies of the two downloaded source files in the project's shared folder
  (`quantai-data/raw/`).

To rebuild the real crypto inputs anywhere:

```bash
git clone --depth 1 https://github.com/coinmetrics/data ../coinmetrics-data
python scripts/build_coinmetrics_panels.py --cm-dir ../coinmetrics-data/csv --top-n 40 --start 2017-01-01
python scripts/run_real_study.py
QUANTAI_ARTIFACTS_DIR=artifacts/real_cm python scripts/run_campaign.py --data real_cm --markets crypto
python scripts/build_report.py && python scripts/export_web_data.py
```
