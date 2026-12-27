"""Private native Treasury quote support, not calibrated market bond returns."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from quantai.data.treasury_macro import RECEIPT_SHA256, load_pinned_sources
from quantai.research.fixed_income import short_treasury_par_grid_support


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir",type=Path,required=True)
    p.add_argument("--local-research-rights-declared",action="store_true")
    a=p.parse_args(argv)
    try:
        if not a.local_research_rights_declared:
            raise ValueError("explicit local research permission required")
        result=short_treasury_par_grid_support(load_pinned_sources(a.source_dir)["nominal"])
        print(json.dumps({**result,"source_receipt_sha256":RECEIPT_SHA256,
                          "rights_independently_verified":False,"public_release_cleared":False},allow_nan=False,indent=2))
    except (ValueError,ArithmeticError,OSError,TypeError,KeyError) as exc:
        p.error(str(exc))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
