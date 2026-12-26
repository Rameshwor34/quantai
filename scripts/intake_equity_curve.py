"""Convert exact paired local NAV curves to native paired-return validation (no writes by default)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import external_strategy_validation as native  # noqa: E402
from quantai.research.equity_curve_intake import (  # noqa: E402
    MAX_CONFIG_BYTES,
    MAX_SOURCE_BYTES,
    intake,
    receipt_bytes,
    verify_receipt,
    write_normalized,
)


def main()->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--format",choices=("csv","json"),required=True)
    parser.add_argument("--config",type=Path)
    parser.add_argument("--write-normalized",type=Path,help="explicit opt-in: publish private normalized return CSV to a new local path")
    parser.add_argument("--verify-receipt",type=Path)
    parser.add_argument("--expected-receipt-sha256")
    args=parser.parse_args()
    try:
        if (args.verify_receipt is None)!=(args.expected_receipt_sha256 is None)or(args.verify_receipt is not None and args.write_normalized is not None):
            raise ValueError("verification requires independently pinned receipt, cannot write normalized concurrently")
        source=native.read_local(args.source,limit=MAX_SOURCE_BYTES)
        config=native.read_local(args.config,limit=MAX_CONFIG_BYTES)if args.config else None
        if args.verify_receipt is not None:
            receipt=native.read_local(args.verify_receipt,limit=512*1024)
            print(json.dumps(verify_receipt(receipt,source,expected_sha256=args.expected_receipt_sha256,
                                            source_format=args.format,config_blob=config),sort_keys=True,separators=(",",":")))
            return 0
        result=intake(source,source_format=args.format,config_blob=config)
        if args.write_normalized is not None and result.normalized is not None:
            write_normalized(args.write_normalized,result)
        sys.stdout.buffer.write(receipt_bytes(result))
        return 0 if result.normalized is not None else 2
    except (ValueError,OSError,TypeError,KeyError)as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
