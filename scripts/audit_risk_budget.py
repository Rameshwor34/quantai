"""Offline, model-only investor risk-budget review (no orders or external calls)."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.source_admission import content_sha256
from quantai.portfolio._inputs import utc_timestamp
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.risk_budget import risk_budget_review

SCHEMA = "quantai-risk-budget-scenario-v1"
DEMO_PROTOCOL = {
    "prior_observations": 120,
    "decision_position": 120,
    "budget": "equal positive risk shares",
    "bounds": [0., .4],
    "observation_clock": "stipulated synthetic label start + 12 hours",
    "base_currency": "stipulated common USD unit, not an authenticated vendor FX basis",
}
_FIELDS = {
    "schema", "data_scope", "assets", "return_labels", "expected_return_labels",
    "return_observed_at", "returns", "decision_at", "budget", "reference_weights",
    "bounds", "periods_per_year", "base_currency",
}


def _finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _timestamp_list(values, label):
    if not isinstance(values, list) or not 3 <= len(values) <= 4096:
        raise ValueError(f"{label} requires 3 to 4096 explicit UTC timestamps")
    return pd.DatetimeIndex([utc_timestamp(v, label) for v in values])


def _fraction_series(values, assets, label):
    if (not isinstance(values, dict) or set(values) != set(assets)
            or any(not _finite_number(v) for v in values.values())):
        raise ValueError(f"{label} requires one explicit numeric fraction per asset")
    return pd.Series(values, dtype=float).reindex(assets)


def _json(value):
    """Serialize the local model report; undefined numeric fields remain null."""
    if isinstance(value, pd.DataFrame):
        return _json(value.to_dict(orient="index"))
    if isinstance(value, pd.Series):
        return _json(value.to_dict())
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, np.generic):
        return _json(value.item())
    if isinstance(value, dict):
        return {str(k): _json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json(v) for v in value]
    if type(value) is float:
        if math.isnan(value):
            return None
        if not math.isfinite(value):
            raise ValueError("nonfinite model report value")
    return value


def audit(payload: dict) -> dict:
    """Local JSON intake. No source authenticity or suitability certification."""
    if not isinstance(payload, dict) or set(payload) != _FIELDS or payload["schema"] != SCHEMA:
        raise ValueError("exact risk-budget scenario fields required")
    if payload["data_scope"] not in {"stipulated_model_scenario", "user_declared_private_returns"}:
        raise ValueError("explicit hypothetical or caller-declared private return scope required")
    assets = payload["assets"]
    if (not isinstance(assets, list) or not 1 <= len(assets) <= 64
            or any(not isinstance(a, str) or not a or a.strip() != a or len(a) > 120 or not a.isprintable() for a in assets)
            or len(set(assets)) != len(assets)):
        raise ValueError("1 to 64 distinct nonblank asset labels required")
    labels = _timestamp_list(payload["return_labels"], "return label")
    expected = _timestamp_list(payload["expected_return_labels"], "expected return label")
    observed = _timestamp_list(payload["return_observed_at"], "return observed")
    values = payload["returns"]
    if (not isinstance(values, dict) or set(values) != set(assets)
            or any(not isinstance(v, list) or len(v) != len(labels)
                   or any(not _finite_number(r) for r in v) for v in values.values())
            or len(observed) != len(labels)):
        raise ValueError("complete numeric simple returns and matching observation receipts required")
    b = _fraction_series(payload["budget"], assets, "target risk budget")
    reference = (None if payload["reference_weights"] is None else
                 _fraction_series(payload["reference_weights"], assets, "reference weights"))
    bounds = payload["bounds"]
    if not isinstance(bounds, list) or len(bounds) != 2 or not all(_finite_number(v) for v in bounds):
        raise ValueError("two explicit numerical box endpoints required")
    review = risk_budget_review(
        pd.DataFrame(values, index=labels, columns=assets), b,
        decision_at=payload["decision_at"], expected_return_labels=expected,
        return_observed_at=pd.Series(observed, index=labels), bounds=tuple(bounds),
        base_currency=payload["base_currency"], periods_per_year=payload["periods_per_year"],
        reference_weights=reference,
    )
    return {
        "schema": "quantai-risk-budget-report-v1",
        "scope": "offline research model; no source authentication, actual mandate, fills or investment advice",
        "data_scope": payload["data_scope"],
        "input_canonical_sha256": content_sha256(payload),
        "review": _json(review),
    }


def synthetic_demo(root: Path) -> dict:
    """One fixed prior window per existing, hash-verified synthetic panel.

    Existing published returns are reused solely for a modeled attribution
    comparison. Clock/base-currency assumptions are fictional; no new
    performance backtest, model selection or untouched evaluation.
    """
    cases = []
    for panel_id in PANEL_HASHES:
        frame, source = load_pinned_panel(root, panel_id)
        x = frame.iloc[:DEMO_PROTOCOL["prior_observations"]].copy()
        x.index = x.index.tz_localize("UTC")
        decision = frame.index[DEMO_PROTOCOL["decision_position"]].tz_localize("UTC")
        labels = [d.isoformat() for d in x.index]
        data = {
            "schema": SCHEMA, "data_scope": "stipulated_model_scenario",
            "assets": list(x.columns), "returns": x.to_dict(orient="list"),
            "return_labels": labels, "expected_return_labels": labels,
            "return_observed_at": [(d + pd.Timedelta(hours=12)).isoformat() for d in x.index],
            "decision_at": decision.isoformat(), "budget": {a: 1./len(x.columns) for a in x.columns},
            "bounds": DEMO_PROTOCOL["bounds"], "base_currency": "USD",
            "periods_per_year": source["periods_per_year"], "reference_weights": None,
        }
        cases.append({"source": source, "report": audit(data)})
    return {
        "schema": "quantai-risk-budget-synthetic-comparison-v1",
        "scope": "existing synthetic panel prior-only model comparison; no portfolio performance or actual mandate",
        "protocol": DEMO_PROTOCOL, "cases": cases,
    }


def _pct(value):
    return "undefined" if value is None else f"{100*value:.4f}%"


def render_markdown(report: dict) -> str:
    """Make the actual risk-budget deviations and feasible alternatives readable."""
    cases = report.get("cases", [{"source": {"panel_id": "local scenario"}, "report": report}])
    lines = ["# Risk-budget model review", "", report["scope"], "",
             "Capital weights and signed model risk shares are different. Deviations are percentage points.",
             "No method is selected by realized performance; unavailable estimates are not zero.", ""]
    for case in cases:
        r = case["report"]["review"]
        lines.extend([f"## {case['source']['panel_id']}",
                      f"Decision: {r['decision_at']}; prior observations: {r['train_observations']}; "
                      f"latest stated receipt: {r['latest_return_observed_at']}",
                      f"Local input SHA-256: `{case['report']['input_canonical_sha256']}`", "",
                      "| Alternative | Box feasible | Model annual vol | Maximum budget deviation | Budget matched |",
                      "|---|---|---:|---:|---|"])
        for name, alternative in r["alternatives"].items():
            if alternative["weights"] is None:
                lines.append(f"| {name} | withheld | undefined | undefined | undefined |")
                continue
            deviation = alternative["max_abs_budget_deviation"]
            deviation_text = "undefined" if deviation is None else f"{100*deviation:.4f} pp"
            matched = alternative["budget_matched"]
            lines.append(f"| {name} | {alternative['feasible_box']} | {_pct(alternative['volatility'])} | "
                         f"{deviation_text} | {'undefined' if matched is None else matched} |")
        for name, alternative in r["alternatives"].items():
            lines.extend(["", f"### {name}"])
            if alternative["weights"] is None:
                lines.append(alternative.get("reason", alternative["status"]))
                continue
            if alternative["method_receipt"] and "status" in alternative["method_receipt"]:
                lines.append(alternative["method_receipt"]["status"])
            lines.extend(["| Asset | Capital | Target risk | Model risk | Deviation | Marginal vol | Component vol |",
                          "|---|---:|---:|---:|---:|---:|---:|"])
            for asset, row in alternative["assets"].items():
                dev = row["budget_deviation_share"]
                dev_text = "undefined" if dev is None else f"{100*dev:+.4f} pp"
                safe_asset = asset.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("\r", " ")
                lines.append(f"| {safe_asset} | {_pct(row['capital_weight'])} | {_pct(row['target_risk_share'])} | "
                             f"{_pct(row['actual_risk_share'])} | {dev_text} | "
                             f"{_pct(row['marginal_volatility'])} | {_pct(row['component_volatility'])} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path)
    source.add_argument("--synthetic-demo", action="store_true")
    parser.add_argument("--panel-root", type=Path, default=Path("apps/web/public/data/returns"))
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)

    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate JSON field")
            value[key] = item
        return value

    def bad(_):
        raise ValueError("nonfinite JSON input")

    try:
        if args.synthetic_demo:
            report = synthetic_demo(args.panel_root)
        else:
            if not args.input.is_file() or args.input.is_symlink() or args.input.stat().st_size > 1024**2:
                raise ValueError("bounded local scenario JSON file required")
            payload = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=unique, parse_constant=bad)
            report = audit(payload)
        print(render_markdown(report) if args.format == "markdown" else json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, OverflowError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
