"""Local model-only derivative, credit and funding economics example."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.multicurrency.model import sha, strict_json
from quantai.research.credit_swap_economics import credit_report, swap_report
from quantai.research.derivative_economics import aggregate_options, fields, fx_forward_report
from quantai.research.futures_economics import futures_report


def audit(payload):
    fields(
        payload,
        {"schema", "data_scope", "options", "fx_forward", "futures", "credit", "swap"},
        "derivative economics",
    )
    if (
        payload["schema"] != "quantai-derivative-economics-scenario-v1"
        or payload["data_scope"] != "stipulated_model_scenario"
    ):
        raise ValueError("stipulated model scenario v1 required")
    return {
        "schema": "quantai-derivative-economics-report-v1",
        "input_sha256": sha(payload),
        "scope": "offline model scenario only; no trade, real market quote, licensed market data, or investment recommendation",
        "options": aggregate_options(payload["options"]),
        "fx_forward": fx_forward_report(payload["fx_forward"]),
        "futures": futures_report(payload["futures"]),
        "credit": credit_report(payload["credit"]),
        "swap": swap_report(payload["swap"]),
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if (
            not args.input.is_file()
            or args.input.is_symlink()
            or not 0 < args.input.stat().st_size <= 1024**2
        ):
            raise ValueError("bounded ordinary local scenario file required")
        payload = strict_json(args.input.read_bytes())
        print(json.dumps(audit(payload), indent=2, allow_nan=False))
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError) as exc:
        p.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
