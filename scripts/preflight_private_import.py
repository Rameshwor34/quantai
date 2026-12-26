"""Private bounded neutral source diagnostics; no actual strategy/forecast/valuation/replay."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.research import cross_family_preflight as pre  # noqa: E402
from quantai.research import external_strategy_validation as local  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family",choices=tuple(pre.FAMILIES),required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--metadata",type=Path)
    p.add_argument("--expected-source-sha256")
    p.add_argument("--expected-metadata-sha256")
    p.add_argument("--write-receipt",type=Path)
    p.add_argument("--verify-receipt",type=Path)
    p.add_argument("--expected-receipt-sha256")
    a=p.parse_args()
    try:
        if ((a.verify_receipt is None)!=(a.expected_receipt_sha256 is None)
                or (a.verify_receipt is not None and a.write_receipt is not None)):
            raise ValueError("verification requires distinct pin and no write")
        source=local.read_local(a.source,limit=pre.FAMILIES[a.family][1])
        metadata=local.read_local(a.metadata,limit=pre.MAX_METADATA) if a.metadata is not None else None
        kwargs=dict(expected_family=a.family,metadata=metadata,expected_source_sha256=a.expected_source_sha256,
                    expected_metadata_sha256=a.expected_metadata_sha256)
        if a.verify_receipt is not None:
            result=pre.verify_receipt(local.read_local(a.verify_receipt,limit=256*1024),source,
                                      expected_receipt_sha256=a.expected_receipt_sha256,**kwargs)
            sys.stdout.buffer.write(local.canonical_json(result)+b"\n")
            return 0
        result=pre.inspect_source(source,**kwargs)
        data=local.canonical_json(result)+b"\n"
        if a.write_receipt is not None:
            local.write_receipt(a.write_receipt,data)
        sys.stdout.buffer.write(data)
        return 0 if result["status"]=="preflight_ready_for_designated_native_validation" else 3
    except (ValueError,OSError,TypeError,KeyError):
        print(json.dumps({"status":"blocked","reason":"invalid bounded file operation or receipt pin"}))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
