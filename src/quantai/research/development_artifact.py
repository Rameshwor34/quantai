"""Fresh local materialization of recovered development-only campaign evidence.

No holdout opening, registered campaign summary, publishing or hypothesis gates.
Receipt verifies exact bytes and independent arithmetic/grid/log consistency;
an externally pinned receipt hash is needed against coordinated tampering.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.checkpoint_study import _exclusive
from quantai.backtest.metrics import summarize
from quantai.research import campaign_recovery as recovery
from quantai.validate.trials import TrialLog

SCHEMA = "recovered_development_only_artifact_v1"
BASELINES = {"buy_and_hold","one_over_n","momentum"}
FIELDS = ("net","gross","costs","turnover","bench")
RECEIPT_NAME = "development_receipt.json"
MARKET_PPY = {"equities":252,"crypto":365}


def _bytes(obj: dict) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",",":"),allow_nan=False).encode("utf-8")


def _digest(obj: dict) -> str:
    return hashlib.sha256(_bytes(obj)).hexdigest()


def _write(path: Path, obj: dict) -> None:
    path.write_bytes(_bytes(obj))


def _read(path: Path) -> dict:
    def unique(pairs):
        out = {}
        for k,v in pairs:
            if k in out:
                raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def invalid(value):
        raise ValueError(f"invalid JSON constant {value}")
    return json.loads(path.read_bytes(),object_pairs_hook=unique,parse_constant=invalid)


def _inventory(folder: Path) -> dict:
    out = {}
    for p in sorted(folder.iterdir()):
        if p.name == RECEIPT_NAME:
            continue
        if p.is_symlink() or not p.is_file():
            raise ValueError("unexpected nonregular artifact")
        out[p.name]={"bytes":p.stat().st_size,"sha256":recovery._sha(p)}
    return out


def _trial_key(config: dict) -> str:
    return "|".join(str(config[k]) for k in ("model","universe","splitter","cost_bps","seed"))


def _expected(spec: dict) -> tuple[set,dict]:
    c=spec["config"]
    if (not c["markets"] or not set(c["markets"])<=set(MARKET_PPY) or
        not c["models"] or not set(c["models"])<=BASELINES|{"ridge","lightgbm","lstm"} or
        not c["costs"] or not set(c["costs"])<={0,5,10,20} or
        not c["seeds"] or not set(c["seeds"])<={42,43,44}):
        raise ValueError("invalid development protocol grid")
    if any(len(c[name])!=len(set(c[name])) for name in ("markets","models","costs","seeds")):
        raise ValueError("duplicate protocol configuration")
    expected=set()
    aliases={}
    for market,model,universe,cost,seed in itertools.product(c["markets"],c["models"],("pit","surv"),c["costs"],c["seeds"]):
        pwf=f"{model}|{universe}|pwf|{cost}|{seed}"
        kfold=f"{model}|{universe}|kfold|{cost}|{seed}"
        expected.add((market,pwf))
        if model in BASELINES:
            aliases[f"{market}/{kfold}"]=f"{market}/{pwf}"
        else:
            expected.add((market,kfold))
    return expected,aliases


def _canonical_log(folder: Path, trial_rows: list[dict]) -> tuple[int,str]:
    prev=TrialLog.GENESIS
    lines=[]
    for seq,row in enumerate(sorted(trial_rows,key=lambda r:(r["config"]["market"],_trial_key(r["config"])))):
        config=row["config"]
        body={
            "seq":seq,"ts":None,"run_id":f"development/{config['market']}/{_trial_key(config)}",
            "config":config,"metrics":row["metrics"],"prev_hash":prev,
            "note":"Recovered work unit; execution timestamp not recorded in source checkpoint.",
            "source_unit_sha256":row["unit_sha256"],
        }
        prev=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
        lines.append(_bytes({**body,"hash":prev})+b"\n")
    (folder/"development_trials.jsonl").write_bytes(b"".join(lines))
    return len(lines),prev


def _metric_check(record: dict, columns: dict[str,pd.Series], ppy: int) -> float:
    gross, net, costs, turnover=[columns[k].to_numpy(dtype=float) for k in ("gross","net","costs","turnover")]
    if (costs<0).any() or (turnover<0).any() or not np.allclose(gross-net,costs,rtol=1e-10,atol=1e-12):
        raise ValueError("development accounting identity mismatch")
    metrics=summarize(net,periods_per_year=ppy)
    metrics.update(gross_sharpe=summarize(gross,periods_per_year=ppy)["sharpe"],
                   total_cost=float(costs.sum()),avg_turnover=float(turnover.mean()))
    names=("sharpe","sharpe_per_period","cagr","max_drawdown","cvar_95","gross_sharpe","total_cost","avg_turnover")
    maxerr=0.
    for k in names:
        actual,expected=float(metrics[k]),float(record[k])
        if not np.isfinite([actual,expected]).all() or not np.isclose(actual,expected,rtol=1e-9,atol=1e-11):
            raise ValueError(f"development metric mismatch: {k}")
        maxerr=max(maxerr,abs(actual-expected))
    return maxerr


def verify_development_artifact(folder: Path, *, expected_receipt_sha256: str | None=None) -> dict:
    """Independent readback: no recovery units or current raw files are required."""
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("invalid development directory")
    receipt_path=folder/RECEIPT_NAME
    if receipt_path.is_symlink() or not receipt_path.is_file():
        raise ValueError("missing development receipt")
    sha=recovery._sha(receipt_path)
    if expected_receipt_sha256 is not None and sha!=expected_receipt_sha256:
        raise ValueError("pinned receipt digest mismatch")
    rec=_read(receipt_path)
    if rec["schema"]!=SCHEMA or rec["holdout_opened"] is not False:
        raise ValueError("not a development-only receipt")
    if rec["inventory"]!=_inventory(folder):
        raise ValueError("artifact inventory mismatch")
    spec=_read(folder/"development_identity.json")
    if _digest(spec)!=rec["identity_sha256"] or spec["config"]["holdout_opened"] is not False:
        raise ValueError("artifact identity mismatch")
    expected,aliases=_expected(spec)
    expected_files={"development_identity.json","development_summary.json","development_trials.jsonl","baseline_aliases.json"}
    expected_files|={f"development_{field}_{market}.parquet" for market in spec["config"]["markets"] for field in FIELDS}
    if set(rec["inventory"])!=expected_files:
        raise ValueError("unexpected artifact files (holdout/public outputs are not permitted)")
    if _read(folder/"baseline_aliases.json")!=aliases:
        raise ValueError("baseline alias map mismatch")
    summary=_read(folder/"development_summary.json")
    if summary["holdout_opened"] is not False or summary["actual_trial_count"]!=len(expected) or rec["expected_trials"]!=len(expected):
        raise ValueError("development trial count mismatch")
    if summary["baseline_alias_count"]!=len(aliases) or summary["consolidation_sha256"]!=rec["consolidation_sha256"]:
        raise ValueError("development consolidation metadata mismatch")
    if summary["prior_trials"]!=spec["config"]["prior_trials"] or summary["trial_count_including_prior"]!=len(expected)+summary["prior_trials"]:
        raise ValueError("prior trial metadata mismatch")
    log=TrialLog(folder/"development_trials.jsonl")
    okay,msg=log.verify(expected_head=rec["trial_log_head"],expected_count=len(expected))
    if not okay:
        raise ValueError(msg)
    rows={}
    for row in log.records():
        key=(row["config"]["market"],_trial_key(row["config"]))
        if key in rows:
            raise ValueError("duplicate canonical trial")
        rows[key]=row
    if set(rows)!=expected or list(rows)!=sorted(expected):
        raise ValueError("canonical trial grid/order mismatch")
    arithmetic={}
    for market in spec["config"]["markets"]:
        frames={field:pd.read_parquet(folder/f"development_{field}_{market}.parquet") for field in FIELDS}
        net=frames["net"]
        wanted={k for m,k in expected if m==market}|{k.split("/",1)[1] for k in aliases if k.startswith(market+"/")}
        if set(net.columns)!=wanted or len(net.columns)!=len(wanted):
            raise ValueError("materialized lab grid mismatch")
        if not isinstance(net.index,pd.DatetimeIndex) or not net.index.is_unique or not net.index.is_monotonic_increasing or not len(net):
            raise ValueError("materialized calendar invalid")
        cal=summary["calendars"][market]
        if cal["start"]!=net.index[0].date().isoformat() or cal["end"]!=net.index[-1].date().isoformat() or cal["observations"]!=len(net):
            raise ValueError("development calendar mismatch")
        if pd.Timestamp(cal["end"])>=pd.Timestamp(cal["holdout_start_metadata_only"]):
            raise ValueError("development calendar overlaps holdout")
        for frame in frames.values():
            if not frame.index.equals(net.index) or not frame.columns.equals(net.columns) or not np.isfinite(frame.to_numpy()).all():
                raise ValueError("unaligned/nonfinite materialized panel")
        maxerr=0.
        for m,key in expected:
            if m==market:
                maxerr=max(maxerr,_metric_check(rows[m,key]["metrics"],{field:frame[key] for field,frame in frames.items()},MARKET_PPY[market]))
        for alias,source in aliases.items():
            if alias.startswith(market+"/"):
                a,b=alias.split("/",1)[1],source.split("/",1)[1]
                if not all(np.array_equal(frame[a].to_numpy(),frame[b].to_numpy()) for frame in frames.values()):
                    raise ValueError("baseline alias bytes differ")
        arithmetic[market]={"observations":len(net),"lab_configurations":len(net.columns),"max_metric_error":maxerr}
    return {"schema":SCHEMA,"valid":True,"receipt_sha256":sha,"actual_trial_count":len(expected),
            "trial_log_head":rec["trial_log_head"],"baseline_alias_count":len(aliases),
            "arithmetic":arithmetic,"holdout_opened":False}


def build_development_artifact(raw: Path, checkpoint: Path, destination: Path) -> dict:
    """Validate source and materialize only into a fresh, explicitly named directory."""
    if not destination.name.startswith("development-only-"):
        raise ValueError("destination must be explicitly named development-only-*")
    dest=destination.resolve()
    if dest.is_relative_to(raw.resolve()) or dest.is_relative_to(checkpoint.resolve()):
        raise ValueError("destination may not be inside raw input or checkpoint directory")
    project = Path(__file__).resolve().parents[3]
    if any(dest.is_relative_to((project / child).resolve()) for child in ("data","apps/web/public")):
        raise ValueError("destination may not be inside project data or public assets")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("development destination already exists")
    destination.parent.mkdir(parents=True,exist_ok=True)
    campaign=recovery._campaign()
    manifest=checkpoint/"identity.json"
    with _exclusive(manifest), _exclusive(destination):
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("development destination already exists")
        spec=_read(manifest)
        c=spec["config"]
        current=recovery.identity(raw,markets=tuple(c["markets"]),models=tuple(c["models"]),seeds=tuple(c["seeds"]),
            costs=tuple(c["costs"]),prior_trials=c["prior_trials"],holdout_reopen_note=c["holdout_reopen_note"],campaign=campaign)
        if spec!=current or c["holdout_opened"] is not False:
            raise ValueError("recovered source/input/runtime identity mismatch")
        consolidation=recovery.consolidate(checkpoint,spec,campaign,require_complete=True)
        results=recovery.materialize_results(checkpoint,spec,campaign)
        expected,aliases=_expected(spec)
        stage=Path(tempfile.mkdtemp(prefix=".development-stage-",dir=destination.parent))
        try:
            _write(stage/"development_identity.json",spec)
            _write(stage/"baseline_aliases.json",aliases)
            count,head=_canonical_log(stage,consolidation["trial_rows"])
            calendars={}
            for market,cells in results.items():
                table={}
                for key,result in cells.items():
                    label="|".join(map(str,key))
                    table[label]=result
                for field in FIELDS:
                    frame=pd.DataFrame({k:table[k][field] for k in sorted(table)})
                    frame.to_parquet(stage/f"development_{field}_{market}.parquet",engine="pyarrow",compression="zstd")
                unit=next(u for u in recovery.unit_grid(spec,campaign) if u[0]==market)
                record=recovery._read_unit(checkpoint/("unit-"+recovery._key(unit)+".json"),unit,spec)
                calendars[market]={"start":record["dates"][0],"end":record["dates"][-1],"observations":len(record["dates"]),
                                   "holdout_start_metadata_only":record["holdout_start_metadata_only"]}
            summary={"schema":SCHEMA,"scope":"development only; not prospective validation or full registered campaign",
                "actual_trial_count":count,"prior_trials":c["prior_trials"],"trial_count_including_prior":count+c["prior_trials"],
                "baseline_alias_count":len(aliases),"holdout_opened":False,"calendars":calendars,
                "consolidation_sha256":consolidation["consolidation_sha256"],
                "holdout_reopen_note":c["holdout_reopen_note"]}
            _write(stage/"development_summary.json",summary)
            _write(stage/RECEIPT_NAME,{"schema":SCHEMA,"identity_sha256":_digest(spec),"inventory":_inventory(stage),
                "materializer_sha256":recovery._sha(Path(__file__)),
                "trial_log_head":head,"holdout_opened":False,"expected_trials":len(expected),
                "consolidation_sha256":consolidation["consolidation_sha256"]})
            for path in stage.iterdir():
                with path.open("r+b") as file:
                    file.flush()
                    os.fsync(file.fileno())
            proof=verify_development_artifact(stage)
            # Recheck mutable dependencies before making the complete verified directory visible.
            if recovery._inputs(raw,tuple(c["markets"]),campaign)!=spec["input_files"] or recovery._source(campaign)!=spec["source"]:
                raise ValueError("source/input changed during materialization")
            if destination.exists() or destination.is_symlink():
                raise FileExistsError("development destination already exists")
            os.rename(stage,destination)
            return proof
        finally:
            if stage.exists():
                # The unique stage must still resolve inside the explicitly named
                # destination parent before recursively removing our own files.
                if stage.is_symlink() or stage.resolve().parent != destination.parent.resolve() or not stage.name.startswith(".development-stage-"):
                    raise ValueError("refusing to remove unexpected staging directory")
                shutil.rmtree(stage)
