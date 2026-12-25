"""Read-only aggregate crypto admission audit; does not synthesize eligibility from historical bars."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quantai.data.audit import membership_check, schema_check  # noqa: E402
from quantai.data.crypto_admission import load_crypto_admission  # noqa: E402
from quantai.data.loaders import read_table  # noqa: E402
from quantai.data.manifest import load_manifest, verify_manifest  # noqa: E402


def audit(data_dir: Path) -> dict:
    try:
        admitted = load_crypto_admission(data_dir)
    except (ValueError, FileNotFoundError, KeyError, TypeError) as exc:
        # Legacy observational panel may still be a valid historical artifact, but cannot
        # certify selection policy. No reranking from its survivors-only candidate subset.
        names = ["real_cm_crypto_panel", "real_cm_crypto_membership"]
        problems = verify_manifest(load_manifest(data_dir / "manifest.yaml"), data_dir, names=names)
        old = {"verified": not problems, "issues": problems}
        if not problems:
            path = data_dir / "raw/real_cm"
            panel = read_table(path / "crypto_panel.parquet")
            members = read_table(path / "crypto_membership.parquet")
            old.update({"panel_rows": len(panel), "membership_rows": len(members),
                        "schema_passed": schema_check(panel)["passed"], "membership_passed": membership_check(members, panel)["passed"]})
        return {"status": "blocked", "reason": str(exc), "legacy_observational_artifact": old,
                "planned_membership_reconstructed": False}
    return {"status": "admitted", "coverage": admitted["coverage"],
            "missing_intervals": {str(k): int(v) for k, v in admitted["gaps"]["status"].value_counts().sort_index().items()},
            "metadata_sha256": admitted["metadata_sha256"],
            "selection_source_replayed": admitted["selection_source_replayed"],
            "publication_latency_verified": admitted["publication_latency_verified"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", required=True, type=Path)
    args = parser.parse_args()
    result = audit(args.data_dir)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0 if result["status"] == "admitted" else 2


if __name__ == "__main__":
    raise SystemExit(main())
