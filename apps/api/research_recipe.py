"""Run the local recipe CLI directly from a QuantAI source checkout."""
from __future__ import annotations

import sys
from pathlib import Path

# Avoid writing pyc files by default and resolve source from this launcher,
# not the current working directory or a potentially conflicting installation.
sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / "apps" / "api"), str(root / "src")]

from quantai_api.recipe_cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
