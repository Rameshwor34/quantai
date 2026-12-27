"""Feature builder, portfolio construction from scores, baselines and ML models.

Features use only data up to and including time t (causal). Labels are forward returns
over `horizon` steps (label window [t, t+horizon]), the window the purge splitter
checks against test windows. Function-free free of look-ahead: see tests/leakage.
"""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from quantai.multicurrency.model import code
from quantai.validate.purge import inner_purged_splits

FEATURE_COLUMNS: list[str] = [
    "ret_1d",
    "ret_5d",
    "ret_21d",
    "ret_63d",
    "mom_12_1",
    "vol_21d",
    "vol_63d",
    "ma_gap_21",
    "adv_z",
]

LGBM_THREADS = max(1, int(os.environ.get("QUANTAI_THREADS", "1")))

MODEL_NAMES = ["buy_and_hold", "one_over_n", "momentum", "ridge", "lightgbm", "lstm"]
ML_MODELS = ["ridge", "lightgbm", "lstm"]

PARAM_GRIDS: dict[str, list[dict]] = {
    "ridge": [{"alpha": 0.1}, {"alpha": 1.0}, {"alpha": 10.0}],
    "lightgbm": [
        {"num_leaves": 7, "min_child_samples": 80},
        {"num_leaves": 15, "min_child_samples": 50},
    ],
}


# ---------------------------------------------------------------------------
# Features and labels (wide frames)
# ---------------------------------------------------------------------------

def _validate_panel(close: pd.DataFrame) -> None:
    if not isinstance(close.index, pd.DatetimeIndex) or close.index.hasnans:
        raise ValueError("price index must contain valid dates")
    if not close.index.is_unique or not close.index.is_monotonic_increasing or not close.columns.is_unique:
        raise ValueError("panel requires unique chronological dates and unique assets")
    values = close.to_numpy(dtype=float)
    if np.isinf(values).any() or (values <= 0).any():
        raise ValueError("observed prices must be finite and positive")


def _membership(member: pd.DataFrame, frame: pd.DataFrame) -> np.ndarray:
    if not member.index.is_unique or not member.columns.is_unique:
        raise ValueError("membership labels must be unique")
    aligned = member.reindex_like(frame)
    if not aligned.isin([True, False]).to_numpy().all():
        raise ValueError("membership must explicitly identify each date and asset")
    return aligned.to_numpy(dtype=bool)


def _strict_notional(close: pd.DataFrame, volume: pd.DataFrame | None,
                     raw_close: pd.DataFrame | None, liquidity_basis: str,liquidity_currency: str | None) -> pd.DataFrame:
    """Declared contemporaneous close times reported shares; not actual turnover."""
    _validate_panel(close)
    if liquidity_basis == "unavailable":
        if volume is not None or raw_close is not None or liquidity_currency is not None:
            raise ValueError("unavailable liquidity must not supply unverified operands or currency")
        return pd.DataFrame(np.nan,index=close.index,columns=close.columns)
    if liquidity_basis != "raw_close_share_volume" or raw_close is None or volume is None:
        raise ValueError("strict liquidity requires separate contemporaneous raw close and reported share volume")
    code(liquidity_currency)
    for name, frame in (("raw close",raw_close),("reported volume",volume)):
        if not isinstance(frame,pd.DataFrame) or not frame.index.equals(close.index) or not frame.columns.equals(close.columns):
            raise ValueError(f"{name} must match exact ordered feature axes")
    _validate_panel(raw_close)
    v=volume.to_numpy(dtype=float)
    if np.isinf(v).any() or (v<0).any() or (np.isfinite(v)&(v!=np.floor(v))).any():
        raise ValueError("reported share volume must be nonnegative whole units or missing")
    with np.errstate(over="ignore",invalid="ignore"):
        proxy=raw_close.astype(float)*volume.astype(float)
    if np.isinf(proxy.to_numpy()).any():
        raise ValueError("nonfinite close-price notional proxy")
    return proxy


def compute_features(close: pd.DataFrame, volume: pd.DataFrame | None = None, *,
                     liquidity_basis: str = "legacy", raw_liquidity_close: pd.DataFrame | None = None,
                     liquidity_currency: str | None = None) -> dict[str, pd.DataFrame]:
    """Causal feature frames. Nonlegacy ADV-z uses supplied raw same-currency price and share volume.

    The default preserves historical evidence. Strict availability requires a complete
    63-session positive notional window; no volume means unknown, not zero.
    """
    _validate_panel(close)
    close = close.astype(float)
    ret = close.pct_change(fill_method=None)
    feats: dict[str, pd.DataFrame] = {
        "ret_1d": ret,
        "ret_5d": close.pct_change(5, fill_method=None),
        "ret_21d": close.pct_change(21, fill_method=None),
        "ret_63d": close.pct_change(63, fill_method=None),
        "mom_12_1": close.shift(21) / close.shift(252) - 1.0,
        "vol_21d": ret.rolling(21, min_periods=10).std(),
        "vol_63d": ret.rolling(63, min_periods=30).std(),
        "ma_gap_21": close / close.rolling(21, min_periods=10).mean() - 1.0,
    }
    if liquidity_basis != "legacy":
        dollar = _strict_notional(close,volume,raw_liquidity_close,liquidity_basis,liquidity_currency).where(lambda x:x>0)
        logdv = np.log(dollar)
        feats["adv_z"] = logdv-logdv.rolling(63,min_periods=63).mean()
        return feats
    if raw_liquidity_close is not None or liquidity_currency is not None:
        raise ValueError("raw liquidity close and currency require an explicit nonlegacy basis")
    if volume is not None:
        dollar = (close * volume.reindex_like(close)).where(lambda x: x > 0)
        logdv = np.log(dollar)
        adv_z = logdv - logdv.rolling(63, min_periods=20).mean()
        feats["adv_z"] = adv_z.where(dollar.notna())
    else:
        feats["adv_z"] = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    return feats


def cross_sectional_z(frame: pd.DataFrame, member: pd.DataFrame | None = None) -> pd.DataFrame:
    """Z-score each row (date) across assets using only that date's cross-section.

    With ``member`` (boolean, same shape) the mean and deviation come from that date's universe
    members only, so a stock outside the universe never influences a member's feature.
    """
    values = frame.to_numpy(dtype=float)
    arr = values if member is None else np.where(_membership(member, frame), values, np.nan)
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mu = np.nanmean(arr, axis=1, keepdims=True)
        sd = np.nanstd(arr, axis=1, keepdims=True)
    z = (values - mu) / np.where(sd > 1e-12, sd, np.nan)
    return pd.DataFrame(z, index=frame.index, columns=frame.columns)


def compute_labels(close: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """Forward return over [t, t+horizon]: close[t+horizon] / close[t] - 1."""
    _validate_panel(close)
    if isinstance(horizon, bool) or not isinstance(horizon, (int, np.integer)) or horizon < 1:
        raise ValueError("horizon must be a positive integer")
    return close.shift(-horizon) / close - 1.0


def cost_inputs(close: pd.DataFrame, volume: pd.DataFrame | None, *,
                liquidity_basis: str = "legacy", raw_liquidity_close: pd.DataFrame | None = None,
                     liquidity_currency: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Causal volatility and ADV frames for the cost model.

    Row t is known before trading at the start of period t: rolling stats through t-1.
    Nonlegacy ADV requires 21 preceding supported positive close-price notional proxies.
    """
    ret = close.pct_change(fill_method=None)
    sigma = ret.rolling(21, min_periods=10).std().shift(1)
    if liquidity_basis != "legacy":
        proxy=_strict_notional(close,volume,raw_liquidity_close,liquidity_basis,liquidity_currency)
        # All 21 preceding expected bars must have positive notionals. Zero
        # observed share volume and missing values are distinct but neither
        # can support a positive executable ADV assumption.
        return sigma,proxy.where(proxy.gt(0)).rolling(21,min_periods=21).mean().shift(1)
    if raw_liquidity_close is not None or liquidity_currency is not None:
        raise ValueError("raw liquidity close and currency require an explicit nonlegacy basis")
    if volume is not None:
        dollar = (close * volume.reindex_like(close)).where(lambda x: x > 0)
        adv = dollar.rolling(21, min_periods=10).mean().shift(1)
    else:
        adv = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    return sigma, adv


def make_long_frame(
    close: pd.DataFrame,
    volume: pd.DataFrame | None = None,
    horizon: int = 1,
    member: pd.DataFrame | None = None,
    *,
    liquidity_basis: str = "legacy",
    raw_liquidity_close: pd.DataFrame | None = None,
    liquidity_currency: str | None = None,
    seasoning_eligible: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Tidy (row = date x ticker) frame with features, label, sigma, adv and time index.

    ``member`` (boolean date x ticker) restricts the usable rows to universe members on that date:
    non-member rows get NaN features, so they are neither trained on nor scored. A member's own
    price history from before it joined still feeds its rolling features (known at the time).
    """
    dates = pd.DatetimeIndex(close.index)
    tickers = [str(c) for c in close.columns]
    t_len, m_len = len(dates), len(tickers)
    feats = compute_features(close, volume, liquidity_basis=liquidity_basis,raw_liquidity_close=raw_liquidity_close,liquidity_currency=liquidity_currency)
    label = compute_labels(close, horizon)
    sigma, adv = cost_inputs(close, volume, liquidity_basis=liquidity_basis,raw_liquidity_close=raw_liquidity_close,liquidity_currency=liquidity_currency)
    data: dict[str, np.ndarray] = {
        "date": np.repeat(dates.values, m_len),
        "ticker": np.tile(np.asarray(tickers, dtype=object), t_len),
        "time_idx": np.repeat(np.arange(t_len), m_len),
    }
    # Features are standardised across assets each day (no time-series information is used).
    inside = None if member is None else _membership(member, close)
    if seasoning_eligible is not None:
        if dates.tz is None or any(t.utcoffset().total_seconds()!=0 for t in dates):
            raise ValueError("strict seasoning requires an explicit UTC decision calendar")
        if (not isinstance(seasoning_eligible,pd.DataFrame) or not seasoning_eligible.index.equals(close.index)
                or not seasoning_eligible.columns.equals(close.columns) or not all(pd.api.types.is_bool_dtype(d) for d in seasoning_eligible.dtypes)
                or seasoning_eligible.isna().any().any()):
            raise ValueError("explicit seasoning eligibility must match exact ordered axes")
        season=seasoning_eligible.to_numpy(dtype=bool)
        inside=season if inside is None else inside&season
        data["seasoning_eligible"]=season.ravel()
        data["decision_eligible"]=inside.ravel()
        data["decision_at_utc"]=np.repeat([d.isoformat() for d in dates],m_len)
    effective_member=None if inside is None else pd.DataFrame(inside,index=close.index,columns=close.columns)
    for col in FEATURE_COLUMNS:
        z = cross_sectional_z(feats[col], effective_member).to_numpy(dtype=float)
        data[col] = (z if inside is None else np.where(inside, z, np.nan)).ravel()
    data["label"] = label.to_numpy(dtype=float).ravel()
    data["sigma"] = sigma.to_numpy(dtype=float).ravel()
    data["adv"] = adv.to_numpy(dtype=float).ravel()
    if liquidity_basis != "legacy":
        proxy=_strict_notional(close,volume,raw_liquidity_close,liquidity_basis,liquidity_currency)
        data["liquidity_basis"]=np.repeat(liquidity_basis,t_len*m_len)
        data["liquidity_currency"]=np.repeat(liquidity_currency,t_len*m_len)
        data["liquidity_observed"]=proxy.notna().to_numpy().ravel()
        data["liquidity_positive"]=proxy.gt(0).to_numpy().ravel()
        data["liquidity_feature_support"]=feats["adv_z"].notna().to_numpy().ravel()
        data["prior_adv_support"]=adv.notna().to_numpy().ravel()
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "ticker"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Portfolio construction from scores
# ---------------------------------------------------------------------------

def scores_to_weights(
    scores: pd.DataFrame,
    *,
    quantile: float = 0.2,
    long_short: bool = True,
    min_assets: int = 6,
    gross: float = 1.0,
) -> pd.DataFrame:
    """Cross-sectional long-short quantile portfolio from scores.

    Long the top `quantile` and short the bottom `quantile` (if long_short), equal
    weight inside each leg, gross exposure `gross`, net zero for long-short.
    """
    if not np.isfinite(quantile) or not 0 < quantile <= 1 or not np.isfinite(gross) or gross < 0:
        raise ValueError("invalid quantile or gross exposure")
    if not isinstance(min_assets, (int, np.integer)) or min_assets < 1:
        raise ValueError("min_assets must be a positive integer")
    if not scores.index.is_unique or not scores.columns.is_unique or np.isinf(scores.to_numpy(dtype=float)).any():
        raise ValueError("scores require unique labels and finite observed values")
    w = pd.DataFrame(0.0, index=scores.index, columns=scores.columns)
    for dt in scores.index:
        row = scores.loc[dt].dropna()
        if len(row) < min_assets:
            continue
        n = max(1, int(np.floor(len(row) * quantile)))
        n = min(n, len(row) // 2 if long_short else len(row))
        if n <= 0:
            continue
        ranked = row.sort_values(kind="mergesort")
        longs = ranked.index[-n:]
        if long_short:
            shorts = ranked.index[:n]
            w.loc[dt, longs] = gross / (2.0 * n)
            w.loc[dt, shorts] = -gross / (2.0 * n)
        else:
            w.loc[dt, longs] = gross / n
    return w


def momentum_scores(close: pd.DataFrame, *, skip: int = 21, lookback: int = 252) -> pd.DataFrame:
    """12-1 momentum score: close[t-skip] / close[t-lookback] - 1 (skip last 21 days)."""
    return close.shift(skip) / close.shift(lookback) - 1.0


def mask_to_rebalance(weights: pd.DataFrame, freq: str = "W-FRI", start_row: int = 0) -> pd.DataFrame:
    """Keep weights only on the last observation of each period; other rows become NaN (hold).

    This keeps the engine's one-bar delay intact: the weights of the last day of the
    week are applied on the next trading day.
    """
    idx = pd.DatetimeIndex(weights.index)
    if freq.upper() in {"M", "ME", "M_END"}:
        freq = "M"
    period = pd.Series(idx, index=idx).dt.to_period(freq)
    is_rebal = period != period.shift(-1)  # last observation of each period
    out = weights.astype(float).copy()
    out.loc[~is_rebal.to_numpy()] = np.nan
    if not isinstance(start_row, (int, np.integer)) or start_row < 0:
        raise ValueError("start_row must be a nonnegative integer")
    out.iloc[:start_row] = np.nan
    return out


# ---------------------------------------------------------------------------
# Regressors
# ---------------------------------------------------------------------------

class RidgeRegressor:
    def __init__(self, alpha: float = 10.0) -> None:
        self.alpha = float(alpha)
        self.model = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=self.alpha))])

    def fit(self, X: np.ndarray, y: np.ndarray) -> RidgeRegressor:
        self.model.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict(X)


class LGBMRegressor:
    def __init__(self, seed: int = 42, num_leaves: int = 15, min_child_samples: int = 50, n_estimators: int = 150) -> None:
        import lightgbm as lgb

        self.model = lgb.LGBMRegressor(
            n_estimators=int(n_estimators),
            learning_rate=0.05,
            num_leaves=int(num_leaves),
            min_child_samples=int(min_child_samples),
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.8,
            reg_lambda=1.0,
            random_state=int(seed),
            n_jobs=LGBM_THREADS,  # results do not depend on this (deterministic row-wise histograms)
            verbose=-1,
            deterministic=True,
            force_row_wise=True,
        )

    def fit(self, X: np.ndarray, y: np.ndarray) -> LGBMRegressor:
        self.model.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.asarray(self.model.predict(X), dtype=float)


def make_regressor(name: str, seed: int = 42, **params):
    if name == "ridge":
        return RidgeRegressor(alpha=float(params.get("alpha", 10.0)))
    if name == "lightgbm":
        return LGBMRegressor(
            seed=seed,
            num_leaves=int(params.get("num_leaves", 15)),
            min_child_samples=int(params.get("min_child_samples", 50)),
            n_estimators=int(params.get("n_estimators", 150)),
        )
    raise ValueError(f"unknown regressor: {name}")


# ---------------------------------------------------------------------------
# LSTM (PyTorch, CPU)
# ---------------------------------------------------------------------------

class LSTMRegressor:
    def __init__(
        self,
        n_features: int,
        *,
        hidden: int = 16,
        seq_len: int = 20,
        epochs: int = 5,
        lr: float = 1e-3,
        batch_size: int = 256,
        seed: int = 42,
    ) -> None:
        self.n_features = int(n_features)
        self.hidden = int(hidden)
        self.seq_len = int(seq_len)
        self.epochs = int(epochs)
        self.lr = float(lr)
        self.batch_size = int(batch_size)
        self.seed = int(seed)
        self._net = None

    def _build(self):
        from torch import nn

        class _Net(nn.Module):
            def __init__(self, n_features: int, hidden: int) -> None:
                super().__init__()
                self.lstm = nn.LSTM(n_features, hidden, num_layers=1, batch_first=True)
                self.head = nn.Linear(hidden, 1)

            def forward(self, x):
                out, _ = self.lstm(x)
                return self.head(out[:, -1, :]).squeeze(-1)

        return _Net(self.n_features, self.hidden)

    def fit(self, X: np.ndarray, y: np.ndarray) -> LSTMRegressor:
        import torch

        torch.manual_seed(self.seed)
        np.random.seed(self.seed)
        self._net = self._build()
        opt = torch.optim.Adam(self._net.parameters(), lr=self.lr)
        loss_fn = torch.nn.MSELoss()
        x_t = torch.tensor(np.nan_to_num(X, nan=0.0), dtype=torch.float32)
        y_t = torch.tensor(np.asarray(y, dtype=np.float32))
        n = len(x_t)
        rng = np.random.default_rng(self.seed)
        self._net.train()
        for _ in range(self.epochs):
            order = rng.permutation(n)
            for start in range(0, n, self.batch_size):
                idx = order[start : start + self.batch_size]
                if len(idx) < 8:
                    continue
                opt.zero_grad()
                pred = self._net(x_t[idx])
                loss = loss_fn(pred, y_t[idx])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self._net.parameters(), 1.0)
                opt.step()
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        import torch

        self._net.eval()
        x_t = torch.tensor(np.nan_to_num(X, nan=0.0), dtype=torch.float32)
        out = []
        with torch.no_grad():
            for start in range(0, len(x_t), 4096):
                out.append(self._net(x_t[start : start + 4096]).numpy())
        return np.concatenate(out) if out else np.array([])


# ---------------------------------------------------------------------------
# Out-of-fold prediction generation
# ---------------------------------------------------------------------------

@dataclass
class OOFResult:
    predictions: pd.DataFrame
    chosen_params: list[dict]


def winsorize_labels(y: np.ndarray, lower: float = 0.01, upper: float = 0.99) -> np.ndarray:
    """Clip training labels at the lower/upper quantiles (bounds from training rows only)."""
    y = np.asarray(y, dtype=float)
    if len(y) < 20:
        return y
    lo, hi = np.quantile(y, [lower, upper])
    return np.clip(y, lo, hi)


def _select_params(
    model_name: str,
    X: np.ndarray,
    y: np.ndarray,
    t_all: np.ndarray,
    train_times: np.ndarray,
    valid_feat: np.ndarray,
    seed: int,
    label_horizon: int = 1,
) -> dict:
    """Nested tuning: choose hyper-parameters on inner purged folds inside the training window."""
    grid = PARAM_GRIDS.get(model_name, [])
    if not grid:
        return {}
    inner = inner_purged_splits(train_times, n_folds=2, label_horizon=label_horizon)
    if not inner:
        return dict(grid[0])
    scores: list[float] = []
    for params in grid:
        errs: list[float] = []
        for tr_t, te_t in inner:
            tr = np.isin(t_all, tr_t) & valid_feat & np.isfinite(y)
            te = np.isin(t_all, te_t) & valid_feat & np.isfinite(y)
            if tr.sum() < 100 or te.sum() < 20:
                continue
            model = make_regressor(model_name, seed=seed, **params)
            model.fit(X[tr], winsorize_labels(y[tr]))
            pred = model.predict(X[te])
            errs.append(float(np.mean((pred - y[te]) ** 2)))
        scores.append(float(np.mean(errs)) if errs else float("inf"))
    if not np.isfinite(min(scores)):
        return dict(grid[0])
    return dict(grid[int(np.argmin(scores))])


def run_ml_oof(
    model_name: str,
    long_df: pd.DataFrame,
    folds,
    *,
    seed: int = 42,
    tune: bool = True,
    feature_cols: list[str] | None = None,
    close: pd.DataFrame | None = None,
    volume: pd.DataFrame | None = None,
    max_lstm_train: int = 3500,
    label_horizon: int = 1,
    member: pd.DataFrame | None = None,
) -> OOFResult:
    """Generate out-of-fold predictions for ridge, lightgbm or lstm on the given folds.

    Returns a long frame (date, ticker, time_idx, score, fold) for rows in test folds.
    """
    feature_cols = feature_cols or FEATURE_COLUMNS
    if long_df.duplicated(["date", "ticker"]).any():
        raise ValueError("duplicate model observations")
    if not isinstance(label_horizon, (int, np.integer)) or label_horizon < 1:
        raise ValueError("label_horizon must be positive")
    time = long_df["time_idx"]
    if not pd.api.types.is_integer_dtype(time) or time.isna().any() or (time < 0).any():
        raise ValueError("model time_idx must contain nonnegative integers")
    mapping = long_df[["time_idx", "date"]].drop_duplicates().sort_values("time_idx")
    if not mapping["time_idx"].is_unique or not mapping["date"].is_unique or not mapping["date"].is_monotonic_increasing:
        raise ValueError("model index must map uniquely to chronological dates")
    folds = list(folds)
    seen = set()
    for fold in folds:
        tr, te = np.asarray(fold.train), np.asarray(fold.test)
        for ids in (tr, te):
            if ids.ndim != 1 or not np.issubdtype(ids.dtype, np.integer) or len(np.unique(ids)) != len(ids) or (ids < 0).any() or (ids > time.max()).any():
                raise ValueError("invalid fold indices")
        if np.intersect1d(tr, te).size or seen.intersection(te.tolist()):
            raise ValueError("overlapping training or duplicate test observations")
        seen.update(te.tolist())
    if model_name == "lstm":
        if "liquidity_basis" in long_df or "seasoning_eligible" in long_df:
            raise ValueError("strict liquidity/seasoning sequence support not implemented; do not recompute legacy LSTM features")
        if close is None:
            raise ValueError("LSTM needs the wide close frame")
        return _run_lstm_oof(model_name, long_df, folds, close=close, volume=volume, seed=seed, max_train=max_lstm_train, label_horizon=label_horizon, member=member)
    X = long_df[feature_cols].to_numpy(dtype=float)
    y = long_df["label"].to_numpy(dtype=float)
    t_all = long_df["time_idx"].to_numpy(dtype=int)
    valid = np.isfinite(X).all(axis=1)
    if "seasoning_eligible" in long_df:
        season=long_df["seasoning_eligible"]
        decision=long_df.get("decision_eligible")
        if (not pd.api.types.is_bool_dtype(season) or season.isna().any() or decision is None
                or not pd.api.types.is_bool_dtype(decision) or decision.isna().any()):
            raise ValueError("explicit boolean seasoning and decision support required")
        valid &= season.to_numpy(dtype=bool)&decision.to_numpy(dtype=bool)
    if "liquidity_basis" in long_df and "adv_z" in feature_cols:
        required=long_df.get("liquidity_feature_support")
        if required is None or not pd.api.types.is_bool_dtype(required) or required.isna().any():
            raise ValueError("strict volume-dependent model requires explicit feature support")
        valid &= required.to_numpy(dtype=bool)
    parts: list[pd.DataFrame] = []
    chosen: list[dict] = []
    base_cols = long_df[["date", "ticker", "time_idx"]]
    for fold in folds:
        tr_mask = np.isin(t_all, fold.train) & valid & np.isfinite(y)
        te_mask = np.isin(t_all, fold.test) & valid
        if tr_mask.sum() < 100 or te_mask.sum() == 0:
            continue
        params = _select_params(model_name, X, y, t_all, fold.train, valid, seed, label_horizon=label_horizon) if tune else {}
        model = make_regressor(model_name, seed=seed, **params)
        model.fit(X[tr_mask], winsorize_labels(y[tr_mask]))
        pred = model.predict(X[te_mask])
        part = base_cols.loc[te_mask].copy()
        part["score"] = pred
        part["fold"] = int(fold.index)
        parts.append(part)
        chosen.append({"fold": int(fold.index), **params})
    if not parts:
        return OOFResult(pd.DataFrame(columns=["date", "ticker", "time_idx", "score", "fold"]), chosen)
    out = pd.concat(parts, ignore_index=True)
    return OOFResult(out, chosen)


def _run_lstm_oof(
    model_name: str,
    long_df: pd.DataFrame,
    folds,
    *,
    close: pd.DataFrame,
    volume: pd.DataFrame | None,
    seed: int = 42,
    max_train: int = 3000,
    label_horizon: int = 1,
    seq_len: int = 20,
    epochs: int = 4,
    hidden: int = 16,
    member: pd.DataFrame | None = None,
) -> OOFResult:
    tickers = list(close.columns)
    feats = compute_features(close, volume)
    f_arr = np.stack([cross_sectional_z(feats[c], member).to_numpy(dtype=float) for c in FEATURE_COLUMNS], axis=-1)  # (T, M, F)
    n_t, _, n_f = f_arr.shape
    y_wide = compute_labels(close, label_horizon).to_numpy(dtype=float)  # (T, M)
    t_all = long_df["time_idx"].to_numpy(dtype=int)
    tk_index = {t: i for i, t in enumerate(tickers)}
    m_all = long_df["ticker"].map(tk_index).to_numpy(dtype=int)
    feat_ok = np.isfinite(f_arr).all(axis=-1)  # (T, M)
    if member is not None:  # train on and score members only
        feat_ok &= _membership(member, close)
    rng = np.random.default_rng(seed)
    parts: list[pd.DataFrame] = []
    chosen: list[dict] = []
    base_cols = long_df[["date", "ticker", "time_idx"]]
    for fold in folds:
        train_times = np.asarray(fold.train, dtype=int)
        test_times = np.asarray(fold.test, dtype=int)
        hist = f_arr[train_times].copy()
        if member is not None:
            hist = np.where(_membership(member, close)[train_times, :, None], hist, np.nan)
        with np.errstate(invalid="ignore"):
            mu = np.nanmean(hist.reshape(-1, n_f), axis=0)
            sd = np.nanstd(hist.reshape(-1, n_f), axis=0)
        mu = np.where(np.isfinite(mu), mu, 0.0)
        sd = np.where(np.isfinite(sd) & (sd > 1e-12), sd, 1.0)
        # Scaler fit on training rows only.
        z = np.nan_to_num((f_arr - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
        tr_t_mask = np.zeros(n_t, dtype=bool)
        tr_t_mask[train_times] = True
        te_t_mask = np.zeros(n_t, dtype=bool)
        te_t_mask[test_times] = True
        valid_rows = feat_ok[t_all, m_all]
        label_ok = np.isfinite(y_wide[t_all, m_all])
        tr_idx = np.where(tr_t_mask[t_all] & valid_rows & label_ok)[0]
        te_idx = np.where(te_t_mask[t_all] & valid_rows)[0]
        if len(tr_idx) < 100 or len(te_idx) == 0:
            continue
        if len(tr_idx) > max_train:
            tr_idx = np.sort(rng.choice(tr_idx, size=max_train, replace=False))

        def _seq_for(idx: np.ndarray, z: np.ndarray = z) -> np.ndarray:
            out = np.zeros((len(idx), seq_len, n_f), dtype=np.float32)
            for k, r in enumerate(idx):
                t = int(t_all[r])
                m = int(m_all[r])
                lo = max(0, t - seq_len + 1)
                seg = z[lo : t + 1, m, :]
                out[k, seq_len - len(seg) :, :] = seg.astype(np.float32)
            return out

        x_tr = _seq_for(tr_idx)
        y_tr = winsorize_labels(y_wide[t_all[tr_idx], m_all[tr_idx]])
        model = LSTMRegressor(
            n_features=n_f,
            hidden=hidden,
            seq_len=seq_len,
            epochs=epochs,
            seed=seed + int(fold.index),
        )
        model.fit(x_tr, y_tr)
        pred = model.predict(_seq_for(te_idx))
        part = base_cols.loc[te_idx].copy()
        part["score"] = pred
        part["fold"] = int(fold.index)
        parts.append(part)
        chosen.append({"fold": int(fold.index), "hidden": hidden, "epochs": epochs})
    if not parts:
        return OOFResult(pd.DataFrame(columns=["date", "ticker", "time_idx", "score", "fold"]), chosen)
    out = pd.concat(parts, ignore_index=True)
    return OOFResult(out, chosen)


def oof_to_scores_wide(oof: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    """Pivot OOF predictions to a wide date x ticker score frame on the close calendar."""
    if oof.empty:
        return pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    if oof.duplicated(["date", "ticker"]).any():
        raise ValueError("duplicate OOF forecasts cannot be averaged silently")
    wide = oof.pivot(index="date", columns="ticker", values="score")
    wide.index = pd.to_datetime(wide.index)
    return wide.reindex(index=close.index, columns=close.columns)
