"""Compare two independently pinned authorized portfolio snapshots locally."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.multicurrency import intake, table_intake  # noqa: E402
from quantai.multicurrency.snapshot_bridge import PinnedSnapshot, bridge, verify_receipt  # noqa: E402
from quantai.research import external_strategy_validation as local  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    names = tuple(table_intake.HEADERS)+("native_json",)
    for side in ("prior","current"):
        p.add_argument("--"+side+"-format", choices=("csv_tables","native_json"), required=True)
        p.add_argument("--"+side+"-config",type=Path,required=True)
        p.add_argument("--"+side+"-expected-config-sha256",required=True)
        for n in names:
            option = n.replace("_","-")
            p.add_argument("--"+side+"-"+option,type=Path)
            p.add_argument("--"+side+"-expected-"+option+"-sha256")
    p.add_argument("--write-receipt",type=Path)
    p.add_argument("--verify-receipt",type=Path)
    p.add_argument("--expected-receipt-sha256")
    args = p.parse_args()
    try:
        if ((args.verify_receipt is None) != (args.expected_receipt_sha256 is None)
                or (args.verify_receipt is not None and args.write_receipt is not None)):
            raise ValueError("verification needs receipt pin and no write")

        def snapshot(side: str) -> PinnedSnapshot:
            def get(key: str):
                return getattr(args, side+"_"+key)
            fmt = get("format")
            allowed = set(table_intake.HEADERS) if fmt == "csv_tables" else {"native_json"}
            if any((get(n) is not None) != (n in allowed)
                   or (get("expected_"+n+"_sha256") is not None) != (n in allowed) for n in names):
                raise ValueError("exact source set and independent pins required")
            sources = {n:local.read_local(get(n),limit=table_intake.MAX_TABLE if fmt=="csv_tables" else intake.MAX_BYTES)
                       for n in allowed}
            return PinnedSnapshot(sources,local.read_local(get("config"),limit=table_intake.MAX_CONFIG),
                                  fmt,{n:get("expected_"+n+"_sha256") for n in allowed},get("expected_config_sha256"))

        prior,current = snapshot("prior"),snapshot("current")
        if args.verify_receipt is not None:
            result = verify_receipt(local.read_local(args.verify_receipt,limit=65536),prior,current,
                                    expected_receipt_sha256=args.expected_receipt_sha256)
            sys.stdout.buffer.write(local.canonical_json(result)+b"\n")
            return 0
        result = bridge(prior,current)
        output = local.canonical_json(result)+b"\n"
        if args.write_receipt is not None:
            local.write_receipt(args.write_receipt,output)
        sys.stdout.buffer.write(output)
        return 0 if result["status"]=="complete_endpoint_bridge" else 3
    except (ValueError, OSError, ArithmeticError, TypeError, KeyError):
        print(json.dumps({"status":"blocked","reason":"invalid snapshot inputs, pins or local operation"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
