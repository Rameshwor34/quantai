"""Compare two independently pinned exact-source synthetic annex reports."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quantai.research.synthetic_annex import canonical  # noqa: E402
from quantai.research.synthetic_replay_comparison import compare_annexes  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--reference-sha256", required=True)
    p.add_argument("--candidate-sha256", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    result = compare_annexes(ROOT, a.reference, a.candidate,
                             reference_sha256=a.reference_sha256, candidate_sha256=a.candidate_sha256)
    with a.out.open("xb") as f:
        f.write(canonical(result) + b"\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
