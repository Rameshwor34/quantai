"""Report hypothetical OHLC outcome intervals or caller-declared print ordering."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.backtest.intrabar_outcome_bounds import intrabar_outcome_bounds  # noqa: E402
from quantai.multicurrency.model import MAX_INPUT_BYTES, strict_json  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args()
    try:
        f = args.input
        if f.is_symlink() or not f.is_file() or f.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError("bounded local nonsymlink input required")
        with f.open("rb") as stream:
            result = intrabar_outcome_bounds(strict_json(stream.read(MAX_INPUT_BYTES + 1)))
    except (ValueError, TypeError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
