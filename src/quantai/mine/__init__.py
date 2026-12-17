"""MineAI: miner margin simulator (analysis and simulation only, no rig control)."""

from quantai.mine.rigs import RIGS, get_rig, list_rigs
from quantai.mine.simulator import (
    breakeven_tariff,
    halving_scenario,
    miner_margin,
    revenue_per_ths_day,
    simulate_miner,
)

__all__ = [
    "RIGS",
    "breakeven_tariff",
    "get_rig",
    "halving_scenario",
    "list_rigs",
    "miner_margin",
    "revenue_per_ths_day",
    "simulate_miner",
]
