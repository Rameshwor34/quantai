"""Audit pinned BIS-ECB macro/FX source alignment; aggregate output only."""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.data.macro_fx_alignment import audit_macro_fx_alignment  # noqa: E402


def main()->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,required=True)
    args=parser.parse_args()
    try:
        print(json.dumps(audit_macro_fx_alignment(args.source_dir),sort_keys=True,ensure_ascii=True,separators=(",",":"),allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile)as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
