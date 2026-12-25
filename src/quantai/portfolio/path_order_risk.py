"""Exact finite return-order drawdown bounds; synthetic diagnostics only.

Reordering already-realized net return observations preserves their marginal
risk and compound terminal wealth but not the historical execution process.
These artificial permutations are not feasible trade histories or market
probabilities, and no policy is recommended or selected from them.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.allocation import allocation_plan, replay_allocation
from quantai.portfolio.forecast import historical_loss_tail
from quantai.validate.inputs import finite_vector

PATH_ORDER_PROTOCOL={
    "bounded_last_observations":240,"lookback":120,"rebalance_every":30,"cost_bps":10.,
    "bounds":[0.,.4],"policies":["equal_weight","inverse_volatility","hrp"],
    "drawdown_thresholds":[.10,.20,.40],"tail_alpha":.95,"block_len":10,
    "block_permutations":4,"seed":42,"rotation_fractions":[1/3,2/3],
}


def _returns(values) -> np.ndarray:
    r=finite_vector(values,"simple return path")
    if not len(r) or (r<-1).any():
        raise ValueError("nonempty finite simple return path >= -100% required")
    return r


def _wealth(r:np.ndarray) -> np.ndarray:
    nav=np.cumprod(np.r_[1.,1.+r])
    if not np.isfinite(nav).all() or (not (r==-1).any() and nav[-1]==0.):
        raise ValueError("wealth arithmetic overflow or underflow")
    return nav


def exact_order_bounds(values) -> dict:
    """Upper bound is attained by all loss factors placed contiguously.

    Any peak-to-trough subpath product contains a subset of loss factors and
    possible nonloss factors >=1. Thus it cannot be below the product of
    every loss factor; sorting nonlosses before losses attains the bound.
    This also handles a -100% loss (depth 1). The lower bound is only a floor:
    at least the largest individual loss and any terminal loss from unit NAV.
    No claim that the floor is attainable for general multisets.
    """
    r=_returns(values)
    nav=_wealth(r)
    upper=float(1.-np.prod(1.+r[r<0]))
    floor=max(0.,float(-r.min()),float(1-nav[-1]))
    return {"exact_maximum_possible_drawdown":upper,"universal_lower_floor":floor,
            "terminal_nav":float(nav[-1]),"n_negative":int((r<0).sum()),
            "lower_floor_attainment_not_claimed":True}


def order_risk_metrics(values,*,thresholds=(.10,.20,.40),alpha:float=.95) -> dict:
    """Path risk from unit initial NAV; first breach measured in observations.

    Underwater counts are closing observations below prior high-water mark.
    Recovery at a closing high-water mark ends the run. No recovery before
    horizon is right-censored, including ruin. Thresholds are drawdown depth,
    not margin triggers, liquidation events, or estimated probabilities.
    """
    r=_returns(values)
    if (not thresholds or list(thresholds)!=sorted(set(thresholds))
            or not np.isfinite(thresholds).all() or any(not 0<t<=1 for t in thresholds)):
        raise ValueError("distinct ordered drawdown threshold fractions in (0,1] required")
    nav=_wealth(r)
    peak=np.maximum.accumulate(nav)
    depth=1.-nav[1:]/peak[1:]
    underwater=depth>0.
    starts=int((underwater & ~np.r_[False,underwater[:-1]]).sum())
    recovered=int((~underwater & np.r_[False,underwater[:-1]]).sum())
    longest=run=0
    for hit in underwater:
        run=run+1 if hit else 0
        longest=max(longest,run)
    breaches=[]
    for threshold in thresholds:
        hit=depth>=threshold
        breaches.append({"threshold":threshold,"first_breach_observation":int(np.argmax(hit))+1 if hit.any() else None,
                         "right_censored_no_breach":not bool(hit.any()),
                         "observations_at_or_beyond_threshold":int(hit.sum())})
    var,es=historical_loss_tail(r,alpha)
    return {"n_observations":len(r),"terminal_nav":float(nav[-1]),"max_drawdown_depth":float(depth.max()),
            "underwater_observations":int(underwater.sum()),"longest_underwater_run":longest,
            "episodes":starts,"recovered_episodes":recovered,"right_censored_underwater_episodes":int(underwater[-1]),
            "ruined":bool(nav[-1]==0.),"threshold_breaches":breaches,
            "signed_one_observation_var":var,"signed_one_observation_es":es}


def order_scenarios(values,*,block_len:int=10,replicates:int=4,seed:int=42,
                    rotation_fractions=(1/3,2/3)) -> dict[str,np.ndarray]:
    """Permute the exact multiset, never resample or fit.

    Whole blocks (including a possible final partial block) are reordered;
    observations within each block keep their original order. Scenarios are
    deterministic sensitivity controls, not sampling from a stochastic law.
    """
    r=_returns(values)
    if (type(block_len) is not int or not 1<=block_len<len(r) or type(replicates) is not int
            or not 1<=replicates<=100 or type(seed) is not int or seed<0
            or len(set(rotation_fractions))!=len(rotation_fractions)
            or not all(np.isfinite(v) and 0<v<1 for v in rotation_fractions)):
        raise ValueError("invalid fixed order scenario protocol")
    out={"observed_order":r.copy(),"reverse":r[::-1].copy()}
    for j,fraction in enumerate(rotation_fractions):
        out[f"rotation_{j+1}"]=np.roll(r,int(np.floor(fraction*len(r))))
    blocks=[r[i:i+block_len] for i in range(0,len(r),block_len)]
    rng=np.random.default_rng(seed)
    for j in range(replicates):
        out[f"whole_block_permutation_{j+1}"]=np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
    out["worst_constructive_order"]=np.r_[r[r>=0],r[r<0]]
    sorted_r=np.sort(r)
    for name,path in out.items():
        if not np.array_equal(np.sort(path),sorted_r):
            raise ArithmeticError(f"order scenario altered return multiset: {name}")
    return out


def evaluate_order_uncertainty(values,*,thresholds=(.10,.20,.40),alpha:float=.95,
                               block_len:int=10,replicates:int=4,seed:int=42,
                               rotation_fractions=(1/3,2/3)) -> dict:
    """Verify theoretical bound and marginal-invariance on every fixed order."""
    r=_returns(values)
    bound=exact_order_bounds(r)
    paths=order_scenarios(r,block_len=block_len,replicates=replicates,seed=seed,
                          rotation_fractions=rotation_fractions)
    rows={}
    base=order_risk_metrics(r,thresholds=thresholds,alpha=alpha)
    for name,path in paths.items():
        m=order_risk_metrics(path,thresholds=thresholds,alpha=alpha)
        if (not np.isclose(m["terminal_nav"],base["terminal_nav"],rtol=1e-10,atol=1e-12)
                or not np.isclose(m["signed_one_observation_es"],base["signed_one_observation_es"],atol=1e-12,rtol=0)
                or not np.isclose(m["signed_one_observation_var"],base["signed_one_observation_var"],atol=1e-12,rtol=0)):
            raise ArithmeticError("permutation changed terminal wealth or one-observation tail statistic")
        if (m["max_drawdown_depth"]>bound["exact_maximum_possible_drawdown"]+1e-10
                or m["max_drawdown_depth"]<bound["universal_lower_floor"]-1e-10):
            raise ArithmeticError("drawdown violates finite-path order bound")
        rows[name]=m
    gap=rows["worst_constructive_order"]["max_drawdown_depth"]-bound["exact_maximum_possible_drawdown"]
    if abs(gap)>1e-10:
        raise ArithmeticError("constructive order did not attain the bound")
    depths=[s["max_drawdown_depth"] for s in rows.values()]
    controls=[s["max_drawdown_depth"] for name,s in rows.items()
              if name not in {"observed_order","worst_constructive_order"}]
    return {"bounds":bound,"scenarios":rows,"constructive_equality_error":gap,
            "observed_to_worst_depth_gap":bound["exact_maximum_possible_drawdown"]-base["max_drawdown_depth"],
            "fixed_control_depth_min":min(controls),"fixed_control_depth_max":max(controls),
            "all_scenario_depth_range":max(depths)-min(depths),
            "observed_depth":base["max_drawdown_depth"],
            "max_terminal_wealth_invariance_error":max(abs(s["terminal_nav"]-base["terminal_nav"]) for s in rows.values())}


def run_path_order_study(panel_root:Path) -> dict:
    """Chronological causal ledger first; then order-only diagnostic on its returns."""
    p=PATH_ORDER_PROTOCOL
    panels=[]
    for panel_id in PANEL_HASHES:
        full,source=load_pinned_panel(panel_root,panel_id)
        x=full.tail(p["bounded_last_observations"])
        policies=[]
        for method in p["policies"]:
            plan=allocation_plan(x,lookback=p["lookback"],rebalance_every=p["rebalance_every"],
                                 method=method,bounds=tuple(p["bounds"]))
            if not (plan.audit.train_end.to_numpy()<plan.targets.index.to_numpy()).all():
                raise ArithmeticError("noncausal allocation training clock")
            ledger=replay_allocation(x,plan,cost_bps=p["cost_bps"])
            if not ledger["evaluation_complete"]:
                raise ArithmeticError("bounded synthetic reference path incomplete")
            path=ledger["path"]
            diag=evaluate_order_uncertainty(path.net_return,thresholds=p["drawdown_thresholds"],
                                            alpha=p["tail_alpha"],block_len=p["block_len"],
                                            replicates=p["block_permutations"],seed=p["seed"],
                                            rotation_fractions=p["rotation_fractions"])
            if not np.isclose(path.nav.iloc[-1],diag["bounds"]["terminal_nav"],rtol=1e-10,atol=1e-12):
                raise ArithmeticError("observed ledger wealth does not match its net returns")
            policies.append({"method":method,"heldout_start":path.index[0].isoformat(),
                             "heldout_end":path.index[-1].isoformat(),"first_training_end":plan.audit.train_end.iloc[0].isoformat(),
                             "scheduled_rebalances":len(plan.targets),"n_heldout":len(path),
                             "cost_bps":p["cost_bps"],"total_friction":float(path.cost.sum()),
                             "order_diagnostics":diag})
        comparisons=[]
        reference=policies[0]["order_diagnostics"]
        for row in policies[1:]:
            d=row["order_diagnostics"]
            comparisons.append({"first":row["method"],"reference":"equal_weight",
                                "observed_depth_difference":d["observed_depth"]-reference["observed_depth"],
                                "worst_order_depth_difference":d["bounds"]["exact_maximum_possible_drawdown"]-reference["bounds"]["exact_maximum_possible_drawdown"],
                                "order_sensitivity_gap_difference":d["observed_to_worst_depth_gap"]-reference["observed_to_worst_depth_gap"]})
        panels.append({"source":source,"policies":policies,"paired_policy_descriptives":comparisons})
    report={"version":"1.0.0","protocol":p,"panels":panels,
            "scope":"pinned synthetic returns, causal illustrative cash-flow replay followed by finite path-order diagnostics; no real trading or investment claim",
            "limitations":"Permuted realized net-return paths are order-only counterfactuals, not rerun trading strategies or attainable market execution. Return multiset and terminal compound wealth are preserved; path-sensitive drawdown, threshold timing and duration are not. Exact maximum over finite return permutations is not a forecast, and controls are fixed scenarios with no probability model or winner selection."}
    wire=json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False)
    return {**report,"receipt_sha256":hashlib.sha256(wire.encode()).hexdigest()}
