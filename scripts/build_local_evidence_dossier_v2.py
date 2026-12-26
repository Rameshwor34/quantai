"""Create or verify a four-kind aggregate-only local evidence dossier v2."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.local_evidence_dossier_v2 import verify_dossier_v2, write_dossier_v2  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("create")
    verify = commands.add_parser("verify")
    for cmd in (create, verify):
        cmd.add_argument("--manifest", type=Path, required=True)
        cmd.add_argument("--expected-manifest-sha256", required=True)
        cmd.add_argument("--policy", type=Path, required=True)
    create.add_argument("--out", type=Path, required=True)
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--expected-receipt-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "create":
            raw = write_dossier_v2(args.out, args.manifest, args.expected_manifest_sha256, args.policy)
            result = {"dossier_sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                      "commercial_release_cleared": False}
        else:
            result = verify_dossier_v2(args.receipt, args.expected_receipt_sha256, args.manifest,
                                       args.expected_manifest_sha256, args.policy)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, OverflowError, RecursionError, TypeError, KeyError):
        print('{"error":"local_dossier_v2_rejected"}', file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
