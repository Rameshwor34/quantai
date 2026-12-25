"""Walk-forward tail-model benchmarks and scenario attribution (research only).

All losses are signed one-observation fractions; positive means a loss.
Comparison assumes a predetermined realized return stream, fixed settings,
and a common forecast horizon. No market performance or advice is implied.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import beta, binomtest, norm

from quantai.portfolio._inputs import aligned_weights, confidence, positive_integer
from quantai.portfolio.forecast import _forecast_arrays, historical_loss_tail
from quantai.validate.inputs import bootstrap_settings, finite_vector


def tail_model_forecasts(
    returns: pd.Series, *, window: int = 120, alpha: float = .95,
    method: str = "historical", decay: float = .94,
) -> pd.DataFrame:
    """Compare fixed-window historical and Gaussian EWMA one-period forecasts.

    Gaussian EWMA assumes zero conditional mean and exponentially weighted
    squared returns, initialized independently on each trailing window with
    normalized weights. No full-sample fit or future return enters a forecast.
    """
    confidence(alpha)
    confidence(decay)
    window = positive_integer(window, "window", minimum=2)
    if method not in {"historical", "ewma_normal"}:
        raise ValueError("unknown forecast method")
    if not isinstance(returns, pd.Series):
        raise ValueError("returns must carry ordered observation labels")
    r = finite_vector(returns, "returns")
    if len(r) <= window:
        raise ValueError("evaluation needs observations after training")
    weights = decay ** np.arange(window - 1, -1, -1)
    weights /= weights.sum()
    z = norm.ppf(alpha)
    rows = []
    for i in range(window, len(r)):
        train = r[i-window:i]
        if method == "historical":
            var, es = historical_loss_tail(train, alpha)
        else:
            sigma = float(np.sqrt(weights @ np.square(train)))
            var, es = z*sigma, norm.pdf(z)*sigma/(1-alpha)
        rows.append((returns.index[i-1], var, es, -r[i]))
    out = pd.DataFrame(rows, index=returns.index[window:], columns=["train_end", "var", "es", "loss"])
    if not np.isfinite(out[["var", "es", "loss"]].to_numpy()).all():
        raise ValueError("tail model encountered nonfinite arithmetic")
    out.attrs.update(alpha=alpha, window=window, method=method, horizon_observations=1,
                     decay=decay if method == "ewma_normal" else None)
    return out


def joint_var_es_score(forecasts: pd.DataFrame, *, alpha: float) -> pd.Series:
    """FZ0 upper-loss adaptation of Fissler-Ziegel joint score.

    Patton, Ziegel & Chen (2019), J Econometrics 211:388-413, FZ0 score
    transformed from lower-return tails. Requires strictly positive ES in
    loss units (negative ES in lower-return units); no clipping is performed.
    Strict consistency assumes an appropriate distribution class with unique
    VaR and ES in this domain and integrability. Smaller is better; individual
    scores can be negative.
    """
    confidence(alpha)
    var, es, loss = _forecast_arrays(forecasts, alpha)
    if (es <= 0).any():
        raise ValueError("FZ0 requires strictly positive ES in upper-loss units")
    score = np.maximum(loss-var, 0)/((1-alpha)*es) + var/es + np.log(es) - 1
    if not np.isfinite(score).all():
        raise ValueError("joint score is nonfinite")
    return pd.Series(score, index=forecasts.index, name="fz0")


def exact_coverage_test(forecasts: pd.DataFrame, *, alpha: float, level: float = .95) -> dict:
    """Exact iid binomial reference and Clopper-Pearson interval.

    Exactness is conditional on iid Bernoulli hits; a tie at the quantile
    invalidates the continuous-hit model used here and suppresses its p-value.
    The interval describes strict exceedances under iid, not general temporal
    dependence. Small hit counts make power poor.
    """
    confidence(alpha)
    confidence(level)
    var, _, loss = _forecast_arrays(forecasts, alpha)
    n = len(loss)
    k = int((loss > var).sum())
    ties = int((loss == var).sum())
    tail = (1-level)/2
    interval = (float(beta.ppf(tail,k,n-k+1)) if k else 0.,
                float(beta.ppf(1-tail,k+1,n-k)) if k<n else 1.)
    return {"n":n, "hits":k, "ties":ties, "iid_interval":interval,
            "iid_binomial_p":float(binomtest(k,n,1-alpha).pvalue) if not ties else None,
            "iid_assumption":True}


def exact_hit_clustering(forecasts: pd.DataFrame, *, alpha: float) -> dict:
    """Exact conditional random-order reference for excessive adjacent hits.

    Given n and h hits, all subsets of h time positions are equally likely
    under iid/exchangeable hits. With k runs of ones there are
    C(h-1,k-1)*C(n-h+1,k) orderings. Fewer runs means more adjacent pairs.
    One-sided test is undefined for all/no hits or quantile ties; this checks
    only adjacency, not all forms of dependence.
    """
    confidence(alpha)
    var, _, loss = _forecast_arrays(forecasts, alpha)
    hits = loss > var
    n,h = len(hits),int(hits.sum())
    adj = int((hits[:-1] & hits[1:]).sum())
    runs = h-adj
    ties = int((loss == var).sum())
    p = None
    if 1 < h < n and not ties:
        numerator = sum(math.comb(h-1,k-1)*math.comb(n-h+1,k)
                        for k in range(1,min(runs,n-h+1,h)+1))
        p = numerator/math.comb(n,h)
    return {"n":n, "hits":h, "adjacent_pairs":adj, "hit_runs":runs, "ties":ties,
            "conditional_cluster_p":p, "alternative":"excess adjacent hits"}


def paired_joint_score_comparison(
    first: pd.DataFrame, second: pd.DataFrame, *, alpha: float, block_len: int = 10,
    n_boot: int = 1000, level: float = .95, seed: int = 42,
) -> dict:
    """Exact label-aligned comparison (first minus second), fixed one-sided direction.

    Lower FZ0 is better. Circular block percentile intervals are descriptive
    and conditional on supplied forecast streams, not retraining or a multiple-
    model significance test. No implicit dropping/reindexing of observations.
    """
    confidence(level)
    a=joint_var_es_score(first,alpha=alpha)
    b=joint_var_es_score(second,alpha=alpha)
    if not a.index.equals(b.index):
        raise ValueError("forecast pairs must have identical ordered evaluation labels")
    if not first["loss"].equals(second["loss"]):
        raise ValueError("forecast pairs must share identical realized losses")
    for f in (first,second):
        if f.attrs.get("horizon_observations") != 1:
            raise ValueError("forecast pair must declare one-observation horizon")
        if "train_end" not in f or not (f["train_end"].to_numpy() < f.index.to_numpy()).all():
            raise ValueError("forecasts must declare past-only training end")
    d=(a-b).to_numpy()
    n=len(d)
    bootstrap_settings(n,n_boot,block_len)
    if n<2 or block_len>=n:
        raise ValueError("blocks must be shorter than paired sample")
    rng=np.random.default_rng(seed)
    draws=np.empty(n_boot)
    offsets=np.arange(block_len)
    for i in range(n_boot):
        starts=rng.integers(0,n,size=math.ceil(n/block_len))
        index=((starts[:,None]+offsets)%n).ravel()[:n]
        draws[i]=d[index].mean()
    return {"n":n, "mean_first_minus_second":float(d.mean()),
            "first_mean":float(a.mean()),"second_mean":float(b.mean()),
            "percentile_interval":list(map(float,np.quantile(draws,[(1-level)/2,(1+level)/2]))),
            "level":level,"n_boot":n_boot,"block_len":block_len,
            "hypothesis_direction":"negative difference favours first",
            "conditional_on_forecasts":True}


def stress_pnl_attribution(
    weights: pd.Series, shocks: pd.DataFrame, *, notional: float, unit: str,
) -> tuple[pd.DataFrame,pd.DataFrame]:
    """Exact additive one-period P&L from user-specified fractional asset shocks.

    Components equal notional*weight*shock in supplied currency units; row sum
    reconciles total P&L, signed loss reverses it. Not an estimated probability,
    nonlinear derivatives valuation, feedback/impact model, or future prediction.
    """
    if not np.isfinite(notional) or notional<=0 or not isinstance(unit,str) or not unit.strip():
        raise ValueError("positive finite notional and explicit currency unit required")
    if not isinstance(shocks,pd.DataFrame) or not len(shocks) or not shocks.index.is_unique:
        raise ValueError("shocks need unique scenario labels")
    if not shocks.columns.is_unique:
        raise ValueError("shock assets must be unique")
    w=aligned_weights(weights,shocks.columns)
    s=shocks.to_numpy(dtype=float)
    if not np.isfinite(s).all() or (s<-1).any():
        raise ValueError("shocks must be finite simple returns >= -100%")
    p=notional*s*w
    if not np.isfinite(p).all():
        raise ValueError("scenario P&L overflow")
    components=pd.DataFrame(p,index=shocks.index,columns=shocks.columns)
    total=components.sum(axis=1)
    summary=pd.DataFrame({"pnl":total,"signed_loss":-total,"portfolio_return":total/notional,
                          "unit":unit},index=shocks.index)
    components.attrs.update(unit=unit,notional=float(notional))
    return components,summary
