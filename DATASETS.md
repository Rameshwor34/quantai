# Datasets

Every data source QuantAI uses or plans to use, with its licence, size and status. Raw data is never
committed: `data/` and `artifacts/` are git-ignored, and each file a run reads is recorded with its
SHA-256 in `data/manifest.yaml` (the admission gate: named source, usable licence, point-in-time
timestamps, measured coverage, SHA-256). Only aggregate results are published.

**Licence warning for any commercial use.** Several data sets behind the published real-data
results do not allow commercial use: Coin Metrics community data (CC BY-NC 4.0), Elliptic (CC BY-NC-ND
4.0) and Yahoo Finance prices (terms of use). Selling or licensing QuantAI with results or models built on them needs a commercial data
licence from the owner, or a rebuild on data whose licence allows it. The code itself is MIT.

## Used in the published results

| Dataset | Source | Licence | Size | Used for | Status |
|---|---|---|---|---|---|
| Coin Metrics community archive | [github.com/coinmetrics/data](https://github.com/coinmetrics/data) (`csv/<asset>.csv`, 2,258 files, data to 2026-05-23) | CC BY-NC 4.0, attribution "Coin Metrics, Inc." | 183 MB (all CSVs); `btc.csv` 2.5 MB | Real point-in-time crypto panel (monthly top-40 by reported spot volume, 79 assets ever in the universe, 9 that stopped trading); BTC price + difficulty for H4 | Used. `scripts/build_coinmetrics_panels.py`. Built panel 4.0 MB parquet |
| S&P 500 historical components | [github.com/fja05680/sp500](https://github.com/fja05680/sp500) (`S&P 500 Historical Components.csv`) | MIT (repository) | 1.6 MB | Point-in-time S&P 500 membership; candidate list for the real equity panel; survivorship measurement (§4.8.5) | Used. SHA-256 of the copy used on 24 Dec 2026: `dad1297e…40c6320` (snapshots to 21 Dec 2026) |
| S&P 500 daily prices | Yahoo Finance chart API (unofficial) | Terms of use; local research only, rows never republished | ~40 MB cache | Real equity panel, primary vendor (H1, H2, ladder) | Used. `scripts/build_real_panels.py`; cached per symbol, so a run resumes |
| US stocks & ETFs to 2017 | Kaggle `borismarjanovic/price-volume-data-for-all-us-stocks-etfs` | check page; local research only | ~500 MB | Second equity vendor: fills names Yahoo dropped, and checks that a symbol is still the same company | Used by the same script |
| Fama–French five factors + momentum, daily | [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) | free for research | 0.2 MB | Factor-adjusted alpha of the equity strategies (exploratory) | Used. `scripts/run_diagnostics.py` |
| Elliptic Bitcoin data set | Kaggle `ellipticco/elliptic-data-set` | CC BY-NC-ND 4.0 | ~690 MB unzipped | H3 on the real graph | Used, aggregate metrics only. Never publish rows |
| mempool.space difficulty | mempool.space API | public API | <0.1 MB | Cross-source check of the Coin Metrics difficulty | Used. `scripts/run_real_study.py` |
| Synthetic demo panels | QuantAI generator (`scripts/build_demo_data.py`) | CC0 | 30 MB | §4.1–4.7 demo results and the public web app | Used. Labelled SYNTHETIC everywhere |

How BTC difficulty is obtained: Coin Metrics' community file has no difficulty column, but its
`HashRate` (TH/s) is defined from the mean daily difficulty and the block count, so
`D = HashRate × 10¹² × 86400 / (BlkCnt × 2³²)` recovers it exactly (86.39 T on 2024-04-19 and 18.60 T on
2021-01-01, the published values; pinned in `tests/test_coinmetrics.py`).

## Used only to check that the data is genuine

`python scripts/verify_data.py` compares each real dataset with an independent source and writes
`reports/data_authenticity.json` (aggregates only). None of these files feeds a strategy.

| Dataset | Source | Licence | Checks |
|---|---|---|---|
| Daily crypto bars, sampled months | [Binance public file archive](https://data.binance.vision/), each file verified with Binance's SHA-256 checksum | public archive; local check only, rows never republished | Coin Metrics prices |
| Bitcoin one-minute bars (Bitstamp) | Kaggle `mczielinski/bitcoin-historical-data` | check page; local check only | Coin Metrics Bitcoin price |
| S&P 500 index level | [FRED series SP500](https://fred.stlouisfed.org/series/SP500) | S&P Dow Jones Indices copyright; local check only | Share prices and the market factor |
| IEX share prices 2013–2018 | Kaggle `camnugent/sandp500` | check page; local check only | Share prices |
| SPY fund holdings, yearly | Kaggle `devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024` | CC0 | Index membership and index weights |
| Current S&P 500 members | [Wikipedia](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) | CC BY-SA 4.0 | Index membership |

The Binance archive is read as plain files. The project has no exchange account, key or order code.

## In the guide's register, not used in a published result

| Dataset | Source | Licence | Size | Job | Status |
|---|---|---|---|---|---|
| Delisted assets archive | Kaggle `rodas86/arandkei-historical-delisted-assets-archive` | CC BY 4.0 | check page | Fill prices of delisted S&P names | Checked on 24 Dec 2026: 21 assets, none of them a missing S&P 500 name, so not used |
| Binance full history | Kaggle `jorijnsmit/binance-full-history` | check page | ~12 GB | Crypto cross-section with delistings | Kaggle host and 12 GB disk; Coin Metrics panel used instead |
| Elliptic++ | GitHub `git-disl/EllipticPlusPlus` | check repo | large | Wallet-level graph | Not started |
| G-Research Crypto Forecasting | Kaggle competition | competition rules | large | Optional external validation | Read the rules first |

## Known gaps in the real equity panel

- 53 of the 773 index members since 2016 have no usable prices. Most were acquired or failed after November 2017,
  when the free archive ends (for example Twitter, SVB, First Republic). Yearly coverage by member-day is 86% to 98%.
- There are no delisting returns: a position in a delisted name is closed at its last price.
- One symbol (`PARA`) is excluded because Yahoo's history for it is corrupt.
- 11 vendor-contradicted days (mostly spin-offs) are set to a zero return.

## Where the raw files live

- Desktop: `C:\Users\LENOVO\Desktop\quantai\data\` (git-ignored).
- Cloud build of 21 Dec 2026: `data/raw/coinmetrics/`, `data/raw/real_cm/`, `data/open/` in the build
  checkout, with copies of the two downloaded source files in the project's shared folder
  (`quantai-data/raw/`).

To rebuild every real-data result (Git Bash):

```bash
python scripts/download_data.py --open-only          # index history, factors, difficulty
python scripts/download_kaggle_anon.py               # Kaggle archives, including Elliptic
python scripts/build_real_panels.py                  # S&P 500 panel (Yahoo + Kaggle)
git clone --depth 1 https://github.com/coinmetrics/data ../coinmetrics-data
python scripts/build_coinmetrics_panels.py --cm-dir ../coinmetrics-data/csv --top-n 40 --start 2017-01-01
python scripts/run_real_study.py                     # H4, survivorship, difficulty cross-check
QUANTAI_ARTIFACTS_DIR=artifacts/real_eq python scripts/run_campaign.py --data real --markets equities
QUANTAI_ARTIFACTS_DIR=artifacts/real_cm python scripts/run_campaign.py --data real_cm --markets crypto
QUANTAI_ARTIFACTS_DIR=artifacts/real_elliptic python scripts/run_btcx.py --data elliptic
QUANTAI_ARTIFACTS_DIR=artifacts/real_eq python scripts/run_diagnostics.py --holdout-cost-check real
QUANTAI_ARTIFACTS_DIR=artifacts/real_cm python scripts/run_diagnostics.py --holdout-cost-check real_cm
python scripts/verify_data.py                        # is the data genuine? (needs the Kaggle files above)
python scripts/build_report.py && python scripts/export_web_data.py
```
