"""Pydantic request / response models for the QuantAI API."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

FiniteNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]

Universe = Literal["equities", "crypto"]
ModelName = Literal["buy_and_hold", "one_over_n", "momentum", "ridge", "lightgbm", "lstm"]
SplitterName = Literal["pwf", "kfold", "purged_walk_forward", "random_kfold"]
PortfolioMethod = Literal["hrp", "mean_variance", "equal_weight", "min_cvar", "min_variance"]
RigName = Literal["s19j_pro", "s21_pro", "s21_xp"]


class RequestModel(BaseModel):
    # Reject misspelled fields and non-finite numeric JSON at the API boundary.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class RunRequest(RequestModel):
    universe: Universe
    model: ModelName
    splitter: SplitterName = "pwf"
    cost_bps: StrictInt = 5
    seed: StrictInt = 42

    @field_validator("splitter")
    @classmethod
    def _normalise_splitter(cls, v: str) -> str:
        return {"purged_walk_forward": "pwf", "random_kfold": "kfold"}.get(v, v)

    @field_validator("cost_bps")
    @classmethod
    def _check_cost(cls, v: int) -> int:
        if v not in (0, 5, 10, 20):
            raise ValueError("cost_bps must be one of 0, 5, 10, 20 (precomputed demo grid)")
        return v

    @field_validator("seed")
    @classmethod
    def _check_seed(cls, v: int) -> int:
        if v not in (42, 43, 44):
            raise ValueError("seed must be one of 42, 43, 44 (precomputed demo grid)")
        return v


class RunResponse(BaseModel):
    run_id: str


class PortfolioRequest(RequestModel):
    returns_set: Literal["equity_sectors", "crypto_majors", "multi_asset"]
    method: PortfolioMethod = "hrp"
    alpha: FiniteNumber = Field(default=0.95, gt=0.5, lt=1.0)
    bounds: tuple[FiniteNumber, FiniteNumber] = (0.0, 1.0)

    @model_validator(mode="after")
    def _check_bounds(self) -> PortfolioRequest:
        lo, hi = self.bounds
        if lo > hi:
            raise ValueError("bounds lower must be <= upper")
        if lo < -1.0 or hi > 1.0:
            raise ValueError("bounds must lie inside [-1, 1]")
        return self


class MineRequest(RequestModel):
    price: FiniteNumber = Field(default=47_400.0, gt=0, le=1_000_000)
    difficulty: FiniteNumber = Field(default=134.68e12, gt=0, le=1e18)
    tariff: FiniteNumber = Field(default=0.06, ge=0, le=2.0)
    rig: RigName = "s21_pro"
    volatility: FiniteNumber = Field(default=0.55, ge=0.0, le=3.0)
    drift: FiniteNumber = Field(default=0.0, ge=-1.0, le=1.0)
    horizon_months: StrictInt = Field(default=24, ge=1, le=60)
    n_paths: StrictInt = Field(default=2000, ge=100, le=5000)
    halving_month: StrictInt = Field(default=16, ge=1, le=60)
    subsidy: FiniteNumber | None = Field(default=None, ge=0, le=100)
    seed: StrictInt = Field(default=42, ge=0, le=2**31 - 1)


class HealthResponse(BaseModel):
    status: str = "ok"
    runs: int
    trials: int
    data: str = "synthetic"
    disclaimer: str = "Research and education only. Not financial advice. No live trading or mining."
