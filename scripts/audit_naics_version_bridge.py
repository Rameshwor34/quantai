"""Private Census BFS bridge or anonymous classification version review."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from quantai.data.naics_version_bridge import (  # noqa: E402
    bfs_bridge_diagnostics,
    classification_version_comparison,
)
from quantai.multicurrency.model import MAX_INPUT_BYTES, strict_json  # noqa: E402


def read(path, maximum):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded local nonsymlink input required")
    with path.open("rb") as stream:
        return stream.read(maximum + 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--private-bfs", type=Path)
    group.add_argument("--fictional", type=Path)
    p.add_argument("--sha256")
    a = p.parse_args()
    try:
        if a.private_bfs is not None:
            if a.sha256 is None:
                raise ValueError("private native bridge needs an expected SHA-256")
            report = bfs_bridge_diagnostics(read(a.private_bfs, 1_000_000), a.sha256)
        else:
            if a.sha256 is not None:
                raise ValueError("SHA-256 option applies only to native bridge")
            report = classification_version_comparison(strict_json(read(a.fictional, MAX_INPUT_BYTES)))
    except (ValueError, TypeError, OSError) as exc:
        p.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
