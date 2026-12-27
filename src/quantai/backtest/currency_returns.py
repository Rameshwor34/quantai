"""Unhedged local total return to common-currency period return bridge.

Unlike the fixed-basket valuation module, this supplies return inputs to
dynamic-weight replay. No hedge, FX execution, cash accrual or source
availability is implied by arithmetic; receipt admission is separate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantai.backtest.engine import _validate_frame
from quantai.multicurrency.model import code


def translate_total_returns(local: pd.DataFrame, fx_open: pd.DataFrame, fx_close: pd.DataFrame, *,
                            asset_currencies: list[str], base_currency: str) -> tuple[pd.DataFrame, dict]:
    """Translate total returns using base major units per local major unit.

    The same boundary mark must be used for adjacent periods. No fill,
    extrapolation or retrospective clock assertion is made. Missing
    foreign FX propagates as a missing return, which the replay's held
    position admission rejects. The report exposes support, not raw series.
    """
    code(base_currency)
    _validate_frame(local, "local returns")
    if type(asset_currencies) is not list or len(asset_currencies) != len(local.columns):
        raise ValueError("one declared currency per asset required")
    for currency in asset_currencies:
        code(currency)
    for label, frame in (("opening FX", fx_open), ("closing FX", fx_close)):
        if not isinstance(frame, pd.DataFrame) or not frame.index.equals(local.index) or not frame.columns.equals(local.columns):
            raise ValueError(f"{label} must match the exact return calendar and assets")
    r, a, b = (frame.to_numpy(dtype=float) for frame in (local, fx_open, fx_close))
    if ((~np.isnan(r)) & (~np.isfinite(r) | (r < -1))).any():
        raise ValueError("invalid local total return")
    if any(((~np.isnan(x)) & (~np.isfinite(x) | (x <= 0))).any() for x in (a, b)):
        raise ValueError("FX quotes must be strictly positive and finite or missing")
    domestic = np.asarray([c == base_currency for c in asset_currencies])
    if not ((a[:, domestic] == 1).all() and (b[:, domestic] == 1).all()):
        raise ValueError("base currency must use explicit identity FX at both boundaries")
    # A period close is the next open, including the missingness state.
    if not np.array_equal(b[:-1], a[1:], equal_nan=True):
        raise ValueError("adjacent periods must share the same FX boundary quotes")
    # Instruments sharing a currency must use the same convention and quote
    # at each boundary; absent quotes cannot be selectively replaced.
    for currency in set(asset_currencies):
        indices = [i for i, c in enumerate(asset_currencies) if c == currency]
        if any(not np.array_equal(x[:, indices[0]], x[:, i], equal_nan=True)
               for x in (a, b) for i in indices[1:]):
            raise ValueError("inconsistent FX quotes for the same local currency")
    valid = np.isfinite(r) & np.isfinite(a) & np.isfinite(b)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        factor = np.divide(b, a)
        fx = factor - 1
        cross = r * fx
        translated = (1 + r) * factor - 1
        decomposed = r + fx + cross
    if not (np.isfinite(factor[valid]).all() and (factor[valid] > 0).all()
            and np.isfinite(translated[valid]).all() and np.isfinite(decomposed[valid]).all()
            and np.allclose(translated[valid], decomposed[valid], rtol=1e-11, atol=1e-12)):
        raise ValueError("FX return bridge is numerically invalid")
    translated[~valid] = np.nan
    result = pd.DataFrame(translated, index=local.index, columns=local.columns)
    # Local and base performance are comparable only on exactly the same
    # complete horizon for each asset. Do not pool heterogeneous local units
    # into a fictitious portfolio; hedge payoffs require separate evidence.
    def compound(values):
        if (values[:-1] == -1).any():
            return None
        with np.errstate(over="ignore", invalid="ignore"):
            growth = np.prod(1 + values)
        return float(growth - 1) if np.isfinite(growth) else None

    paired = []
    for i, currency in enumerate(asset_currencies):
        complete = bool(valid[:, i].all())
        paired.append({"asset_index": i, "local_currency": currency,
                       "matched_periods": int(valid[:, i].sum()),
                       "local_total_return": compound(r[:, i]) if complete else None,
                       "unhedged_base_total_return": compound(translated[:, i]) if complete else None,
                       "hedge_adjusted_total_return": None})
    fx_missing = np.isnan(a) | np.isnan(b)
    local_missing = np.isnan(r)
    return result, {
        "basis": "unhedged total return, base major units per local major unit",
        "formula": "(1 + local total return) * (close FX / open FX) - 1",
        "decomposition": "local return + FX return + local return times FX return",
        "base_currency": base_currency,
        "expected_cells": int(r.size),
        "translated_cells": int(valid.sum()),
        "missing_fx_only_cells": int((fx_missing & ~local_missing).sum()),
        "missing_local_only_cells": int((local_missing & ~fx_missing).sum()),
        "missing_both_cells": int((local_missing & fx_missing).sum()),
        "foreign_asset_count": int((~domestic).sum()),
        "paired_asset_performance": paired,
        "hedge_adjusted_status": "withheld: no dated actual or explicitly modeled hedge payoff inputs",
        "max_identity_residual": float(np.max(np.abs(translated[valid]-decomposed[valid]))) if valid.any() else None,
        "hedging_included": False,
        "fx_execution_costs_included": False,
        "scope": "Cell-level arithmetic and support, not portfolio FX attribution or verified market clocks.",
    }
