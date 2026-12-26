"""Run the four exact generated API/SDK demonstrations in-process only."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"apps/api"), str(ROOT/"src")]

from starlette.testclient import TestClient  # noqa: E402

from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper.model import canonical  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read  # noqa: E402
from quantai_api.generated_validation import FIXTURES, create_generated_validation_app  # noqa: E402
from quantai_api.generated_validation_client import MAX_SCHEMA, execute_generated  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixtures", type=Path, default=ROOT/"tests/fixtures")
    p.add_argument("--openapi", type=Path, required=True)
    p.add_argument("--openapi-sha256", required=True)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write-receipt", type=Path)
    mode.add_argument("--verify-receipt", type=Path)
    p.add_argument("--expected-receipt-sha256")
    a = p.parse_args()
    try:
        schema = pinned_read(_checked_local_path(a.openapi, exists=True), a.openapi_sha256, MAX_SCHEMA)
        app = create_generated_validation_app(a.fixtures)
        if canonical(app.openapi()) != schema:
            raise ValueError("reviewed schema differs from local generated app")
        with TestClient(app) as local:
            rows = [asdict(execute_generated(local, a.fixtures, family, a.openapi_sha256)) for family in FIXTURES]
        raw = canonical({"schema": "quantai-generated-validation-api-witness-v1", "rows": rows})+b"\n"
        if bool(a.verify_receipt) != bool(a.expected_receipt_sha256):
            raise ValueError("exact independent witness pin required")
        if a.verify_receipt:
            if pinned_read(_checked_local_path(a.verify_receipt, exists=True), a.expected_receipt_sha256, 65536) != raw:
                raise ValueError("witness differs from exact independent comparison")
            print(json.dumps({"verified": True, "receipt_sha256": digest(raw)}, sort_keys=True))
        else:
            if a.write_receipt:
                write_receipt(_checked_local_path(a.write_receipt, exists=False), raw)
            sys.stdout.buffer.write(raw)
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Generated validation demo refused: verify reviewed fixture and OpenAPI pins.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
