"""Local-only provider-response attestation validation and official source constraints."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.provider_attestation import PROVIDER_ROUTES, legacy_cache_witness, verify_attestation  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response", type=Path)
    parser.add_argument("--attestation", type=Path)
    parser.add_argument("--legacy-cache", type=Path)
    args = parser.parse_args()
    result = {"provider_routes": PROVIDER_ROUTES, "provider_documentation_checked_on": "2026-12-25", "real_market_evidence_admitted": False}
    if bool(args.response) != bool(args.attestation):
        parser.error("response and attestation must be supplied together")
    try:
        if args.response:
            envelope = json.loads(args.attestation.read_text(encoding="utf-8"))
            rows = verify_attestation(args.response.read_bytes(), envelope)
            result["local_response"] = {"status": "integrity_replayed", "rows": len(rows),
                                        "snapshot_id": envelope["snapshot_id"],
                                        "source_scope": envelope["request"]["source_scope"],
                                        "independent_adjustment_verified": False, "historical_publication_vintage_verified": False}
        if args.legacy_cache:
            result["legacy_cache"] = legacy_cache_witness(args.legacy_cache)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"status": "blocked", "reason": str(exc), "real_market_evidence_admitted": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
