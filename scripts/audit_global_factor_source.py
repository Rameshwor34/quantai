"""Audit pinned regional Fama–French downloaded factor files; aggregate JSON only."""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

from quantai.data.global_factor_source import audit_global_factors  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(audit_global_factors(args.source_dir),sort_keys=True,separators=(",",":"),
                         ensure_ascii=True,allow_nan=False))
    except (ValueError,OSError,TypeError,KeyError,zipfile.BadZipFile) as exc:
        print(json.dumps({"status":"blocked","reason":str(exc)},sort_keys=True))
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
