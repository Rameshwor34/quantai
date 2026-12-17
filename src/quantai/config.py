"""Project-wide configuration and constants."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("QUANTAI_DATA_DIR", ROOT / "data"))
ARTIFACTS_DIR = Path(os.environ.get("QUANTAI_ARTIFACTS_DIR", ROOT / "artifacts"))
REPORTS_DIR = ROOT / "reports"
PUBLIC_DIR = ARTIFACTS_DIR / "public"
RUNS_DIR = ARTIFACTS_DIR / "runs"
TRIALS_PATH = ARTIFACTS_DIR / "trials.jsonl"
MANIFEST_PATH = DATA_DIR / "manifest.yaml"

DEFAULT_SEED = 42
EMBARGO_FRAC = 0.01  # embargo = about 1% of T
LABEL_HORIZON = 5  # 5-trading-day forward return label (weekly horizon, matches W-FRI rebalance)
HOLDOUT_MONTHS = 18
TRADING_DAYS = 252

DISCLAIMER = (
    "QuantAI · F7 · Research and education only. Not financial advice. "
    "No live trading or mining."
)


@dataclass(frozen=True)
class CostPreset:
    """Linear cost preset used by the Backtest Lab `cost_bps` control."""

    cost_bps: float
    fee_bps: float
    half_spread_bps: float
    impact_kappa: float = 0.1
    capital: float = 1_000_000_000.0

    @classmethod
    def from_bps(cls, cost_bps: float) -> CostPreset:
        """Split the linear cost into a fee (30%) and half-spread (70%)."""
        cost_bps = float(max(0.0, cost_bps))
        return cls(
            cost_bps=cost_bps,
            fee_bps=0.3 * cost_bps,
            half_spread_bps=0.7 * cost_bps,
            impact_kappa=0.1 if cost_bps > 0 else 0.0,
        )


# Default trading cost parameters (fee + half-spread + impact, see guide p.2)
DEFAULT_COST = CostPreset.from_bps(6.0)
