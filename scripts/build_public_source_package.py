"""Build, verify, or smoke-check a deterministic full public-source package."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.public_source_extraction import extract_verified, verify_extracted  # noqa: E402
from quantai.research.public_source_package import (  # noqa: E402
    build_package,
    sha,
    smoke_package,
    verify_package,
)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    b = sub.add_parser("build")
    b.add_argument("--revision", required=True)
    b.add_argument("--out", type=Path, required=True)
    for name in ("verify", "smoke"):
        v = sub.add_parser(name)
        v.add_argument("--file", type=Path, required=True)
        v.add_argument("--expected-sha256", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--file", type=Path, required=True)
    e.add_argument("--expected-sha256", required=True)
    e.add_argument("--directory", type=Path, required=True)
    c = sub.add_parser("verify-extracted")
    c.add_argument("--directory", type=Path, required=True)
    c.add_argument("--expected-inventory-sha256", required=True)
    c.add_argument("--expected-archive-sha256", required=True)
    a = p.parse_args()
    if a.action == "build":
        build_package(ROOT, a.revision, a.out)
        result = verify_package(a.out, sha(a.out.read_bytes()))
    elif a.action == "verify":
        result = verify_package(a.file, a.expected_sha256)
    elif a.action == "smoke":
        result = smoke_package(a.file, a.expected_sha256)
    elif a.action == "extract":
        result = extract_verified(a.file, a.expected_sha256, a.directory)
    else:
        result = verify_extracted(a.directory, expected_inventory_sha256=a.expected_inventory_sha256,
                                  expected_archive_sha256=a.expected_archive_sha256)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
