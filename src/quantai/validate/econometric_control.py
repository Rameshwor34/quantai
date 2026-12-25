"""Controlled synthetic econometric ground-truth audit, not registered evidence.

Predict next-bar simple returns from bounded causal AR(1) features. A null
coefficient and planted coefficient are fixed before simulation; a noncausal
canary explicitly includes the true next-bar label and must never be deployed.
No real prices, model selection, p-value calibration or investment claims.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.costs import CostModel
from quantai.backtest.engine import run_backtest
from quantai.validate.purge import PurgedWalkForward

SEEDS = (11, 29, 43, 71, 101, 131, 173, 211)
SCENARIOS = {"null": 0.0, "planted": 0.012}
N_BARS = 512
HOLDOUT_START = 384
HORIZON = 1
AR = 0.7
NOISE_BOUND = 0.02
SLEEVE = 0.5
LINEAR_COST_BPS = (0, 5, 25)
FALSE_SKILL_THRESHOLD = 0.01


def _digest(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def generate_control(seed: int, scenario: str) -> pd.DataFrame:
    """Generate x_t = phi*x_(t-1)+(1-phi)*U and r_(t+1)=beta*x_t+epsilon."""
    if seed not in SEEDS or scenario not in SCENARIOS:
        raise ValueError("only preselected seeds and scenarios are allowed")
    rng = np.random.default_rng(seed)
    innovations = rng.uniform(-1.0, 1.0, N_BARS)
    x = np.empty(N_BARS)
    x[0] = innovations[0]
    for t in range(1, N_BARS):
        x[t] = AR*x[t-1] + (1-AR)*innovations[t]
    eps = rng.uniform(-NOISE_BOUND, NOISE_BOUND, N_BARS-1)
    y = SCENARIOS[scenario]*x[:-1]+eps
    return pd.DataFrame({
        "feature": x, "return": np.r_[0.0, y],
        "label": np.r_[y, np.nan], "innovation": np.r_[eps, np.nan],
    }, index=pd.bdate_range("2020-01-01", periods=N_BARS))


def control_folds() -> tuple[list, np.ndarray, np.ndarray]:
    """Predeclared development PWF and untrained heldout interval.

    Preserve one full label-horizon gap between train-label endpoint and first
    heldout decision; the last bar has no next-bar label.
    """
    dev = PurgedWalkForward(n_folds=3, embargo_frac=0.01, label_horizon=HORIZON,
                            min_train_frac=0.5).split(HOLDOUT_START-HORIZON)
    train = np.arange(HOLDOUT_START-HORIZON)
    test = np.arange(HOLDOUT_START, N_BARS-HORIZON)
    return dev, train, test


def fit_control(frame: pd.DataFrame, train: np.ndarray, test: np.ndarray, *, canary: bool = False) -> dict:
    """Fixed least-squares fit, train-only intercept and coefficient.

    In canary mode the second regressor is the true future target, included
    exclusively to witness optimistic leakage. The honest model uses only x_t.
    """
    if len(train) == 0 or len(test) == 0 or train.max()+HORIZON >= test.min():
        raise ValueError("training label reaches the evaluation interval")
    if test.max()+HORIZON >= len(frame):
        raise ValueError("evaluation label beyond available observations")
    label = frame.label.to_numpy()
    feature = frame.feature.to_numpy()
    x = np.column_stack([np.ones(len(frame)), feature, label]) if canary else np.column_stack([np.ones(len(frame)), feature])
    beta = np.linalg.lstsq(x[train], label[train], rcond=None)[0]
    predictions = x[test] @ beta
    baseline = float(label[train].mean())
    y = label[test]
    mse = float(np.mean((predictions-y)**2))
    baseline_mse = float(np.mean((baseline-y)**2))
    return {
        "prediction": predictions, "coefficient": float(beta[1]), "intercept": float(beta[0]),
        "canary_label_coefficient": float(beta[2]) if canary else None,
        "mse": mse, "mae": float(np.mean(abs(predictions-y))),
        "baseline_mse": baseline_mse, "relative_mse_skill": float(1-mse/baseline_mse),
        "direction_accuracy": float(np.mean(np.sign(predictions)==np.sign(y))),
        "train_label_end": int(train.max()+HORIZON), "test_start": int(test.min()),
        "test_label_end": int(test.max()+HORIZON), "test_observations": len(test),
    }


def _cost_grid(frame: pd.DataFrame, test: np.ndarray, predictions: np.ndarray) -> list[dict]:
    """Same preselected signed sleeve and next-bar execution under fixed linear costs.

    Return sample is heldout execution bars, including last label endpoint.
    Canary cannot be interpreted as executable, even in this synthetic setting.
    """
    w = pd.DataFrame(np.nan, index=frame.index, columns=["synthetic"])
    w.iloc[test, 0] = SLEEVE*np.sign(predictions)
    r = frame[["return"]].rename(columns={"return": "synthetic"})
    output = []
    for bps in LINEAR_COST_BPS:
        cost = CostModel(fee_bps=float(bps), half_spread_bps=0, impact_kappa=0)
        result = run_backtest(w, r, cost, eval_start=frame.index[test[0]+HORIZON], missing_returns="raise_held")
        selected = result.net_returns.iloc[test+HORIZON]
        gross = result.gross_returns.iloc[test+HORIZON]
        fees = result.costs.iloc[test+HORIZON]
        output.append({
            "linear_cost_bps": bps, "bars": len(selected), "gross_compounded": float((1+gross).prod()-1),
            "net_compounded": float((1+selected).prod()-1), "mean_gross": float(gross.mean()),
            "mean_net": float(selected.mean()), "cost_sum": float(fees.sum()),
            "turnover_sum": float(result.turnover.iloc[test+HORIZON].sum()),
            "linear_cost_identity_error": float((gross-selected-fees).abs().max()),
        })
    return output


def run_econometric_control() -> dict:
    """All fixed seeds/scenarios and both audit arms, no tuning or dropped failures."""
    dev, train, test = control_folds()
    runs = []
    for scenario, beta in SCENARIOS.items():
        for seed in SEEDS:
            frame = generate_control(seed, scenario)
            panel_bytes = np.asarray(frame[["feature", "return"]], dtype="<f8").tobytes()
            panel_digest = hashlib.sha256(panel_bytes).hexdigest()
            for canary in (False, True):
                folds = []
                for fold in dev:
                    record = fit_control(frame, fold.train, fold.test, canary=canary)
                    folds.append({k:v for k,v in record.items() if k != "prediction"})
                heldout = fit_control(frame, train, test, canary=canary)
                predictions = heldout.pop("prediction")
                runs.append({
                    "scenario": scenario, "seed": seed, "true_coefficient": beta,
                    "panel_sha256": panel_digest, "arm": "noncausal_canary" if canary else "honest",
                    "development_folds": folds, "heldout": heldout,
                    "cost_grid": _cost_grid(frame, test, predictions),
                    "tradable_claim": False,
                })
    aggregate = []
    for scenario in SCENARIOS:
        for arm in ("honest", "noncausal_canary"):
            rows = [r for r in runs if r["scenario"] == scenario and r["arm"] == arm]
            skills = [r["heldout"]["relative_mse_skill"] for r in rows]
            aggregate.append({
                "scenario": scenario, "arm": arm, "seeds": len(rows),
                "mean_heldout_relative_mse_skill": float(np.mean(skills)),
                "skill_min": float(min(skills)), "skill_max": float(max(skills)),
                "mean_estimated_coefficient": float(np.mean([r["heldout"]["coefficient"] for r in rows])),
                "mean_direction_accuracy": float(np.mean([r["heldout"]["direction_accuracy"] for r in rows])),
                "runs_over_1pct_skill": sum(v > FALSE_SKILL_THRESHOLD for v in skills),
                "descriptive_false_skill_fraction": float(np.mean(np.asarray(skills)>FALSE_SKILL_THRESHOLD)) if scenario=="null" else None,
            })
    module = Path(__file__).resolve()
    package = module.parents[1]
    sources = [module, package/"backtest/engine.py", package/"backtest/costs.py",
               package/"backtest/metrics.py", package/"validate/purge.py", package/"config.py"]
    body = {
        "schema": "controlled_econometric_audit_v1",
        "evidence": "synthetic_known_ground_truth_not_registered_or_market_evidence",
        "source_sha256": _digest({str(p.relative_to(package)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}),
        "config": {
            "seeds": list(SEEDS), "coefficients": SCENARIOS, "ar_coefficient": AR,
            "noise_uniform_bound": NOISE_BOUND, "n_bars": N_BARS, "label_horizon": HORIZON,
            "holdout_start_position": HOLDOUT_START, "development_folds": 3,
            "linear_cost_bps": list(LINEAR_COST_BPS), "signed_sleeve": SLEEVE,
            "descriptive_skill_threshold": FALSE_SKILL_THRESHOLD,
            "canary": "uses the unavailable next-return label itself; deliberately invalid",
        },
        "runs": runs, "aggregate": aggregate,
    }
    return {**body, "receipt_sha256": _digest(body)}
