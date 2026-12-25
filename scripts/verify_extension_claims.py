"""Build and verify the fixed M721-M920 documentary research extension ledger."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.claim_ledger import encode, sha  # noqa: E402
from quantai.research.extension_claim_ledger import PIN, build_registry, verify_registry  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--revision", default=PIN)
    b.add_argument("--out", type=Path, required=True)
    v = sub.add_parser("verify")
    v.add_argument("--file", type=Path, required=True)
    v.add_argument("--expected-sha256", required=True)
    a = p.parse_args()
    if a.cmd == "build":
        data = encode(build_registry(ROOT, a.revision))
        with a.out.open("xb") as f:
            f.write(data)
        result = verify_registry(ROOT, a.out, sha(data))
    else:
        result = verify_registry(ROOT, a.file, a.expected_sha256)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
