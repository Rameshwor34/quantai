"""Offline SEC companyconcept and submissions accession admission: generated/private only."""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from quantai.paper.journal import _checked_local_path, read_bounded  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.sec_fundamentals_admission import generated_fixture, receipt_bytes  # noqa: E402


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-dir",required=True,type=Path)
    p.add_argument("--make-generated-fixture",action="store_true")
    p.add_argument("--manifest-sha256")
    p.add_argument("--receipt",type=Path)
    p.add_argument("--verify-sha256")
    a=p.parse_args()
    try:
        if a.make_generated_fixture:
            if a.manifest_sha256 or a.receipt or a.verify_sha256:
                raise ValueError("fixture creation only")
            _checked_local_path(a.source_dir,exists=False)
            a.source_dir.mkdir()
            files=generated_fixture()
            for k,v in files.items():
                write_receipt(a.source_dir/k,v)
            print(hashlib.sha256(files["manifest.json"]).hexdigest())
            return 0
        if not a.manifest_sha256 or not a.receipt:
            raise ValueError("manifest pin and receipt required")
        raw=receipt_bytes(a.source_dir,a.manifest_sha256)
        digest=hashlib.sha256(raw).hexdigest()
        if a.verify_sha256 is None:
            write_receipt(a.receipt,raw)
        elif digest!=a.verify_sha256 or read_bounded(a.receipt,2_000_000)!=raw:
            raise ValueError("receipt mismatch")
        print(digest)
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
