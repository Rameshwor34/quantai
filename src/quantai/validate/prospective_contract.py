"""Prospective-style synthetic test protocol, not an actual prospective trial.

Synthetic test labels are generated only when an explicit forecast lock has
been verified. This demonstrates phase separation in a local fixture; a
process owner can inspect code/seeds, so it is not an adversarial secure vault.
No registered holdout or real labels are read.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

SCHEMA = "synthetic_prospective_contract_v1"
HORIZON = 2
EMBARGO = 2
N_ISSUES = 240
PHASES = {"train":(0,80),"tune":(84,112),"calibrate":(116,144),"test":(148,200),"holdout":(204,240)}
ALPHAS = (0.0,1.0,10.0)
SEEDS = (11,29,43,71)
COEFFICIENTS = {"null":0.0,"planted":0.8}
COVERAGE = 0.9
PHASE_ORDER = ("plan_frozen","train_opened","tune_opened","calibration_opened",
               "forecast_locked","test_opened","evaluation_complete")


def canonical(obj) -> bytes:
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")


def digest(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def schedule() -> list[dict]:
    dates=pd.date_range("2020-01-01T12:00:00Z",periods=N_ISSUES+HORIZON,freq="D")
    return [{"position":i,"issue":dates[i].isoformat(),"target":dates[i+HORIZON].isoformat(),"phase":phase}
            for phase,(start,stop) in PHASES.items() for i in range(start,stop)]


def freeze_plan(seed: int, scenario: str) -> dict:
    if seed not in SEEDS or scenario not in COEFFICIENTS:
        raise ValueError("unknown preregistered seed/scenario")
    rows=schedule()
    for left,right in zip(PHASES.values(),list(PHASES.values())[1:],strict=False):
        if left[1]-1+HORIZON+EMBARGO>=right[0]:
            raise ValueError("phase embargo/label boundary violated")
    body={"schema":SCHEMA,"scope":"synthetic_fixture_only_not_prospective_validation",
          "seed":seed,"scenario":scenario,"true_coefficient":COEFFICIENTS[scenario],
          "horizon_days":HORIZON,"embargo_days":EMBARGO,"phase_bounds":{k:list(v) for k,v in PHASES.items()},
          "model_family":{"ridge_alpha_grid":list(ALPHAS),"baseline":"training_mean","selection":"minimum_tune_mse_then_grid_order"},
          "calibration_nominal_coverage":COVERAGE,"schedule":rows,
          "holdout_policy":"never_open"}
    return {**body,"plan_sha256":digest(body)}


def phase_rows(plan: dict, phase: str) -> list[dict]:
    return [r for r in plan["schedule"] if r["phase"]==phase]


def _predictors(seed: int) -> np.ndarray:
    rng=np.random.default_rng(seed)
    noise=rng.normal(size=N_ISSUES)
    x=np.empty(N_ISSUES)
    x[0]=noise[0]
    for i in range(1,N_ISSUES):
        x[i]=.5*x[i-1]+noise[i]
    return x


def _label(seed: int, scenario: str, position: int, x: float) -> float:
    # Counter-based generation: future y is not materialized in a training array.
    rng=np.random.default_rng(np.random.SeedSequence([seed,position,2027]))
    return float(COEFFICIENTS[scenario]*x + rng.normal(0,.65))


@dataclass
class PhaseLedger:
    records: list[dict]

    @classmethod
    def start(cls, plan: dict):
        obj=cls([])
        obj.append("plan_frozen",plan["plan_sha256"])
        return obj

    def append(self, phase: str, payload_sha256: str) -> None:
        i=len(self.records)
        if i>=len(PHASE_ORDER) or phase!=PHASE_ORDER[i]:
            raise ValueError("invalid phase transition")
        prev=self.records[-1]["hash"] if self.records else "0"*64
        body={"seq":i,"phase":phase,"payload_sha256":payload_sha256,"previous":prev}
        self.records.append({**body,"hash":digest(body)})


class SyntheticLabelVault:
    """Local fixture API with explicit phase permissions and deferred label creation."""
    def __init__(self, plan: dict, ledger: PhaseLedger):
        self.plan=plan
        self.ledger=ledger
        self.predictors=_predictors(plan["seed"])
        self.opens=[]
        self.lock_digest=None

    def _generate(self, phase: str) -> list[dict]:
        return [{**r,"label":_label(self.plan["seed"],self.plan["scenario"],r["position"],self.predictors[r["position"]])}
                for r in phase_rows(self.plan,phase)]

    def open_development(self, phase: str) -> list[dict]:
        expected={"train":"train_opened","tune":"tune_opened","calibrate":"calibration_opened"}
        if phase not in expected or len(self.ledger.records)>=len(PHASE_ORDER) or PHASE_ORDER[len(self.ledger.records)]!=expected[phase]:
            raise ValueError("label phase not authorized")
        rows=self._generate(phase)
        self.ledger.append(expected[phase],digest(rows))
        self.opens.append(phase)
        return rows

    def lock_forecasts(self, rows: list[dict]) -> str:
        validate_forecasts(self.plan,rows)
        locked=digest(rows)
        self.ledger.append("forecast_locked",locked)
        self.lock_digest=locked
        return locked

    def open_test(self, rows: list[dict], expected_forecast_sha256: str) -> list[dict]:
        if self.lock_digest is None or self.ledger.records[-1]["phase"]!="forecast_locked":
            raise ValueError("test labels forbidden before forecast lock")
        validate_forecasts(self.plan,rows)
        if digest(rows)!=self.lock_digest or expected_forecast_sha256!=self.lock_digest:
            raise ValueError("locked forecast digest mismatch")
        labels=self._generate("test")
        self.ledger.append("test_opened",digest(labels))
        self.opens.append("test")
        return labels


def validate_forecasts(plan: dict, rows: list[dict]) -> None:
    expected=phase_rows(plan,"test")
    if len(rows)!=len(expected):
        raise ValueError("missing or extra forecast issues")
    for row,want in zip(rows,expected,strict=True):
        if any(row.get(k)!=v for k,v in want.items()):
            raise ValueError("forecast issue/target schedule mismatch")
        issue,target=pd.Timestamp(row["issue"]),pd.Timestamp(row["target"])
        if issue+pd.Timedelta(days=plan["horizon_days"])!=target:
            raise ValueError("forecast target horizon mismatch")
        values=[row.get(k) for k in ("model","baseline","lower","upper","baseline_lower","baseline_upper")]
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in values):
            raise ValueError("missing/nonfinite prediction")
        if not row["lower"]<=row["model"]<=row["upper"] or not row["baseline_lower"]<=row["baseline"]<=row["baseline_upper"]:
            raise ValueError("invalid forecast interval")


def _xy(rows: list[dict], predictor: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    x=np.asarray([predictor[r["position"]] for r in rows])
    y=np.asarray([r["label"] for r in rows])
    return np.column_stack([np.ones(len(x)),x]),y


def _fit(x: np.ndarray,y: np.ndarray,alpha: float) -> np.ndarray:
    # Penalize slope only, intercept remains unpenalized.
    reg=np.diag([0.,alpha])
    return np.linalg.solve(x.T@x+reg,x.T@y)


def _radius(errors: np.ndarray) -> float:
    rank=min(len(errors),math.ceil((len(errors)+1)*COVERAGE))
    return float(np.sort(np.abs(errors))[rank-1])


def evaluate_locked(rows: list[dict], labels: list[dict]) -> dict:
    """Paired baseline and interval score on the exact same issue calendar."""
    if len(rows)!=len(labels) or not rows:
        raise ValueError("missing test label rows")
    keys=("position","issue","target","phase")
    if any(any(a[k]!=b[k] for k in keys) for a,b in zip(rows,labels,strict=True)):
        raise ValueError("test labels do not align to locked prediction issues")
    y=np.asarray([r["label"] for r in labels],dtype=float)
    if not np.isfinite(y).all():
        raise ValueError("invalid test labels")
    result={}
    for model,low,high in (("model","lower","upper"),("baseline","baseline_lower","baseline_upper")):
        pred=np.asarray([r[model] for r in rows])
        lo,hi=np.asarray([r[low] for r in rows]),np.asarray([r[high] for r in rows])
        result[model]={"mse":float(np.mean((pred-y)**2)),"mae":float(np.mean(abs(pred-y))),
                       "coverage":float(np.mean((lo<=y)&(y<=hi))),"interval_width":float(np.mean(hi-lo))}
    result["paired_mse_gain"]=result["baseline"]["mse"]-result["model"]["mse"]
    result["test_observations"]=len(y)
    return result


def run_fixture(seed: int, scenario: str) -> dict:
    plan=freeze_plan(seed,scenario)
    chain=PhaseLedger.start(plan)
    vault=SyntheticLabelVault(plan,chain)
    train=vault.open_development("train")
    tune=vault.open_development("tune")
    x,y=_xy(train,vault.predictors)
    tx,ty=_xy(tune,vault.predictors)
    fits=[_fit(x,y,a) for a in ALPHAS]
    tune_mses=[float(np.mean((tx@b-ty)**2)) for b in fits]
    best=int(np.argmin(tune_mses))
    coeff=fits[best]
    baseline=float(y.mean())
    calibration=vault.open_development("calibrate")
    cx,cy=_xy(calibration,vault.predictors)
    radius,base_radius=_radius(cx@coeff-cy),_radius(baseline-cy)
    predictions=[]
    for row in phase_rows(plan,"test"):
        pred=float(np.array([1.,vault.predictors[row["position"]]])@coeff)
        predictions.append({**row,"model":pred,"baseline":baseline,
                            "lower":pred-radius,"upper":pred+radius,
                            "baseline_lower":baseline-base_radius,"baseline_upper":baseline+base_radius})
    locked=vault.lock_forecasts(predictions)
    labels=vault.open_test(predictions,locked)
    result=evaluate_locked(predictions,labels)
    chain.append("evaluation_complete",digest(result))
    body={"plan":plan,"phase_chain":chain.records,"label_open_order":vault.opens,
          "development_labels":{"train":train,"tune":tune,"calibrate":calibration},
          "selection":{"alpha":ALPHAS[best],"tune_mses":tune_mses,"coefficient":coeff.tolist(),
                       "baseline":baseline,"radius":radius,"baseline_radius":base_radius},
          "locked_predictions":predictions,"forecast_sha256":locked,"test_labels":labels,
          "metrics":result,"holdout_opened":False}
    return {**body,"receipt_sha256":digest(body)}


def verify_fixture(receipt: dict, *, expected_forecast_sha256: str | None=None) -> dict:
    """Independent exact phase, forecast and synthetic-byte replay verification."""
    body={k:v for k,v in receipt.items() if k!="receipt_sha256"}
    if receipt.get("receipt_sha256")!=digest(body) or receipt.get("holdout_opened") is not False:
        raise ValueError("fixture receipt mismatch")
    plan=receipt["plan"]
    if plan!=freeze_plan(plan["seed"],plan["scenario"]):
        raise ValueError("frozen plan mismatch")
    if receipt["label_open_order"]!=["train","tune","calibrate","test"]:
        raise ValueError("invalid label access order")
    validate_forecasts(plan,receipt["locked_predictions"])
    forecast_hash=digest(receipt["locked_predictions"])
    if forecast_hash!=receipt["forecast_sha256"] or (expected_forecast_sha256 is not None and forecast_hash!=expected_forecast_sha256):
        raise ValueError("forecast pin mismatch")
    labels=receipt["test_labels"]
    result=evaluate_locked(receipt["locked_predictions"],labels)
    if result!=receipt["metrics"]:
        raise ValueError("metric mismatch")
    dev=receipt["development_labels"]
    payloads=[plan["plan_sha256"],digest(dev["train"]),digest(dev["tune"]),digest(dev["calibrate"]),
              forecast_hash,digest(labels),digest(result)]
    chain=PhaseLedger([])
    for phase,payload in zip(PHASE_ORDER,payloads,strict=True):
        chain.append(phase,payload)
    if chain.records!=receipt["phase_chain"]:
        raise ValueError("phase chain mismatch")
    # Replay the fixed fixture from scratch, including source-generated labels,
    # selected hyperparameter, calibration and test forecasts, not just hashes.
    if receipt!=run_fixture(plan["seed"],plan["scenario"]):
        raise ValueError("independent synthetic replay mismatch")
    return {"valid":True,"receipt_sha256":receipt["receipt_sha256"],"forecast_sha256":forecast_hash,"holdout_opened":False}


def run_family() -> dict:
    fixtures=[run_fixture(seed,scenario) for scenario in COEFFICIENTS for seed in SEEDS]
    for receipt in fixtures:
        verify_fixture(receipt,expected_forecast_sha256=receipt["forecast_sha256"])
    summary=[]
    for scenario in COEFFICIENTS:
        rows=[r for r in fixtures if r["plan"]["scenario"]==scenario]
        summary.append({"scenario":scenario,"seeds":len(rows),
                        "mean_paired_mse_gain":float(np.mean([r["metrics"]["paired_mse_gain"] for r in rows])),
                        "mean_model_coverage":float(np.mean([r["metrics"]["model"]["coverage"] for r in rows])),
                        "positive_gain_count":sum(r["metrics"]["paired_mse_gain"]>0 for r in rows)})
    body={"schema":SCHEMA,"evidence":"synthetic_only_not_prospective_or_market_validation",
          "fixtures":[{"seed":r["plan"]["seed"],"scenario":r["plan"]["scenario"],
                       "forecast_sha256":r["forecast_sha256"],"receipt_sha256":r["receipt_sha256"],"metrics":r["metrics"]} for r in fixtures],
          "summary":summary,"holdout_opened":False}
    return {**body,"family_sha256":digest(body)}
