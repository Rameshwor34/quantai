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
    model_config = ConfigDict(strict=True, extra="allow")
    status: Literal["ok", "degraded"]
    runs: StrictInt = Field(ge=0)
    trials: StrictInt = Field(ge=0)
    data: Literal["synthetic", "unavailable"]
    disclaimer: str

ReturnsSet = Literal["equity_sectors", "crypto_majors", "multi_asset"]


class DrawdownRequest(RequestModel):
    returns_set: ReturnsSet


class ForecastRequest(DrawdownRequest):
    window: StrictInt = Field(default=120, ge=20, le=366)
    alpha: FiniteNumber = Field(default=0.95, gt=0.5, le=0.995)


class ForecastBootstrapRequest(ForecastRequest):
    block_len: StrictInt = Field(default=10, ge=2, le=120)
    n_boot: StrictInt = Field(default=500, ge=100, le=1000)
    level: FiniteNumber = Field(default=0.95, gt=0.5, le=0.99)
    seed: StrictInt = Field(default=42, ge=0, le=2**31 - 1)


class MineOperatingRequest(RequestModel):
    price: FiniteNumber = Field(default=47_400.0, gt=0, le=1_000_000)
    difficulty: FiniteNumber = Field(default=134.68e12, gt=0, le=1e18)
    tariff: FiniteNumber = Field(default=0.06, ge=0, le=2.0)
    rig: RigName = "s21_pro"
    subsidy: FiniteNumber = Field(default=3.125, ge=0, le=100)
    uptime: FiniteNumber = Field(default=1.0, ge=0, le=1)
    auxiliary_power_fraction: FiniteNumber = Field(default=0.0, ge=0, le=1)
    fixed_cost_usd_day: FiniteNumber = Field(default=0.0, ge=0, le=1000)


class MineVariant(RequestModel):
    price: FiniteNumber | None = Field(default=None, gt=0, le=1_000_000)
    difficulty: FiniteNumber | None = Field(default=None, gt=0, le=1e18)
    tariff: FiniteNumber | None = Field(default=None, ge=0, le=2.0)
    rig: RigName | None = None
    subsidy: FiniteNumber | None = Field(default=None, ge=0, le=100)
    volatility: FiniteNumber | None = Field(default=None, ge=0, le=3.0)
    drift: FiniteNumber | None = Field(default=None, ge=-1.0, le=1.0)
    halving_month: StrictInt | None = Field(default=None, ge=1, le=60)

    @model_validator(mode="after")
    def _check_overrides(self) -> MineVariant:
        values = self.model_dump(exclude_unset=True)
        if not values or any(v is None and k != "subsidy" for k, v in values.items()):
            raise ValueError("scenario needs non-null assumption overrides (subsidy may reset to default)")
        return self


ScenarioName = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")]
MAX_SWEEP_PATH_MONTHS = 1_000_000


class MineSensitivityRequest(RequestModel):
    baseline: MineRequest = Field(default_factory=MineRequest)
    variants: dict[ScenarioName, MineVariant] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def _check_budget(self) -> MineSensitivityRequest:
        if self.baseline.horizon_months * self.baseline.n_paths * (len(self.variants) + 1) > MAX_SWEEP_PATH_MONTHS:
            raise ValueError("scenario sweep exceeds path-month budget")
        return self

class TailComparisonRequest(ForecastBootstrapRequest):
    decay: FiniteNumber = Field(default=0.94, gt=0.5, lt=1)


ShockFraction = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1, le=1)]
AssetName = Annotated[str, Field(min_length=1, max_length=40)]


class CoverageStressRequest(ForecastRequest):
    level: FiniteNumber = Field(default=0.95, gt=0.5, le=0.99)
    notional: FiniteNumber = Field(default=100_000, gt=0, le=10_000_000)
    shocks: dict[ScenarioName, Annotated[dict[AssetName, ShockFraction], Field(min_length=1, max_length=64)]] = Field(min_length=1, max_length=6)


Participation = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1)]


class ExecutionCapacityRequest(DrawdownRequest):
    offset: StrictInt = Field(default=0, ge=0, le=1000)
    observations: StrictInt = Field(default=30, ge=2, le=90)
    initial_cash: FiniteNumber = Field(default=100_000, gt=0, le=10_000_000)
    hypothetical_adv_usd: FiniteNumber = Field(default=100_000, gt=0, le=100_000_000)
    hypothetical_daily_sigma: FiniteNumber = Field(default=0.02, ge=0, le=1)
    fee_bps: FiniteNumber = Field(default=1, ge=0, le=100)
    half_spread_bps: FiniteNumber = Field(default=2, ge=0, le=100)
    impact_kappa: FiniteNumber = Field(default=0.1, ge=0, le=1)
    turnover_limit: FiniteNumber = Field(default=1, ge=0, le=2)
    participation_limits: list[Participation] = Field(default_factory=lambda: [0.01, 0.05, 0.1], min_length=1, max_length=5)

    @field_validator("participation_limits")
    @classmethod
    def unique_limits(cls, values: list[float]) -> list[float]:
        if len(set(values)) != len(values):
            raise ValueError("participation limits must be unique")
        return values


IsoDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class RewardWitnessRequest(RequestModel):
    start: IsoDate
    days: StrictInt = Field(default=90, ge=1, le=365)
    paths: StrictInt = Field(default=128, ge=1, le=512)
    seed: StrictInt = Field(default=42, ge=0, le=2**32 - 1)
    initial_rate: FiniteNumber = Field(default=0.12, ge=0, le=100)
    daily_log_sigma: FiniteNumber = Field(default=0.02, ge=0, le=0.1)


class TariffRequest(RequestModel):
    effective: IsoDate
    usd_kwh: FiniteNumber = Field(ge=0, le=10)


class MaintenanceRequest(RequestModel):
    day: IsoDate
    unavailable_fraction: FiniteNumber = Field(default=1, ge=0, le=1)
    cost_usd: FiniteNumber = Field(default=0, ge=0, le=1e9)


class EconomicScenarioRequest(RequestModel):
    rig: RigName = "s21_pro"
    uptime: FiniteNumber = Field(default=1, ge=0, le=1)
    auxiliary_active_fraction: FiniteNumber = Field(default=0, ge=0, le=4)
    standby_fraction: FiniteNumber = Field(default=0, ge=0, le=1)
    fixed_usd_day: FiniteNumber = Field(default=0, ge=0, le=1e9)
    tariff: list[TariffRequest] = Field(min_length=1, max_length=20)
    maintenance: list[MaintenanceRequest] = Field(default_factory=list, max_length=20)
    daily_hashrate_retention: FiniteNumber = Field(default=1, ge=0.9, le=1)
    daily_efficiency_multiplier: FiniteNumber = Field(default=1, ge=1, le=1.01)
    capex_usd: FiniteNumber = Field(default=0, ge=0, le=1e9)
    opening_cash_usd: FiniteNumber = Field(default=0, ge=0, le=1e9)
    annual_discount_rate: FiniteNumber = Field(default=0, ge=0, le=1)


class MineEconomicRequest(RequestModel):
    witness: RewardWitnessRequest
    scenario: EconomicScenarioRequest


class MinePairedEconomicRequest(RequestModel):
    witness: RewardWitnessRequest
    baseline: EconomicScenarioRequest
    variant: EconomicScenarioRequest
