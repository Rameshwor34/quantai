"""Recoverable development-only runner for the registered campaign grid.

Uses the registered weighting, splitter and backtest functions, without
invoking its holdout opener, hypothesis gate or publishing artifacts. Unit
checkpoints retain development-only paths, exact identity and cost records.
The survivor universe intentionally uses future membership (bias witness);
holdout price/volume observations are sliced before feature/label construction.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.checkpoint_study import _atomic_write, _exclusive
from quantai.backtest.models import cost_inputs, make_long_frame
from quantai.data.loaders import load_membership, load_price_panel
from quantai.data.pit import PointInTimeUniverse
from quantai.validate.purge import freeze_holdout

SCHEMA = "registered_development_recovery_v2"


def _canonical(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(obj: dict) -> str:
    return hashlib.sha256(_canonical(obj)).hexdigest()


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _campaign():
    path = Path(__file__).resolve().parents[3] / "scripts/run_campaign.py"
    spec = importlib.util.spec_from_file_location("quantai_registered_campaign", path)
    if spec is None or spec.loader is None:
        raise ValueError("registered script import unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _inputs(raw: Path, markets: tuple[str, ...], campaign) -> dict:
    return {f"{market}/{key}": {
        "name": campaign.MARKETS[market][key],
        "sha256": _sha(raw/campaign.MARKETS[market][key]),
    } for market in markets for key in ("panel","membership")}


def _source(campaign) -> dict:
    pkg = Path(__file__).resolve().parents[1]
    script = Path(campaign.__file__)
    paths = [Path(__file__), script]
    for folder in ("backtest", "validate", "data"):
        paths.extend(sorted((pkg/folder).glob("*.py")))
    paths.extend([pkg/"__init__.py",pkg/"config.py",pkg/"chart_contract.py"])
    root = pkg.parents[1]
    return {str(p.relative_to(root)).replace(os.sep,"/"):_sha(p) for p in paths}


def _validate_subset(values, allowed, name):
    if not values or len(values)!=len(set(values)) or not set(values)<=set(allowed):
        raise ValueError(f"invalid {name} subset")
    return tuple(v for v in allowed if v in values)


def identity(raw: Path, *, markets: tuple[str,...], models: tuple[str,...],
             seeds: tuple[int,...], costs: tuple[int,...], prior_trials: int,
             holdout_reopen_note: str, campaign) -> dict:
    markets = _validate_subset(markets,tuple(campaign.MARKETS),"market")
    models = _validate_subset(models,tuple(campaign.MODEL_NAMES),"model")
    seeds = _validate_subset(seeds,tuple(campaign.SEEDS),"seed")
    costs = _validate_subset(costs,tuple(campaign.LAB_COSTS),"cost")
    if type(prior_trials) is not int or prior_trials < 0:
        raise ValueError("prior trial count must be a nonnegative integer")
    if not isinstance(holdout_reopen_note,str):
        raise ValueError("holdout reopen metadata must be explicit text")
    return {
        "schema":SCHEMA,"input_files":_inputs(raw,markets,campaign),
        "source":_source(campaign),
        "runtime":{
            "python":sys.version,"system":platform.system(),"machine":platform.machine(),
            "versions":{p:version(p) for p in ("numpy","pandas","scipy","scikit-learn","lightgbm","torch","polars","pyarrow")},
            "threads":{k:os.environ.get(k) for k in ("QUANTAI_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS")},
        },
        "config":{
            "markets":list(markets),"models":list(models),"seeds":list(seeds),"costs":list(costs),
            "cost_models":{str(c):campaign.cost_models()[c].to_dict() for c in costs},
            "label_horizon":campaign.LABEL_HORIZON,"embargo_frac":campaign.EMBARGO_FRAC,
            "holdout_months":campaign.HOLDOUT_MONTHS,"n_folds":4,"min_train_frac":.5,
            "protocol":"label-safe-development-v2",
            "prior_trials":prior_trials,"holdout_reopen_note":holdout_reopen_note,
            "holdout_opened":False,"future_membership_survivor_is_deliberate_bias":True,
            "subset_fixture": (len(markets)!=len(campaign.MARKETS) or len(models)!=len(campaign.MODEL_NAMES)
                               or len(seeds)!=len(campaign.SEEDS) or len(costs)!=len(campaign.LAB_COSTS)),
        },
    }


def unit_grid(spec: dict, campaign) -> list[tuple]:
    c = spec["config"]
    return [(market, seed, universe, model, split) for market in c["markets"]
            for seed in c["seeds"] for universe in ("pit","surv") for model in c["models"]
            for split in (("pwf",) if model in campaign.BASELINES else ("pwf","kfold"))]


def _key(unit: tuple) -> str:
    return "-".join(map(str,unit))


def prepare_development(raw: Path, market: str, campaign) -> dict:
    """Only development prices and volumes enter feature/label calculations."""
    cfg = campaign.MARKETS[market]
    ppy = cfg["periods_per_year"]
    panel = load_price_panel(raw/cfg["panel"])
    membership = load_membership(raw/cfg["membership"])
    dates = panel["close"].index
    folds, holdout, _ = freeze_holdout(len(dates), n_folds=4,
        embargo_frac=campaign.EMBARGO_FRAC,label_horizon=campaign.LABEL_HORIZON,
        holdout_months=campaign.HOLDOUT_MONTHS, periods_per_year=ppy,min_train_frac=.5)
    n_dev = len(dates)-len(holdout)
    eligible_end = n_dev-campaign.LABEL_HORIZON
    e0 = int(folds[0].test[0])
    index = dates[e0:eligible_end]
    close = panel["close"].iloc[:n_dev].copy()
    volume = panel["volume"].iloc[:n_dev].copy()
    pit = PointInTimeUniverse.from_intervals(membership)
    survivors = pit.survivors_only(dates)
    all_cols = list(close.columns)
    surv_cols = [c for c in all_cols if survivors.is_member(str(c),dates[-1])]
    universes = {}
    for kind, cols, uni in (("pit",all_cols,pit),("surv",surv_cols,None)):
        if not cols:
            raise ValueError("empty registered universe")
        cu,vu = close[cols],volume[cols]
        member = campaign.membership_mask(uni,cu.index,cols)
        returns = cu.pct_change(fill_method=None)
        sigma,adv = cost_inputs(cu,vu)
        universes[kind] = {"cols":cols,"close":cu,"volume":vu,"rets":returns,
            "sigma":sigma,"adv":adv,"long":make_long_frame(cu,vu,horizon=campaign.LABEL_HORIZON,member=member),
            "member":member,"bench":returns.where(member).mean(axis=1,skipna=True)}
    return {"market":market,"ppy":ppy,"n_dev":n_dev,"n_dev_eligible":eligible_end,
            "eval_idx":index,"dev_folds":folds,"universes":universes,
            "holdout_start":dates[n_dev].date().isoformat()}


def _compute(prep: dict, unit: tuple, spec: dict, campaign) -> dict:
    market,seed,universe,model,split = unit
    u = prep["universes"][universe]
    folds = campaign.development_folds(prep,seed)[split] if model not in campaign.BASELINES else None
    index = prep["eval_idx"]
    w = campaign._weights_for(u,model,folds,index,seed)
    costs = campaign.cost_models()
    records = {}
    for cost in spec["config"]["costs"]:
        r = campaign._backtest(u,w,index,costs[cost],prep["ppy"])
        records[str(cost)] = {"metrics":campaign.native(r["metrics"]),
             **{k:r[k].astype(float).tolist() for k in ("net","gross","costs","turnover","bench")},
             **{k:r[k].astype(bool).tolist() for k in ("strategy_chart_support","benchmark_chart_support")}}
    body = {"identity_sha256":_digest(spec),"unit":list(unit),
            "dates":[d.date().isoformat() for d in index],
            "holdout_start_metadata_only":prep["holdout_start"],
            "records":records}
    return {**body,"unit_sha256":_digest(body)}


def _read_unit(path: Path, unit: tuple, spec: dict) -> dict:
    obj = json.loads(path.read_bytes())
    body = {k:v for k,v in obj.items() if k!="unit_sha256"}
    if obj.get("unit_sha256")!=_digest(body) or obj.get("unit")!=list(unit) or obj.get("identity_sha256")!=_digest(spec):
        raise ValueError("work-unit identity or checksum mismatch")
    if set(obj["records"])!={str(c) for c in spec["config"]["costs"]}:
        raise ValueError("work-unit cost grid mismatch")
    dates = pd.DatetimeIndex(obj["dates"])
    if not dates.is_unique or not dates.is_monotonic_increasing or not len(dates) or dates[-1]>=pd.Timestamp(obj["holdout_start_metadata_only"]):
        raise ValueError("work-unit calendar invalid")
    for record in obj["records"].values():
        series = [np.asarray(record[k],dtype=float) for k in ("net","gross","costs","turnover","bench")]
        if any(v.shape!=(len(dates),) or not np.isfinite(v).all() for v in series):
            raise ValueError("work-unit invalid series")
        for key in ("strategy_chart_support","benchmark_chart_support"):
            support = record.get(key)
            if not isinstance(support,list) or len(support)!=len(dates) or any(type(v) is not bool for v in support):
                raise ValueError("work-unit invalid chart support")
        net,gross,cost,turn,_ = series
        if (cost<0).any() or (turn<0).any() or not np.allclose(gross-net,cost,atol=1e-12,rtol=1e-10):
            raise ValueError("work-unit cost identity mismatch")
        if not np.isclose(cost.sum(),record["metrics"]["total_cost"],atol=1e-12,rtol=1e-10):
            raise ValueError("work-unit total cost metric mismatch")
    return obj


def consolidate(directory: Path,spec: dict,campaign,*,require_complete: bool=True) -> dict:
    """Deterministic canonical trial list and full LAB alias grid, no trial-log appends."""
    units = unit_grid(spec,campaign)
    expected = {_key(unit)+".json" for unit in units}
    present = {p.name for p in directory.glob("unit-*.json")}
    expected_files = {"unit-"+name for name in expected}
    if not present<=expected_files:
        raise ValueError("unexpected work-unit file")
    complete = present==expected_files
    if require_complete and not complete:
        raise ValueError("incomplete development grid")
    trial_rows = []
    public = []
    calendars = {}
    hashes = []
    for unit in units:
        path = directory/("unit-"+_key(unit)+".json")
        if not path.exists():
            continue
        obj = _read_unit(path,unit,spec)
        market,seed,universe,model,split = unit
        dates = obj["dates"]
        if market in calendars and calendars[market]!=dates:
            raise ValueError("work-unit calendar mismatch across market")
        calendars[market]=dates
        hashes.append(obj["unit_sha256"])
        for cost_s,record in obj["records"].items():
            cost = int(cost_s)
            config = {"market":market,"seed":seed,"universe":universe,"model":model,"splitter":split,"cost_bps":cost}
            trial_rows.append({"config":config,"metrics":record["metrics"],"unit_sha256":obj["unit_sha256"]})
            public.append({**config,"alias":False})
            if model in campaign.BASELINES:
                public.append({**config,"splitter":"kfold","alias":True})
    body = {"identity_sha256":_digest(spec),"complete":complete,"work_units":len(hashes),
            "expected_work_units":len(units),"unit_hashes":hashes,
            "actual_trial_count":len(trial_rows),"prior_trials":spec["config"]["prior_trials"],
            "trial_count_including_prior":len(trial_rows)+spec["config"]["prior_trials"],
            "trial_rows":trial_rows,"lab_configurations":public,"holdout_opened":False,
            "calendar_counts":{m:len(v) for m,v in calendars.items()}}
    return {**body,"consolidation_sha256":_digest(body)}


def materialize_results(directory: Path,spec: dict,campaign) -> dict:
    """Reconstruct the exact development result objects for the registered consumers.

    In-memory adapter only; no registered log, holdout, hypothesis or public writes.
    Baseline kfold aliases reuse the same record rather than creating a trial.
    """
    consolidate(directory,spec,campaign,require_complete=True)
    out = {market:{} for market in spec["config"]["markets"]}
    for unit in unit_grid(spec,campaign):
        market,seed,universe,model,split = unit
        obj = _read_unit(directory/("unit-"+_key(unit)+".json"),unit,spec)
        index = pd.DatetimeIndex(obj["dates"],name="date")
        for cost,record in obj["records"].items():
            result = {"metrics":record["metrics"],**{
                k:pd.Series(record[k],index=index,dtype=float) for k in ("net","gross","costs","turnover","bench")},
                **{k:pd.Series(record[k],index=index,dtype=bool) for k in ("strategy_chart_support","benchmark_chart_support")}}
            out[market][(model,universe,split,int(cost),seed)] = result
            if model in campaign.BASELINES:
                out[market][(model,universe,"kfold",int(cost),seed)] = result
    return out


def run_recovery(raw: Path,directory: Path,*,markets: tuple[str,...],models: tuple[str,...],
                 seeds: tuple[int,...],costs: tuple[int,...],prior_trials: int,
                 holdout_reopen_note: str,max_new_units: int) -> dict:
    campaign = _campaign()
    if type(max_new_units) is not int or max_new_units<0:
        raise ValueError("max new units must be nonnegative")
    spec = identity(raw,markets=markets,models=models,seeds=seeds,costs=costs,
                    prior_trials=prior_trials,holdout_reopen_note=holdout_reopen_note,campaign=campaign)
    directory.mkdir(parents=True,exist_ok=True)
    manifest = directory/"identity.json"
    with _exclusive(manifest):
        if manifest.exists():
            if json.loads(manifest.read_bytes())!=spec:
                raise ValueError("recovery identity mismatch")
        else:
            if any(directory.glob("unit-*.json")):
                raise ValueError("unidentified work units")
            _atomic_write(manifest,spec)
        consolidate(directory,spec,campaign,require_complete=False)
        pending = [u for u in unit_grid(spec,campaign) if not (directory/("unit-"+_key(u)+".json")).exists()]
        prepared = {}
        for unit in pending[:max_new_units]:
            market = unit[0]
            if market not in prepared:
                prepared[market] = prepare_development(raw,market,campaign)
            record = _compute(prepared[market],unit,spec,campaign)
            if _inputs(raw,tuple(spec["config"]["markets"]),campaign)!=spec["input_files"]:
                raise ValueError("input bytes changed during computation")
            if _source(campaign)!=spec["source"]:
                raise ValueError("source bytes changed during computation")
            _atomic_write(directory/("unit-"+_key(unit)+".json"),record)
        return consolidate(directory,spec,campaign,require_complete=False)
