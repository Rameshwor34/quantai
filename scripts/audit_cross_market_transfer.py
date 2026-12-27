"""Fixed source-only cross-market transfer experiment on pinned synthetic panels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.research.cross_market_transfer import audit

ROOT = Path(__file__).resolve().parents[1]
PANELS = ROOT / "apps/web/public/data/returns"


def markdown(result):
    lines = [
        "# Frozen cross-market forecast transfer (synthetic)",
        "",
        result["scope"],
        "",
        "No real-market transfer, trading, or untouched holdout claim. Both domains share the exact same calendar endpoints.",
        "",
        "| Domain transfer | Source issues | Prior target calibration issues | Target evaluation issues |",
        "|---|---:|---:|---:|",
    ]
    for d in result["directions"]:
        lines.append(
            f"| {d['source_domain']} → {d['target_domain']} | {d['source_fit']['issues']} | "
            f"{d['target_calibration']['issues']} | {d['target_evaluation']['issues']} |"
        )
    for d in result["directions"]:
        lines.extend(
            [
                "",
                f"## {d['source_domain']} → {d['target_domain']}",
                "",
                "| Fixed model | RMSE (bp) | MAE (bp) | Bias (bp) | Direction accuracy |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for name, record in d["metrics"].items():
            s = record["same_support"]
            lines.append(
                f"| {name} | {s['rmse_bp']:.3f} | {s['mae_bp']:.3f} | "
                f"{s['signed_forecast_bias_bp']:.3f} | {s['direction_accuracy_including_exact_zero']:.4f} |"
            )
        lines.extend(
            [
                "",
                "Paired mean squared loss difference (bp²; negative means first forecast had lower mean loss):",
            ]
        )
        for k, s in d["paired_comparisons"].items():
            lines.append(
                f"- {k}: {s['mean_issue_paired_squared_loss_difference_bp2']:.6f}; "
                f"{s['issues_a_lower_loss']} issues lower, {s['issues_a_higher_loss']} higher."
            )
        lines.append("\nSource-only model receipt: `" + d["source_only_model"]["model_sha256"] + "`.")
        lines.append("Target adaptation is a prior target residual mean, not pooled retraining.")
    lines.extend(
        [
            "",
            "## Boundaries",
            "",
            *(f"- {v}" for v in result["limitations"]),
            "",
            f"Exact runtime receipt: `{result['receipt_sha256']}`",
            f"Quantized numerical witness: `{result['reproducibility']['portable_numeric_witness_sha256']}`",
        ]
    )
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--equity-panel", type=Path, default=PANELS / "equity_sectors.json")
    p.add_argument("--crypto-panel", type=Path, default=PANELS / "crypto_majors.json")
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    a = p.parse_args(argv)
    try:
        inputs = (a.equity_panel, a.crypto_panel)
        if any(not f.is_file() or f.is_symlink() or f.stat().st_size > 4 * 1024**2 for f in inputs):
            raise ValueError("bounded nonsymlink pinned synthetic panels required")
        r = audit(*(f.read_bytes() for f in inputs))
        print(markdown(r) if a.format == "markdown" else json.dumps(r, indent=2, allow_nan=False))
    except (ValueError, TypeError, ArithmeticError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
