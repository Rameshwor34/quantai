"""Run bounded exploratory synthetic model folds with a local checkpoint."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


PANEL_CHOICES = ("crypto_majors", "equity_sectors", "multi_asset")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True, help="Dedicated local JSON checkpoint")
    parser.add_argument("--max-new-units", type=int, default=12)
    parser.add_argument("--panels", nargs="+", choices=PANEL_CHOICES, default=list(PANEL_CHOICES))
    args = parser.parse_args()
    # Import calculation dependencies only after successful argument admission.
    from quantai.backtest.checkpoint_study import run_checkpoint_study
    from quantai.backtest.execution_study import PANEL_SHA256
    if tuple(PANEL_SHA256) != PANEL_CHOICES:
        raise RuntimeError("checkpoint CLI panel choices differ from engine")
    directory = Path(__file__).resolve().parents[1] / "apps/web/public/data/returns"
    receipt = run_checkpoint_study(directory, args.checkpoint, panels=tuple(args.panels),
                                   max_new_units=args.max_new_units)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
