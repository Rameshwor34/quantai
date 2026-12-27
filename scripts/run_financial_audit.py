"""Local, research-only financial replay; no acquisition, broker or network actions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from quantai.backtest import CostModel, run_financial_backtest
from quantai.backtest.currency_returns import translate_total_returns
from quantai.backtest.financial_execution import cash_accrual_returns, run_cash_funded_financial_audit
from quantai.backtest.financial_report import financial_markdown
from quantai.backtest.source_admission import review_source_contract

_REQUIRED = {
    "schema", "data_scope", "dates", "assets", "weights", "returns", "benchmark_returns",
    "benchmark_coverage", "risk_free_returns", "returns_basis", "benchmark_basis", "benchmark_source",
    "benchmark_currency", "risk_free_source", "risk_free_currency", "currency", "sampling", "periods_per_year",
    "initial_valuation_time", "cost_model",
}
_OPTIONAL = {"sigma", "adv", "tail_alpha", "downside_target_return", "regular_periods", "hac_lag", "source_contract", "execution_policy", "eligible", "currency_conversion", "fx_open", "fx_close", "cash_accrual_policy", "cash_annual_bps"}
_COST_REQUIRED = {"fee_bps", "half_spread_bps", "impact_kappa", "capital"}


def audit(payload: dict) -> dict:
    if not isinstance(payload, dict) or not _REQUIRED <= payload.keys() or payload.keys() - _REQUIRED - _OPTIONAL:
        raise ValueError("financial-audit-input-v1 requires the documented fields and no unknown fields")
    if payload["schema"] != "financial-audit-input-v1" or payload["data_scope"] not in {"synthetic", "locally_authorized_research"}:
        raise ValueError("input scope must be synthetic or locally authorized research; rights are not certified here")
    if not isinstance(payload["assets"], list) or not payload["assets"] or not all(isinstance(x, str) and x for x in payload["assets"]):
        raise ValueError("assets must be a nonempty list of string security identifiers")
    if not isinstance(payload["dates"], list) or not all(isinstance(x, str) for x in payload["dates"]):
        raise ValueError("dates must be explicit timestamp strings")
    dates = pd.DatetimeIndex(pd.to_datetime(payload["dates"], errors="raise"))
    assets = payload["assets"]
    if not isinstance(payload["cost_model"], dict) or set(payload["cost_model"]) != _COST_REQUIRED:
        raise ValueError("explicit fee, spread, impact coefficient and capital assumptions required")

    def numeric(value):
        return value is None or (type(value) in {int, float})

    def matrix(name):
        values = payload[name]
        if (not isinstance(values, list) or len(values) != len(dates)
                or not all(isinstance(row, list) and len(row) == len(assets)
                           and all(numeric(value) for value in row) for row in values)):
            raise ValueError(f"{name} must be a date-by-asset numeric array (null for missing)")
        return pd.DataFrame(values, index=dates, columns=assets, dtype=float)

    def series(name):
        values = payload[name]
        if not isinstance(values, list) or len(values) != len(dates) or not all(numeric(value) for value in values):
            raise ValueError(f"{name} must be a date-aligned numeric vector (null for missing)")
        return pd.Series(values, index=dates, dtype=float)

    keys = ("returns_basis", "benchmark_basis", "benchmark_source", "benchmark_currency", "risk_free_source",
            "risk_free_currency", "currency", "sampling", "periods_per_year", "initial_valuation_time")
    source_admission = review_source_contract(payload, Path(__file__).resolve().parents[1] / "reports/commercial_source_policy.json")
    extra = {k: payload[k] for k in ("tail_alpha", "downside_target_return", "regular_periods", "hac_lag") if k in payload}
    kwargs = dict(benchmark_returns=series("benchmark_returns"), benchmark_coverage=series("benchmark_coverage"),
                  risk_free_returns=series("risk_free_returns"), cost_model=CostModel(**payload["cost_model"]),
                  sigma=matrix("sigma") if "sigma" in payload else None, adv=matrix("adv") if "adv" in payload else None,
                  **{k: payload[k] for k in keys}, **extra)
    returns = matrix("returns")
    bridge = None
    fx_fields = {"currency_conversion", "fx_open", "fx_close"}
    if fx_fields & payload.keys():
        if not fx_fields <= payload.keys():
            raise ValueError("currency conversion requires both FX boundary matrices and its metadata")
        meta = payload["currency_conversion"]
        if (type(meta) is not dict or set(meta) != {"asset_currencies", "quote_direction", "cost_currency", "sigma_basis"}
                or meta["quote_direction"] != "base_per_local" or meta["cost_currency"] != payload["currency"]
                or meta["sigma_basis"] != "base_currency_period_return"):
            raise ValueError("explicit base-per-local FX, common-currency costs/ADV and base-return volatility required")
        returns, bridge = translate_total_returns(returns, matrix("fx_open"), matrix("fx_close"),
                                                  asset_currencies=meta["asset_currencies"], base_currency=payload["currency"])
    cash_meta = None
    cash_fields = {"cash_accrual_policy", "cash_annual_bps"}
    if cash_fields & payload.keys():
        if not cash_fields <= payload.keys() or "execution_policy" not in payload:
            raise ValueError("free cash accrual requires a complete cash-funded execution policy and annual quotes")
        cash_meta = payload["cash_accrual_policy"]
        if (type(cash_meta) is not dict or set(cash_meta) != {"currency", "day_count", "quote_basis", "source"}
                or cash_meta["currency"] != payload["currency"]
                or cash_meta["quote_basis"] != "stipulated_free_cash_simple_annual_bp"
                or type(cash_meta["source"]) is not str or not cash_meta["source"].strip()):
            raise ValueError("explicit stipulated free-cash source, day-count and matching currency required")
        kwargs["free_cash_returns"] = cash_accrual_returns(series("cash_annual_bps"), payload["initial_valuation_time"],
                                                           day_count=cash_meta["day_count"], currency=cash_meta["currency"])
    if "execution_policy" in payload:
        limits = payload["execution_policy"]
        flags = payload.get("eligible")
        if type(limits) is not dict or set(limits) != {"participation_limit", "turnover_limit"}:
            raise ValueError("cash-funded execution needs explicit participation and turnover caps")
        if kwargs["sigma"] is None or kwargs["adv"] is None:
            raise ValueError("cash-funded execution needs dated ADV and volatility inputs")
        if (type(flags) is not list or len(flags) != len(dates) or not all(type(row) is list and len(row) == len(assets)
                                                                     and all(type(x) is bool for x in row) for row in flags)):
            raise ValueError("cash-funded execution eligibility needs a complete boolean matrix")
        metrics = run_cash_funded_financial_audit(matrix("weights"), returns,
                                                  eligible=pd.DataFrame(flags, index=dates, columns=assets), **kwargs, **limits)
    else:
        if "eligible" in payload:
            raise ValueError("eligibility matrix requires an explicit cash-funded execution policy")
        metrics = run_financial_backtest(matrix("weights"), returns, **kwargs).metrics
    return {"schema": "financial-audit-report-v1", "data_scope_declared_by_caller": payload["data_scope"],
            "rights_verified": False, "data_lineage_verified": False, "source_admission": source_admission, "metrics": metrics,
            **({"currency_bridge": bridge} if bridge is not None else {}),
            **({"cash_accrual": {**cash_meta, "scope": "hypothetical post-fill free cash, no settlement delay, actual deposit or borrowing evidence",
                                  "benchmark_risk_free_is_separate": True}} if cash_meta is not None else {})}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="local research input JSON; do not commit input or report")
    parser.add_argument("--format", choices=("json","markdown"), default="json", help="private report output format; JSON is the full numerical record")
    args = parser.parse_args(argv)
    # A bounded pilot, not a general data-ingestion service.
    if not args.input.is_file() or args.input.stat().st_size > 20 * 1024**2:
        parser.error("input must be a local file of at most 20 MiB")
    try:
        def reject_constant(value):
            raise ValueError(f"non-JSON numeric constant {value}")

        def unique_object(pairs):
            out = {}
            for key, value in pairs:
                if key in out:
                    raise ValueError(f"duplicate JSON field {key}")
                out[key] = value
            return out

        payload = json.loads(args.input.read_text(encoding="utf-8"), parse_constant=reject_constant,
                             object_pairs_hook=unique_object)
        report = audit(payload)
        print(financial_markdown(report) if args.format=="markdown" else json.dumps(report, allow_nan=False, indent=2))
    except (TypeError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
