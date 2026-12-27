"""Fixed-window and covariance-regime comparison on existing pinned synthetic panels."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quantai.backtest.source_admission import content_sha256
from quantai.portfolio.aggregate_benchmark import PANEL_HASHES, load_pinned_panel
from quantai.portfolio.covariance_sensitivity import DEFAULT_WINDOWS, rolling_covariance_reviews

PROTOCOL = {
    "windows": list(DEFAULT_WINDOWS),
    "first_decision_position": 252,
    "rebalance_every": 30,
    "decision_count": 4,
    "bounds": [0., .4],
    "correlation_blend": .5,
    "volatility_multiplier": 1.25,
    "prior_tail_fraction": .2,
    "eigenfloor_fraction": .01,
    "reference": "longest-window prior-only Ledoit-Wolf minimum-variance target",
    "synthetic_observation_clock": "start label + 12 hours",
    "base_currency": "stipulated common USD model unit; not verified vendor currency",
}


def _native(value):
    if isinstance(value, pd.DataFrame):
        return value.to_dict(orient="index")
    if isinstance(value, pd.Series):
        return value.to_dict()
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"unsupported report type: {type(value).__name__}")


def _summary(records):
    pairs = {}
    matrices = {}
    for row in records:
        for pair in row["window_pairwise"]:
            key = f"{pair['window_a']}/{pair['window_b']}"
            pairs.setdefault(key, []).append(pair["half_l1_target_distance"])
        for name, result in row["regime_and_stress_records"].items():
            entry = matrices.setdefault(name, {"risk_multiples": [], "target_distances": [], "withheld_targets": 0})
            if result["reference_volatility_multiple"] is not None:
                entry["risk_multiples"].append(result["reference_volatility_multiple"])
            if result["diagnostic_target_weights"] is not None:
                entry["target_distances"].append(result["diagnostic_target_change_vs_lw"]["half_l1_target_distance"])
            else:
                entry["withheld_targets"] += 1

    def stats(values):
        return {"n": len(values), "min": float(min(values)), "mean": float(np.mean(values)),
                "max": float(max(values))} if values else {"n": 0, "min": None, "mean": None, "max": None}

    return {
        "window_half_l1": {name: stats(values) for name, values in pairs.items()},
        "matrix_sensitivity": {name: {
            "fixed_reference_volatility_multiple": stats(row["risk_multiples"]),
            "diagnostic_target_half_l1": stats(row["target_distances"]),
            "withheld_targets": row["withheld_targets"],
        } for name, row in matrices.items()},
    }


def synthetic_demo(panel_root: Path) -> dict:
    """Reuse exact existing published synthetic panel bytes, no new performance trial."""
    panels = []
    end = PROTOCOL["first_decision_position"] + (PROTOCOL["decision_count"]-1)*PROTOCOL["rebalance_every"]+1
    for panel_id in PANEL_HASHES:
        frame, source = load_pinned_panel(panel_root, panel_id)
        x = frame.iloc[:end].copy()
        if len(x) != end:
            raise ValueError("pinned synthetic panel lacks complete fixed decision grid")
        x.index = x.index.tz_localize("UTC")
        observed = pd.Series(x.index + pd.Timedelta(hours=12), index=x.index)
        reviews = rolling_covariance_reviews(
            x, return_observed_at=observed, expected_return_labels=x.index, bounds=tuple(PROTOCOL["bounds"]),
            periods_per_year=source["periods_per_year"], base_currency="USD",
            evaluation_start=x.index[PROTOCOL["first_decision_position"]],
            rebalance_every=PROTOCOL["rebalance_every"], windows=tuple(PROTOCOL["windows"]),
            correlation_blend=PROTOCOL["correlation_blend"], volatility_multiplier=PROTOCOL["volatility_multiplier"],
            stress_fraction=PROTOCOL["prior_tail_fraction"], eigenfloor_fraction=PROTOCOL["eigenfloor_fraction"],
        )
        panels.append({"source": source, "decisions": reviews, "descriptive_summary": _summary(reviews)})
    body = {
        "schema": "quantai-prior-covariance-sensitivity-v1",
        "scope": "existing synthetic panel prior-only target and covariance sensitivity; no investment performance, actual trade, regime forecast or winner selection",
        "protocol": PROTOCOL, "panels": panels,
        "limitations": ("Hypothetical observation clocks and base units, overlapping dependent prior windows, "
                        "stress reweights repeat observations and are not new information or event probabilities. "
                        "Half-L1 target differences are not execution turnover or cost."),
    }
    # The canonical report stores only model diagnostics, never return rows.
    wire = json.loads(json.dumps(body, default=_native, allow_nan=False))
    return wire | {"receipt_sha256": content_sha256(wire)}


def render_markdown(report):
    lines = ["# Prior covariance and estimation-window sensitivity", "", report["scope"], "",
             report["limitations"], "", f"Canonical report SHA-256: `{report['receipt_sha256']}`", ""]
    for panel in report["panels"]:
        lines.extend([f"## {panel['source']['panel_id']}",
                      f"Common decisions: {', '.join(v['decision_at'][:10] for v in panel['decisions'])}", "",
                      "| Window pair | Mean target half-L1 | Maximum target half-L1 |",
                      "|---|---:|---:|"])
        for name, stats in panel["descriptive_summary"]["window_half_l1"].items():
            lines.append(f"| {name} | {stats['mean']*100:.3f}% | {stats['max']*100:.3f}% |")
        lines.extend(["", "| Matrix scenario | Mean fixed reference vol multiple | Max vol multiple | "
                      "Mean scenario target half-L1 | Withheld targets |",
                      "|---|---:|---:|---:|---:|"])
        for name, row in panel["descriptive_summary"]["matrix_sensitivity"].items():
            risk, dist = row["fixed_reference_volatility_multiple"],row["diagnostic_target_half_l1"]
            mean = "undefined" if risk["mean"] is None else f"{risk['mean']:.4f}x"
            maximum = "undefined" if risk["max"] is None else f"{risk['max']:.4f}x"
            distance = "undefined" if dist["mean"] is None else f"{100*dist['mean']:.3f}%"
            lines.append(f"| {name} | {mean} | {maximum} | {distance} | {row['withheld_targets']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-root", type=Path, default=Path("apps/web/public/data/returns"))
    parser.add_argument("--format", choices=("json","markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        result = synthetic_demo(args.panel_root)
        print(render_markdown(result) if args.format == "markdown" else json.dumps(result,indent=2,allow_nan=False))
    except (ValueError, ArithmeticError, TypeError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
