"""Review pinned private accession-rendered facts and correction exhibits."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.sec_statement_revision_preflight import sec_statement_revision_preflight  # noqa: E402
from quantai.multicurrency.model import MAX_INPUT_BYTES, strict_json  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--expected-input-sha256", required=True)
    a = p.parse_args()
    try:
        f = a.input
        if f.is_symlink() or not f.is_file() or f.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError("bounded local nonsymlink input required")
        with f.open("rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
        if hashlib.sha256(raw).hexdigest() != a.expected_input_sha256:
            raise ValueError("documentary fact digest differs")
        r = sec_statement_revision_preflight(strict_json(raw))
    except (ValueError, TypeError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps(r, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
