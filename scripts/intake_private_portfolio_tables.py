"""Convert authorized neutral local portfolio tables or native JSON to exact native intake."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.multicurrency import intake  # noqa: E402
from quantai.multicurrency.table_intake import (  # noqa: E402
    HEADERS,
    MAX_CONFIG,
    MAX_TABLE,
    adapt,
    receipt_bytes,
    verify_receipt,
)
from quantai.research import external_strategy_validation as local  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--format", choices=("csv_tables", "native_json"), required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--expected-config-sha256", required=True)
    names = tuple(HEADERS)+("native_json",)
    for name in names:
        p.add_argument("--"+name.replace("_", "-"), type=Path)
        p.add_argument("--expected-"+name.replace("_", "-")+"-sha256")
    p.add_argument("--write-normalized", type=Path, help="private source, explicit opt-in, no overwrite")
    p.add_argument("--write-receipt", type=Path)
    p.add_argument("--verify-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        names_needed = set(HEADERS) if a.format == "csv_tables" else {"native_json"}
        if any((getattr(a, name) is not None) != (name in names_needed)
               or (getattr(a, "expected_"+name+"_sha256") is not None) != (name in names_needed) for name in names):
            raise ValueError("explicit exact input/path/pin set required")
        if ((a.verify_receipt is None) != (a.expected_receipt_sha256 is None)
                or (a.verify_receipt is not None and (a.write_normalized is not None or a.write_receipt is not None))
                or (a.write_normalized is not None and a.write_receipt is not None)):
            raise ValueError("choose at most one write or pinned verification")
        sources = {name: local.read_local(getattr(a, name), limit=MAX_TABLE if a.format == "csv_tables" else intake.MAX_BYTES)
                   for name in names_needed}
        pins = {name: getattr(a, "expected_"+name+"_sha256") for name in names_needed}
        config = local.read_local(a.config, limit=MAX_CONFIG)
        kwargs = dict(source_format=a.format, expected_input_sha256=pins, expected_config_sha256=a.expected_config_sha256)
        if a.verify_receipt is not None:
            result = verify_receipt(local.read_local(a.verify_receipt, limit=65536), sources, config,
                                    expected_receipt_sha256=a.expected_receipt_sha256, **kwargs)
            sys.stdout.buffer.write(local.canonical_json(result)+b"\n")
            return 0
        result = adapt(sources, config, **kwargs)
        receipt = receipt_bytes(result)
        if a.write_normalized is not None:
            local.write_receipt(a.write_normalized, result.normalized)
        elif a.write_receipt is not None:
            local.write_receipt(a.write_receipt, receipt)
        sys.stdout.buffer.write(receipt)
        return 0 if result.receipt["status"] == "complete_native_valuation" else 3
    except (OSError, ValueError, ArithmeticError, TypeError, KeyError):
        print(json.dumps({"status": "blocked", "reason": "invalid source, declarations, pins or local file operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
