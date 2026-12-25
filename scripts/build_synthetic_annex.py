"""Build or verify four fixed synthetic study receipts from exact published Git blobs."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.synthetic_annex import (  # noqa: E402
    MAX_ANNEX,
    PIN,
    build_annex,
    canonical,
    sha,
    verify_annex,
)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("--revision", default=PIN)
    build.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--file", type=Path, required=True)
    verify.add_argument("--expected-sha256", required=True)
    a = p.parse_args()
    if a.action == "build":
        data = canonical(build_annex(ROOT, a.revision)) + b"\n"
        if len(data) > MAX_ANNEX:
            raise ValueError("annex exceeds size bound")
        with a.out.open("xb") as f:
            f.write(data)
        result = verify_annex(ROOT, a.out, sha(data))
    else:
        result = verify_annex(ROOT, a.file, a.expected_sha256)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
