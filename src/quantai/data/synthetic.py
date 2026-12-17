"""Deterministic synthetic datasets for offline demos and tests.

These are NOT real market data. They mimic the schemas, counts and pathologies
(survivorship, delisting, late listings, regime shift, overlapping labels) that the
research protocol must handle, so the whole pipeline can run without downloads.
Real data is loaded through `quantai.data.loaders` after `scripts/download_data.py`.
"""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

# Synthetic signal strengths (per-asset daily alpha coefficients) and idio vol ranges.
# Tunable so the demo signal is learnable by linear and tree models.
EQUITY_ALPHA = (0.00006, 0.00004, 0.00005)
EQUITY_IDIO = (0.0085, 0.0165)
CRYPTO_ALPHA = (0.00010, 0.00007, 0.00008)
CRYPTO_IDIO = (0.022, 0.048)


def _regime_market(rng: np.random.Generator, n: int, calm: tuple[float, float], stress: tuple[float, float]) -> np.ndarray:
    """Two-state volatility regime market returns: calm and stress."""
    rets = np.empty(n)
    state = 0
    for t in range(n):
        if state == 0:
            state = 1 if rng.random() < 0.015 else 0
        else:
            state = 0 if rng.random() < 0.06 else 1
        mu, sig = calm if state == 0 else stress
        rets[t] = rng.normal(mu, sig)
    return rets


def _cross_z(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    m = np.isfinite(x)
    if m.sum() < 3:
        return np.zeros_like(x)
    mu = x[m].mean()
    sd = x[m].std()
    return (x - mu) / sd if sd > 1e-12 else np.zeros_like(x)


def generate_equity_panel(
    n_days: int = 2700,
    n_assets: int = 240,
    seed: int = 42,
) -> dict[str, Any]:
    """Synthetic daily equity panel with survivors, delisted names and late listings.

    Structure: weak cross-sectional momentum, low-volatility premium and a momentum x
    volatility interaction (so a tree model can find a nonlinear edge a linear model
    cannot). Delisted names drift down and crash on their last day; late listers skip
    the market for a positive post-listing drift.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end="2026-12-31", periods=n_days)
    tickers = [f"EQ{i:03d}" for i in range(n_assets)]
    n_delisted = max(2, int(round(0.13 * n_assets)))
    n_late = max(2, int(round(0.07 * n_assets)))
    n_survivors = n_assets - n_delisted - n_late
    assert n_survivors + n_delisted + n_late == n_assets

    start_idx = np.zeros(n_assets, dtype=int)
    end_idx = np.full(n_assets, n_days, dtype=int)
    kind = np.array(["survivor"] * n_survivors + ["delisted"] * n_delisted + ["late"] * n_late)
    for j in range(n_survivors, n_survivors + n_delisted):
        end_idx[j] = int(rng.integers(int(0.35 * n_days), int(0.9 * n_days)))
    for j in range(n_survivors + n_delisted, n_assets):
        start_idx[j] = int(rng.integers(int(0.10 * n_days), int(0.60 * n_days)))

    market = _regime_market(rng, n_days, calm=(0.00055, 0.0075), stress=(-0.00030, 0.015))
    beta = rng.uniform(0.6, 1.4, n_assets)
    idio_vol = rng.uniform(EQUITY_IDIO[0], EQUITY_IDIO[1], n_assets)
    base_dollar = rng.lognormal(mean=np.log(1.5e8), sigma=0.7, size=n_assets)

    rets = np.zeros((n_days, n_assets))
    logp = np.zeros((n_days, n_assets))
    signal_strength = 1.0
    for t in range(1, n_days):
        active = (start_idx <= t) & (t < end_idx)
        alpha = np.zeros(n_assets)
        if t > 253:
            # 12-1 momentum: log return from t-253 to t-22 (skip the last 21 days).
            mom = np.where(active, logp[t - 22] - logp[t - 253], np.nan)
            vol21 = np.where(active, rets[t - 21 : t].std(axis=0), np.nan)
            zmom = _cross_z(mom)
            zvol = _cross_z(vol21)
            c_mom, c_vol, c_int = EQUITY_ALPHA
            alpha = signal_strength * (c_mom * zmom - c_vol * zvol - c_int * zmom * zvol)
            alpha = np.where(active, alpha, 0.0)
        # distress for delisted names, IPO drift for late listers
        for j in range(n_assets):
            if not active[j]:
                continue
            div = 0.0
            if kind[j] == "delisted":
                div -= 0.0006
                if t == end_idx[j] - 1:
                    div -= 0.30
            elif kind[j] == "late" and t - start_idx[j] < 60:
                div += 0.0005
            rets[t, j] = beta[j] * market[t] + alpha[j] + div + idio_vol[j] * rng.standard_normal()
            rets[t, j] = max(rets[t, j], -0.95)
        logp[t] = logp[t - 1] + np.log1p(rets[t])

    # Assets are only observable between listing and delisting.
    obs = (np.arange(n_days)[:, None] >= start_idx[None, :]) & (np.arange(n_days)[:, None] < end_idx[None, :])
    log_prices = np.cumsum(np.log1p(rets), axis=0)
    close = 100.0 * np.exp(log_prices)
    close[~obs] = np.nan
    rets = np.where(obs, rets, np.nan)
    # Dollar volume is set first (realistic ADV), then converted to shares at the current price.
    safe_close = np.where(obs & np.isfinite(close) & (close > 0), close, 1.0)
    dollar_vol = base_dollar[None, :] * rng.lognormal(0.0, 0.4, size=(n_days, n_assets)) * (1.0 + 4.0 * np.abs(np.nan_to_num(rets)))
    volume = np.where(obs, dollar_vol / safe_close, np.nan)

    close_df = pd.DataFrame(close, index=dates, columns=tickers)
    volume_df = pd.DataFrame(volume, index=dates, columns=tickers)
    membership = pd.DataFrame(
        {
            "ticker": tickers,
            "kind": kind,
            "start": dates[start_idx],
            "end": [dates[end_idx[j] - 1] if end_idx[j] < n_days else None for j in range(n_assets)],
        }
    )
    return {
        "dates": dates,
        "tickers": tickers,
        "close": close_df,
        "volume": volume_df,
        "returns": pd.DataFrame(rets, index=dates, columns=tickers),
        "membership": membership,
        "market": pd.Series(market, index=dates),
    }


def generate_crypto_panel(
    n_days: int = 2700,
    n_pairs: int = 50,
    seed: int = 123,
) -> dict[str, Any]:
    """Synthetic daily crypto cross-section: 50 pairs or fewer, dead coins, late listings."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end="2026-12-31", periods=n_days, freq="D")
    tickers = [f"CRY{i:02d}" for i in range(n_pairs)]
    n_late, n_dead, n_cur = 6, 10, n_pairs - 16

    start_idx = np.zeros(n_pairs, dtype=int)
    end_idx = np.full(n_pairs, n_days, dtype=int)
    kind = np.array(["current"] * n_cur + ["dead"] * n_dead + ["late"] * n_late)
    for j in range(n_cur, n_cur + n_dead):
        end_idx[j] = int(rng.integers(int(0.25 * n_days), int(0.85 * n_days)))
    for j in range(n_cur + n_dead, n_pairs):
        start_idx[j] = int(rng.integers(int(0.05 * n_days), int(0.55 * n_days)))

    market = _regime_market(rng, n_days, calm=(0.0010, 0.028), stress=(-0.0010, 0.050))
    beta = rng.uniform(0.8, 1.6, n_pairs)
    idio_vol = rng.uniform(CRYPTO_IDIO[0], CRYPTO_IDIO[1], n_pairs)
    base_dollar = rng.lognormal(mean=np.log(1.2e8), sigma=0.6, size=n_pairs)

    rets = np.zeros((n_days, n_pairs))
    logp = np.zeros((n_days, n_pairs))
    for t in range(1, n_days):
        active = (start_idx <= t) & (t < end_idx)
        alpha = np.zeros(n_pairs)
        if t > 32:
            mom = np.where(active, logp[t - 8] - logp[t - 32], np.nan)
            vol14 = np.where(active, rets[t - 14 : t].std(axis=0), np.nan)
            zmom = _cross_z(mom)
            zvol = _cross_z(vol14)
            c_mom, c_vol, c_int = CRYPTO_ALPHA
            alpha = c_mom * zmom - c_vol * zvol - c_int * zmom * zvol
            alpha = np.where(active, alpha, 0.0)
        for j in range(n_pairs):
            if not active[j]:
                continue
            div = 0.0
            if kind[j] == "dead":
                div -= 0.0018
                if t == end_idx[j] - 1:
                    div -= 0.55
            elif kind[j] == "late" and t - start_idx[j] < 60:
                div += 0.0012
            rets[t, j] = beta[j] * market[t] + alpha[j] + div + idio_vol[j] * rng.standard_normal()
            rets[t, j] = max(rets[t, j], -0.97)
        logp[t] = logp[t - 1] + np.log1p(rets[t])

    obs = (np.arange(n_days)[:, None] >= start_idx[None, :]) & (np.arange(n_days)[:, None] < end_idx[None, :])
    close = 10.0 * np.exp(np.cumsum(np.log1p(rets), axis=0))
    close[~obs] = np.nan
    rets = np.where(obs, rets, np.nan)
    # Dollar volume is set first (realistic ADV), then converted to units at the current price.
    safe_close = np.where(obs & np.isfinite(close) & (close > 0), close, 1.0)
    dollar_vol = base_dollar[None, :] * rng.lognormal(0.0, 0.5, size=(n_days, n_pairs))
    volume = np.where(obs, dollar_vol / safe_close, np.nan)

    close_df = pd.DataFrame(close, index=dates, columns=tickers)
    volume_df = pd.DataFrame(volume, index=dates, columns=tickers)
    membership = pd.DataFrame(
        {
            "ticker": tickers,
            "kind": kind,
            "start": dates[start_idx],
            "end": [dates[end_idx[j] - 1] if end_idx[j] < n_days else None for j in range(n_pairs)],
        }
    )
    return {
        "dates": dates,
        "tickers": tickers,
        "close": close_df,
        "volume": volume_df,
        "returns": pd.DataFrame(rets, index=dates, columns=tickers),
        "membership": membership,
        "market": pd.Series(market, index=dates),
    }


# ---------------------------------------------------------------------------
# BTC-X synthetic graph (licence-safe; Elliptic schema and public counts only)
# ---------------------------------------------------------------------------

N_ILLICIT = 4203
N_LICIT = 42019
N_TOTAL = 203_769
N_EDGES = 234_355
N_STEPS = 49
N_FEATURES = 23
DRIFT_STEP = 43


def generate_elliptic_synthetic(
    n_features: int = N_FEATURES,
    n_edges: int = N_EDGES,
    seed: int = 7,
) -> dict[str, Any]:
    """Generate a licence-safe synthetic graph with Elliptic's public counts.

    203,769 nodes, 234,355 edges, 49 time steps, 23 features, labels licit(0)/illicit(1)/
    unknown(-1). The dark-market shutdown at step 43 shifts illicit-node features and
    lowers illicit activity (regime shift for H3).
    """
    rng = np.random.default_rng(seed)
    n_total = N_TOTAL
    n_ill, n_lic = N_ILLICIT, N_LICIT
    labels = np.concatenate([np.ones(n_ill, dtype=int), np.zeros(n_lic, dtype=int), -np.ones(n_total - n_ill - n_lic, dtype=int)])
    rng.shuffle(labels)

    steps = np.empty(n_total, dtype=int)
    ill_idx = np.where(labels == 1)[0]
    lic_idx = np.where(labels == 0)[0]
    unk_idx = np.where(labels == -1)[0]
    n_ill_pre = int(round(0.82 * n_ill))
    steps[ill_idx[:n_ill_pre]] = rng.integers(1, DRIFT_STEP, size=n_ill_pre)
    steps[ill_idx[n_ill_pre:]] = rng.integers(DRIFT_STEP, N_STEPS + 1, size=n_ill - n_ill_pre)
    steps[lic_idx] = rng.integers(1, N_STEPS + 1, size=n_lic)
    steps[unk_idx] = rng.integers(1, N_STEPS + 1, size=len(unk_idx))

    feats = rng.standard_normal((n_total, n_features)).astype(np.float32)
    m_lic = np.zeros(n_features)
    m_lic[0:4] = -0.32
    m_lic[4:8] = 0.18
    m_ill_pre = np.zeros(n_features)
    m_ill_pre[0:4] = 0.95
    m_ill_pre[4:8] = -0.20
    m_ill_pre[8:12] = 0.65
    m_ill_post = np.zeros(n_features)
    m_ill_post[0:4] = -0.95
    m_ill_post[4:8] = 0.35
    m_ill_post[8:12] = -0.65
    m_ill_post[12:16] = 1.05

    feats[lic_idx] += m_lic
    ill_pre_idx = ill_idx[:n_ill_pre]
    ill_post_idx = ill_idx[n_ill_pre:]
    feats[ill_pre_idx] += m_ill_pre
    feats[ill_post_idx] += m_ill_post
    # Unknown nodes are a mix: half look like licit, half look neutral.
    mix = rng.random(len(unk_idx)) < 0.5
    feats[unk_idx[mix]] += m_lic

    # Node degree signal (structural): add homophilous edges so graph models can help.
    pools: dict[tuple[int, int], np.ndarray] = {}
    for s in range(1, N_STEPS + 1):
        in_step = steps == s
        for c in (-1, 0, 1):
            arr = np.where(in_step & (labels == c))[0]
            if len(arr):
                pools[(s, c)] = arr
        all_arr = np.where(in_step)[0]
        if len(all_arr):
            pools[(s, 2)] = all_arr

    src = rng.integers(0, n_total, size=n_edges)
    dst = np.empty(n_edges, dtype=int)
    same_class = rng.random(n_edges) < 0.62
    src_steps = steps[src]
    src_labels = labels[src]
    dst[:] = -1
    for c in (-1, 0, 1):
        for s in range(1, N_STEPS + 1):
            mask = same_class & (src_steps == s) & (src_labels == c)
            idx = np.where(mask)[0]
            if len(idx) == 0:
                continue
            delta = rng.choice([0, 1, 2], size=len(idx), p=[0.35, 0.45, 0.20])
            ts = np.clip(s + delta, 1, N_STEPS)
            for tt in np.unique(ts):
                sub = idx[ts == tt]
                pool = pools.get((int(tt), c))
                if pool is None or len(pool) == 0:
                    pool = pools[(int(tt), 2)]
                dst[sub] = rng.choice(pool, size=len(sub))
    other = np.where(~same_class)[0]
    os_steps = src_steps[other]
    for s in range(1, N_STEPS + 1):
        sub = other[os_steps == s]
        if len(sub) == 0:
            continue
        delta = rng.choice([0, 1, 2], size=len(sub), p=[0.4, 0.4, 0.2])
        ts = np.clip(s + delta, 1, N_STEPS)
        for tt in np.unique(ts):
            dst[sub[ts == tt]] = rng.choice(pools[(int(tt), 2)], size=int((ts == tt).sum()))

    keep = dst != src
    src, dst = src[keep], dst[keep]
    codes = np.unique(src.astype(np.int64) * n_total + dst)
    src = (codes // n_total).astype(np.int32)
    dst = (codes % n_total).astype(np.int32)
    # Top up if de-duplication removed edges (rare for N this large).
    guard = 0
    while len(src) < n_edges and guard < 10:
        guard += 1
        extra_s = rng.integers(0, n_total, size=(n_edges - len(src)) * 2)
        s_step = steps[extra_s]
        delta = rng.choice([0, 1, 2], size=len(extra_s))
        t_step = np.clip(s_step + delta, 1, N_STEPS)
        extra_t = np.empty(len(extra_s), dtype=int)
        for s in range(1, N_STEPS + 1):
            for tt in (s, min(s + 1, N_STEPS), min(s + 2, N_STEPS)):
                m = (s_step == s) & (t_step == tt)
                if m.any():
                    extra_t[m] = rng.choice(pools[(int(tt), 2)], size=int(m.sum()))
        ok = extra_t != extra_s
        codes = np.unique(np.concatenate([codes, extra_s[ok].astype(np.int64) * n_total + extra_t[ok]]))
        src = (codes // n_total).astype(np.int32)
        dst = (codes % n_total).astype(np.int32)
    src, dst = src[:n_edges], dst[:n_edges]

    tx_ids = np.arange(n_total, dtype=np.int64)
    edges = np.column_stack([src, dst]).astype(np.int64)
    return {
        "tx_id": tx_ids,
        "step": steps.astype(int),
        "features": feats,
        "labels": labels.astype(int),
        "edges": edges,
        "drift_step": DRIFT_STEP,
    }


def elliptic_to_frames(data: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Convert the synthetic graph dict to parquet-friendly frames."""
    n_features = data["features"].shape[1]
    cols = {f"f{i}": data["features"][:, i] for i in range(n_features)}
    nodes = pd.DataFrame({"tx_id": data["tx_id"], "step": data["step"], "label": data["labels"], **cols})
    edges = pd.DataFrame({"src_tx": data["edges"][:, 0], "dst_tx": data["edges"][:, 1]})
    return nodes, edges


def generate_example_graph(n_nodes: int = 320, seed: int = 11) -> dict[str, Any]:
    """Small licence-safe synthetic graph for the interactive web view."""
    rng = np.random.default_rng(seed)
    labels = np.array(["illicit"] * 46 + ["licit"] * 196 + ["unknown"] * (n_nodes - 46 - 196))
    rng.shuffle(labels)
    steps = rng.integers(1, N_STEPS + 1, size=n_nodes)
    # post-drift cluster indicator for illicit nodes
    post = (labels == "illicit") & (rng.random(n_nodes) < 0.3)
    G = nx.Graph()
    for i in range(n_nodes):
        G.add_node(i)
    groups = {
        "illicit_pre": np.where((labels == "illicit") & ~post)[0],
        "illicit_post": np.where(post)[0],
        "licit": np.where(labels == "licit")[0],
        "unknown": np.where(labels == "unknown")[0],
    }
    n_edges = 640
    for _ in range(n_edges):
        g = rng.choice(["illicit_pre", "illicit_post", "licit", "unknown"], p=[0.16, 0.08, 0.52, 0.24])
        u = int(rng.choice(groups[g]))
        if rng.random() < 0.72:
            v = int(rng.choice(groups[g]))
        else:
            v = int(rng.integers(0, n_nodes))
        if u != v:
            G.add_edge(u, v)
    pos = nx.spring_layout(G, seed=seed, k=0.42, iterations=60)
    xs = np.array([pos[i][0] for i in range(n_nodes)])
    ys = np.array([pos[i][1] for i in range(n_nodes)])
    xs = 60 + 880 * (xs - xs.min()) / max(1e-9, xs.max() - xs.min())
    ys = 60 + 500 * (ys - ys.min()) / max(1e-9, ys.max() - ys.min())
    deg = dict(G.degree())
    nodes_json = [
        {
            "key": str(i),
            "label": str(labels[i]),
            "step": int(steps[i]),
            "degree": int(deg[i]),
            "x": round(float(xs[i]), 2),
            "y": round(float(ys[i]), 2),
            "size": round(float(3.5 + 1.3 * np.sqrt(deg[i])), 2),
        }
        for i in range(n_nodes)
    ]
    edges_json = [{"source": str(u), "target": str(v)} for u, v in G.edges()]
    return {
        "nodes": nodes_json,
        "edges": edges_json,
        "meta": {
            "synthetic": True,
            "note": "Licence-safe synthetic example graph. Contains no Elliptic rows.",
            "n_nodes": n_nodes,
            "n_edges": len(edges_json),
        },
    }


def generate_btc_monthly(n_months: int = 120, seed: int = 99) -> pd.DataFrame:
    """Synthetic BTC monthly price and difficulty following the guide's difficulty model.

    Zero-drift lognormal price with 55% annual volatility; monthly log-difficulty =
    1% + 0.35 x previous-month price return + N(0, 3%), with a -10% difficulty drop at
    each halving (2020-05, 2024-04). Assumption-driven synthetic data, not real history.
    """
    rng = np.random.default_rng(seed)
    months = pd.date_range("2016-01-01", periods=n_months, freq="MS")
    sigma_m = 0.55 / np.sqrt(12)
    log_price = np.log(430.0)
    log_diff = np.log(1.2e12)
    prices, diffs, subs, rets = [], [], [], []
    prev_r = 0.0
    for i, m in enumerate(months):
        if i == 0:
            r = 0.0
        else:
            r = -0.5 * sigma_m**2 + sigma_m * rng.standard_normal()
        log_price += r
        # Difficulty adjusts with a one-month lag to the last observed price return (causal).
        dlog = 0.01 + 0.35 * prev_r + rng.normal(0.0, 0.03)
        prev_r = r
        halving = m in (pd.Timestamp("2020-05-01"), pd.Timestamp("2024-04-01"))
        if halving:
            dlog -= 0.10
        log_diff += dlog
        sub = 12.5 if m < pd.Timestamp("2020-05-01") else (6.25 if m < pd.Timestamp("2024-04-01") else 3.125)
        prices.append(float(np.exp(log_price)))
        diffs.append(float(np.exp(log_diff)))
        subs.append(sub)
        rets.append(r)
    return pd.DataFrame(
        {"month": months, "price": prices, "difficulty": diffs, "subsidy": subs, "ret_price": rets}
    )
