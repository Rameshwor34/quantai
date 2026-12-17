"""Dataset register from the build guide (p.2). Static metadata, no data rows."""

from __future__ import annotations

# Kaggle datasets (slug, job in the study, terms, catch you must handle)
KAGGLE_REGISTER: list[dict[str, str]] = [
    {
        "slug": "ellipticco/elliptic-data-set",
        "name": "Elliptic Bitcoin transaction graph",
        "job": "BTC-X core: 203,769 tx, 234,355 edges, 49 steps; about 690 MB",
        "terms": "CC BY-NC-ND 4.0",
        "catch": "Non-commercial. Do not republish raw or modified data.",
    },
    {
        "slug": "devaangbarthwal/s-and-p-500-holdings-and-weights-spy-2000-2024",
        "name": "S&P 500 holdings and weights (SPY, 2000-2024)",
        "job": "Point-in-time S&P 500 membership",
        "terms": "CC0",
        "catch": "Annual snapshots. Patch intra-year changes with GitHub fja05680/sp500.",
    },
    {
        "slug": "borismarjanovic/price-volume-data-for-all-us-stocks-etfs",
        "name": "US stocks and ETFs daily price/volume",
        "job": "Long equity price history to 2017",
        "terms": "check page",
        "catch": "Measure how many past members are missing.",
    },
    {
        "slug": "rodas86/arandkei-historical-delisted-assets-archive",
        "name": "Historical delisted assets archive",
        "job": "Fill prices of delisted names",
        "terms": "CC BY 4.0",
        "catch": "Partial archive; report coverage per year.",
    },
    {
        "slug": "andrewmvd/sp-500-stocks",
        "name": "S&P 500 stocks (recent)",
        "job": "Recent out-of-time check (slug from guide; confirm before use)",
        "terms": "check page",
        "catch": "Never use today's members as a past universe.",
    },
    {
        "slug": "camnugent/sandp500",
        "name": "S&P 500 stocks 2013-2018 (biased by design)",
        "job": "Negative control: quantify survivorship bias, 2013-2018",
        "terms": "check page",
        "catch": "Biased by design here; never a headline result.",
    },
    {
        "slug": "mczielinski/bitcoin-historical-data",
        "name": "Bitcoin historical 1-minute data",
        "job": "BTC 1-minute bars: regimes, costs, mining revenue",
        "terms": "check page",
        "catch": "One venue; audit gaps and zero-volume bars.",
    },
    {
        "slug": "jorijnsmit/binance-full-history",
        "name": "Binance full history",
        "job": "Cross-section of crypto; take 50 pairs or fewer",
        "terms": "check page",
        "catch": "Full set is about 12 GB. Listing and delisting bias.",
    },
]

# Non-Kaggle essentials
NON_KAGGLE_REGISTER: list[dict[str, str]] = [
    {
        "name": "Elliptic++ wallet graph",
        "source": "GitHub git-disl/EllipticPlusPlus",
        "job": "Wallet-level graph: 822,942 addresses [15]",
        "terms": "check repo",
        "catch": "Large; load only needed files.",
    },
    {
        "name": "fja05680/sp500",
        "source": "GitHub fja05680/sp500",
        "job": "Intra-year S&P 500 membership changes",
        "terms": "check repo",
        "catch": "Patch annual snapshots.",
    },
    {
        "name": "Ken French factor library",
        "source": "Dartmouth Ken French data library",
        "job": "Risk factors / benchmarks",
        "terms": "research use, check page",
        "catch": "Monthly and daily files differ; document frequency.",
    },
    {
        "name": "mempool.space / blockchain.com",
        "source": "Public Bitcoin APIs",
        "job": "Difficulty, hashrate, fees",
        "terms": "check page",
        "catch": "Record fetch date; snapshot raw responses.",
    },
    {
        "name": "EIA / local tariff tables",
        "source": "EIA or local utility tariff table",
        "job": "Power price for mining simulation",
        "terms": "check page",
        "catch": "Tariffs vary by region and contract; vary as an assumption.",
    },
    {
        "name": "G-Research Crypto Forecasting",
        "source": "Kaggle competition",
        "job": "Optional external validation of crypto signals",
        "terms": "competition rules",
        "catch": "Local only. Read rules before any use.",
    },
]

# Non-Kaggle benchmark data used by the demo pipeline. Synthetic entries are
# generated locally by scripts/build_demo_data.py and labelled synthetic.
SYNTHETIC_SOURCES = {
    "synthetic_equities_v1": {
        "source": "QuantAI synthetic generator (equities, 90 names, ~5.3 years daily)",
        "licence": "CC0-1.0",
        "notes": "Prototype data for offline demo. Not real market data. Surviving, delisted and late-listed names are simulated.",
    },
    "synthetic_crypto_v1": {
        "source": "QuantAI synthetic generator (crypto, 50 pairs, ~3.6 years daily)",
        "licence": "CC0-1.0",
        "notes": "Prototype data for offline demo. Not real market data. Includes dead coins and late listings.",
    },
    "synthetic_elliptic_v1": {
        "source": "QuantAI synthetic generator (Elliptic-like graph: 203,769 nodes, 234,355 edges, 49 steps)",
        "licence": "CC0-1.0",
        "notes": "Licence-safe synthetic graph with Elliptic's public counts and schema only. Contains no Elliptic rows.",
    },
    "synthetic_btc_monthly_v1": {
        "source": "QuantAI synthetic generator (BTC monthly price and difficulty)",
        "licence": "CC0-1.0",
        "notes": "Simulated from the guide's difficulty model. Not real data.",
    },
    "synthetic_example_graph_v1": {
        "source": "QuantAI synthetic generator (small example graph for the web screen)",
        "licence": "CC0-1.0",
        "notes": "Licence-safe synthetic example graph.",
    },
}
