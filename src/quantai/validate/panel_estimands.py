"""Controlled ragged-panel estimands and pseudoreplication diagnostics.

Synthetic loss differences only. Equal-calendar and pooled-row targets are
distinct when membership size is related to date difficulty. Date-bootstrap
intervals are exploratory, not proven calibrated or market evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t

from quantai.validate.bootstrap import circular_block_index_matrix
from quantai.validate.robustness import monte_carlo_tail_interval

SCHEMA="ragged_panel_estimands_v1"
N_DATES=96
SEEDS=(42,43,44)
REPLICATES=48
BASE_SEED=1567
MEMBERSHIPS=("balanced","ragged")
AR_VALUES=(0.,.6)
EFFECTS=(0.,.2)
BLOCK_LENGTHS=(4,12)
BOOT_DRAWS=199
ALPHA=.05
METHODS=("pooled_iid_t","equal_date_block_4","equal_date_block_12")


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def matched_loss_differences(candidate: pd.Series,benchmark: pd.Series) -> pd.Series:
    """Benchmark minus candidate loss on *identical* ordered keys."""
    if not candidate.index.equals(benchmark.index):
        raise ValueError("candidate and benchmark must share exact matched panel keys")
    if not np.isfinite(candidate.to_numpy(dtype=float)).all() or not np.isfinite(benchmark.to_numpy(dtype=float)).all():
        raise ValueError("nonfinite paired loss")
    if (candidate<0).any() or (benchmark<0).any():
        raise ValueError("losses must be nonnegative")
    return (benchmark-candidate).rename("loss_difference")


def panel_date_means(values: pd.Series, membership: pd.MultiIndex, seeds: tuple[int,...]) -> tuple[pd.Series,dict]:
    """Equal seed within asset/date, equal asset within date, equal calendar date.

    Membership is a predeclared (date,asset) roster. All fixed seed rows must
    occur exactly once per roster pair; dates cannot silently disappear.
    """
    if not isinstance(values.index,pd.MultiIndex) or list(values.index.names)!=["date","asset","seed"]:
        raise ValueError("expected date/asset/seed MultiIndex")
    if not isinstance(membership,pd.MultiIndex) or list(membership.names)!=["date","asset"]:
        raise ValueError("expected declared date/asset roster")
    if not membership.is_unique or not membership.is_monotonic_increasing or not len(membership):
        raise ValueError("invalid declared roster")
    if not values.index.is_unique or not values.index.is_monotonic_increasing or not len(seeds) or len(set(seeds))!=len(seeds):
        raise ValueError("duplicate or unordered panel/seed keys")
    if not isinstance(membership.get_level_values("date"),pd.DatetimeIndex) or membership.get_level_values("date").hasnans:
        raise ValueError("roster requires valid calendar dates")
    if membership.get_level_values("asset").hasnans:
        raise ValueError("missing roster asset")
    declared=pd.MultiIndex.from_tuples([(date,asset,seed) for date,asset in membership for seed in sorted(seeds)],
                                      names=["date","asset","seed"])
    if not values.index.equals(declared):
        raise ValueError("missing or unexpected date/asset/seed panel rows")
    if not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("nonfinite loss differential")
    asset_date=values.groupby(level=["date","asset"],sort=True).mean()
    dates=asset_date.groupby(level="date",sort=True).mean()
    counts=asset_date.groupby(level="date",sort=True).size()
    meta={"dates":len(dates),"asset_date_pairs":len(asset_date),"seed_repetitions":len(seeds),"rows":len(values),
          "assets":int(membership.get_level_values("asset").nunique()),
          "min_members_per_date":int(counts.min()),"max_members_per_date":int(counts.max()),
          "equal_date_weight":1/len(dates),"pooled_date_weight_min":float(counts.min()/counts.sum()),
          "pooled_date_weight_max":float(counts.max()/counts.sum())}
    return dates,meta


def estimates(values: pd.Series,membership: pd.MultiIndex,seeds: tuple[int,...],*,bootstrap_seed: int) -> dict:
    """Naive row IID interval versus fixed-length synchronous date bootstrap.

    The row interval is deliberately naive with common shocks and repeat seeds,
    included as a diagnostic; its target is pooled rows, NOT calendar dates.
    """
    dates,metadata=panel_date_means(values,membership,seeds)
    if len(dates)<=max(BLOCK_LENGTHS):
        raise ValueError("too few declared dates for fixed block lengths")
    rows=values.to_numpy(dtype=float)
    pooled=float(rows.mean())
    half=float(t.ppf(1-ALPHA/2,len(rows)-1)*rows.std(ddof=1)/np.sqrt(len(rows)))
    methods={"pooled_iid_t":{"estimate":pooled,"lower":pooled-half,"upper":pooled+half,"target":"pooled_rows"}}
    x=dates.to_numpy(dtype=float)
    for block in BLOCK_LENGTHS:
        rng=np.random.default_rng(np.random.SeedSequence([bootstrap_seed,block]))
        indices=circular_block_index_matrix(len(x),block,BOOT_DRAWS,rng)
        boots=x[indices].mean(axis=1)
        methods[f"equal_date_block_{block}"]={"estimate":float(x.mean()),
            "lower":float(np.quantile(boots,ALPHA/2)),"upper":float(np.quantile(boots,1-ALPHA/2)),
            "target":"equal_calendar_dates"}
    return {"metadata":metadata,"methods":methods,"equal_minus_pooled":float(x.mean()-pooled)}


def truth(membership: str,mu: float) -> dict:
    """Exactly known expected targets with half +.3 and half -.3 difficulty."""
    if membership not in MEMBERSHIPS or mu not in EFFECTS:
        raise ValueError("unknown frozen design cell")
    return {"equal_calendar_dates":mu,"pooled_rows":mu+(.18 if membership=="ragged" else 0.)}


def generate_panel(membership: str,phi: float,mu: float,replicate: int) -> tuple[pd.Series,pd.MultiIndex]:
    """Paired common random draws across member-size, effect and AR sensitivity.

    Common date shock is stationary AR; shared asset-date and seed-date
    innovations make repeated seed and asset rows non-independent. In ragged
    panels, +difficulty dates contribute 32 assets and -difficulty dates 8.
    """
    truth(membership,mu)
    if phi not in AR_VALUES or not 0<=replicate<REPLICATES:
        raise ValueError("unknown frozen design cell")
    rng=np.random.default_rng(np.random.SeedSequence([BASE_SEED,replicate]))
    z=rng.normal(size=N_DATES)
    common=np.empty(N_DATES)
    common[0]=z[0]
    for i in range(1,N_DATES):
        common[i]=phi*common[i-1]+np.sqrt(1-phi*phi)*z[i]
    asset_noise=rng.normal(size=(N_DATES,32,1))
    seed_noise=rng.normal(size=(N_DATES,1,len(SEEDS)))
    residual=rng.normal(size=(N_DATES,32,len(SEEDS)))
    dates=pd.bdate_range("2020-01-01",periods=N_DATES)
    roster=[]
    keys=[]
    vals=[]
    for i,date in enumerate(dates):
        # Alternate blocks of 12 dates: balanced stratum totals, not iid rows.
        high=(i//12)%2==0
        count=20 if membership=="balanced" else 32 if high else 8
        difficulty=.3 if high else -.3
        d=mu+difficulty+.7*common[i]+.35*asset_noise[i]+.2*seed_noise[i]+.1*residual[i]
        for j in range(count):
            asset=f"A{j:02d}"
            roster.append((date,asset))
            for s,seed in enumerate(SEEDS):
                keys.append((date,asset,seed))
                vals.append(d[j,s])
    member_index=pd.MultiIndex.from_tuples(roster,names=["date","asset"])
    panel_index=pd.MultiIndex.from_tuples(keys,names=["date","asset","seed"])
    return pd.Series(vals,index=panel_index,name="loss_difference"),member_index


def _rate(events: list[bool]) -> dict:
    n=len(events)
    k=sum(events)
    interval=monte_carlo_tail_interval(k,n)
    return {"count":k,"replicates":n,"rate":k/n,"mc_ci_low":interval["ci_low"],"mc_ci_high":interval["ci_high"]}


def _mean_interval(values) -> dict:
    x=np.asarray(values,dtype=float)
    center=float(x.mean())
    half=float(t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x)))
    return {"mean":center,"mc_ci_low":center-half,"mc_ci_high":center+half,"replicates":len(x)}


def run_estimand_study() -> dict:
    """Eight fixed cells, 48 panels per cell; no market or registered input."""
    cells=[]
    for membership in MEMBERSHIPS:
        for phi in AR_VALUES:
            for mu in EFFECTS:
                targets=truth(membership,mu)
                stored={m:[] for m in METHODS}
                hashes=[]
                gaps=[]
                meta=None
                for replicate in range(REPLICATES):
                    values,roster=generate_panel(membership,phi,mu,replicate)
                    hashes.append(hashlib.sha256(np.asarray(values,dtype="<f8").tobytes()).hexdigest())
                    result=estimates(values,roster,SEEDS,bootstrap_seed=BASE_SEED+replicate)
                    meta=result["metadata"]
                    gaps.append(result["equal_minus_pooled"])
                    for method in METHODS:
                        stored[method].append(result["methods"][method])
                methods={}
                for method,rows in stored.items():
                    methods[method]={"target":rows[0]["target"],"mean_interval_width":_mean_interval([r["upper"]-r["lower"] for r in rows]),
                       "targets":{k:{"estimation_bias":_mean_interval([r["estimate"]-v for r in rows]),
                                     "coverage":_rate([r["lower"]<=v<=r["upper"] for r in rows])} for k,v in targets.items()}}
                cells.append({"membership":membership,"ar":phi,"mu":mu,"truth":targets,"metadata":meta,
                              "input_sequence_sha256":_digest(hashes),"equal_minus_pooled":_mean_interval(gaps),"methods":methods})
    source=Path(__file__).resolve().parent
    body={"schema":SCHEMA,"scope":"synthetic_ragged_panel_diagnostic_not_market_or_registered_evidence",
          "config":{"dates":N_DATES,"seed_repetitions":list(SEEDS),"replicates":REPLICATES,"base_seed":BASE_SEED,
                    "memberships":list(MEMBERSHIPS),"ar_values":list(AR_VALUES),"effects":list(EFFECTS),
                    "block_lengths":list(BLOCK_LENGTHS),"bootstrap_draws":BOOT_DRAWS,"alpha":ALPHA},
          "source_sha256":_digest({name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                  for name in ("panel_estimands.py","bootstrap.py","robustness.py")}),
          "cells":cells,"note":"Each independent simulated panel is one MC unit; design cells use common random draws. Coverage intervals are per-cell binomial simulation intervals, not simultaneous. IID row intervals deliberately ignore dependence."}
    return {**body,"receipt_sha256":_digest(body)}


def verify_estimand_receipt(receipt: dict) -> bool:
    """Canonical hash plus fixed design cardinality."""
    try:
        if receipt["receipt_sha256"]!=_digest({k:v for k,v in receipt.items() if k!="receipt_sha256"}):
            return False
        expected={(m,a,e) for m in MEMBERSHIPS for a in AR_VALUES for e in EFFECTS}
        actual={(r["membership"],r["ar"],r["mu"]) for r in receipt["cells"]}
        return actual==expected and len(receipt["cells"])==len(expected) and all(set(r["methods"])==set(METHODS) for r in receipt["cells"])
    except (KeyError,TypeError,ValueError):
        return False
