"""Trading cost model (guide p.2).

cost_t = sum_i |dw_i| * (fee + half_spread_i + kappa * sigma_i * sqrt(|dw_i| * Capital / ADV_i))
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from quantai.config import CostPreset


@dataclass(frozen=True)
class CostModel:
    fee_bps: float = 1.0
    half_spread_bps: float = 2.0
    impact_kappa: float = 0.1
    capital: float = 1_000_000_000.0
    require_impact_inputs: bool = False

    def __post_init__(self) -> None:
        params = (self.fee_bps, self.half_spread_bps, self.impact_kappa, self.capital)
        if not np.isfinite(params).all() or min(params[:3]) < 0 or self.capital <= 0:
            raise ValueError("cost parameters must be finite, nonnegative; capital must be positive")

    @classmethod
    def from_bps(cls, cost_bps: float) -> CostModel:
        """Build from the Backtest Lab `cost_bps` control (fee 30%, half-spread 70%)."""
        if not np.isfinite(cost_bps) or cost_bps < 0:
            raise ValueError("cost_bps must be finite and nonnegative")
        return cls.from_preset(CostPreset.from_bps(cost_bps))

    @classmethod
    def from_preset(cls, preset: CostPreset) -> CostModel:
        return cls(
            fee_bps=preset.fee_bps,
            half_spread_bps=preset.half_spread_bps,
            impact_kappa=preset.impact_kappa,
            capital=preset.capital,
        )

    @classmethod
    def zero(cls) -> CostModel:
        return cls(fee_bps=0.0, half_spread_bps=0.0, impact_kappa=0.0, capital=1_000_000_000.0)

    @property
    def linear_bps(self) -> float:
        return float(self.fee_bps + self.half_spread_bps)

    def to_dict(self) -> dict:
        return {
            "fee_bps": self.fee_bps,
            "half_spread_bps": self.half_spread_bps,
            "impact_kappa": self.impact_kappa,
            "capital": self.capital,
            "require_impact_inputs": self.require_impact_inputs,
        }

    def cost_series(
        self,
        delta_weights: pd.DataFrame,
        sigma: pd.DataFrame | np.ndarray | None = None,
        adv: pd.DataFrame | np.ndarray | None = None,
    ) -> pd.Series:
        """Per-period cost as a fraction of portfolio value.

        ``delta_weights``: (T x N) weight changes. ``sigma``: per-asset return volatility
        (daily, fraction). ``adv``: average daily dollar volume. Both optional; without
        them only the linear fee + half-spread part applies.
        """
        if not delta_weights.index.is_unique or not delta_weights.columns.is_unique:
            raise ValueError("weight changes must have unique labels")
        dw = delta_weights.to_numpy(dtype=float)
        if np.isinf(dw).any():
            raise ValueError("weight changes must not contain infinity")
        adw = np.abs(np.nan_to_num(dw, nan=0.0))
        if self.impact_kappa > 0 and self.require_impact_inputs and (adw > 0).any() and (sigma is None or adv is None):
            raise ValueError("impact inputs required for nonzero trades")
        for label, frame in (("sigma", sigma), ("adv", adv)):
            if isinstance(frame, pd.DataFrame) and (
                not frame.index.equals(delta_weights.index) or not frame.columns.equals(delta_weights.columns)
            ):
                raise ValueError(f"{label} labels must match weight changes")
        lin = max(0.0, self.fee_bps + self.half_spread_bps) / 1e4
        per_row = adw * lin
        if self.impact_kappa > 0 and sigma is not None and adv is not None:
            sig = np.asarray(sigma.to_numpy() if isinstance(sigma, pd.DataFrame) else sigma, dtype=float)
            a = np.asarray(adv.to_numpy() if isinstance(adv, pd.DataFrame) else adv, dtype=float)
            if sig.shape != adw.shape:
                sig = np.broadcast_to(sig, adw.shape)
            if a.shape != adw.shape:
                a = np.broadcast_to(a, adw.shape)
            ok = np.isfinite(sig) & (sig >= 0) & np.isfinite(a) & (a > 0) & (adw > 0)
            if self.require_impact_inputs and ((adw > 0) & ~ok).any():
                raise ValueError("invalid impact inputs for nonzero trades")
            participation = np.zeros_like(adw)
            participation[ok] = adw[ok] * self.capital / a[ok]
            impact = np.zeros_like(adw)
            impact[ok] = self.impact_kappa * np.maximum(sig[ok], 0.0) * np.sqrt(participation[ok])
            per_row = adw * (lin + impact)
        out = per_row.sum(axis=1)
        if not np.isfinite(out).all():
            raise ValueError("non-finite transaction cost")
        return pd.Series(out, index=delta_weights.index, name="cost")

    def cost_for_trade(
        self,
        dw: np.ndarray,
        sigma_row: np.ndarray | None = None,
        adv_row: np.ndarray | None = None,
    ) -> float:
        """Cost of one trade vector dw (1D array of weight changes)."""
        dw = np.asarray(dw, dtype=float)
        if dw.ndim != 1 or np.isinf(dw).any():
            raise ValueError("trade must be a vector without infinity")
        adw = np.abs(np.nan_to_num(dw, nan=0.0))
        if self.impact_kappa > 0 and self.require_impact_inputs and (adw > 0).any() and (sigma_row is None or adv_row is None):
            raise ValueError("impact inputs required for nonzero trades")
        lin = max(0.0, self.fee_bps + self.half_spread_bps) / 1e4
        total = float(adw.sum() * lin)
        if self.impact_kappa > 0 and sigma_row is not None and adv_row is not None:
            sigma_row = np.asarray(sigma_row, dtype=float)
            adv_row = np.asarray(adv_row, dtype=float)
            if sigma_row.shape != adw.shape or adv_row.shape != adw.shape:
                raise ValueError("impact trade vectors must have the same shape")
            ok = np.isfinite(sigma_row) & (sigma_row >= 0) & np.isfinite(adv_row) & (adv_row > 0) & (adw > 0)
            if self.require_impact_inputs and ((adw > 0) & ~ok).any():
                raise ValueError("invalid impact inputs for nonzero trades")
            if ok.any():
                part = adw[ok] * self.capital / adv_row[ok]
                total += float(
                    (adw[ok] * self.impact_kappa * np.maximum(sigma_row[ok], 0.0) * np.sqrt(part)).sum()
                )
        if not np.isfinite(total):
            raise ValueError("non-finite transaction cost")
        return total
