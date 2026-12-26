"""Create or verify a private, aggregate-only local evidence dossier."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.research.local_evidence_dossier import (  # noqa: E402
    verify_dossier,
    write_dossier,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("create", help="compose aggregate receipts locally")
    verify = commands.add_parser("verify", help="recompose with independent receipt and manifest pins")
    for cmd in (create, verify):
        cmd.add_argument("--manifest", type=Path, required=True)
        cmd.add_argument("--expected-manifest-sha256", required=True)
        cmd.add_argument("--policy", type=Path, required=True)
    create.add_argument("--out", type=Path, required=True, help="fresh local JSON sibling; no overwrite")
    verify.add_argument("--receipt", type=Path, required=True)
    verify.add_argument("--expected-receipt-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "create":
            raw = write_dossier(args.out, args.manifest, args.expected_manifest_sha256, args.policy)
            result = {
                "dossier_sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "commercial_release_cleared": False,
            }
        else:
            result = verify_dossier(
                args.receipt, args.expected_receipt_sha256, args.manifest,
                args.expected_manifest_sha256, args.policy,
            )
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except (ValueError, OSError, OverflowError, RecursionError, TypeError, KeyError):
        # Do not echo file paths, filenames, input metadata, or raw JSON.
        print('{"error":"local_dossier_rejected"}', file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
