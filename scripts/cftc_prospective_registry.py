"""Local prospective OI packet and outcome evaluator. No network, no order action."""
from __future__ import annotations

import argparse
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quantai.research.cftc_prospective_registry import (  # noqa: E402
    FIXTURE,
    LIMIT,
    LOCAL,
    evaluate,
    freeze,
    hash_bytes,
    json_object,
    local_bytes,
    utc,
)
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402


def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("register","evaluate"))
    for key in ("spec","prior-source","prior-receipt","packet","output","outcome-source","outcome-receipt"):
        p.add_argument(f"--{key}",type=Path,required=key in {"spec","prior-source","prior-receipt","output"})
    for key in ("spec","prior-receipt","packet","outcome-receipt"):
        p.add_argument(f"--{key}-sha256",required=key in {"spec","prior-receipt"})
    p.add_argument("--fixture-clock")
    p.add_argument("--authorized-local",action="store_true")
    a=p.parse_args()
    try:
        spec=local_bytes(a.spec,4096)
        mode=json_object(spec).get("mode")
        if mode==FIXTURE and a.fixture_clock and not a.authorized_local:
            now=utc(a.fixture_clock)
        elif mode==LOCAL and a.authorized_local and not a.fixture_clock:
            now=datetime.now(UTC)
        else:
            raise ValueError("explicit mode: generated fixture clock or authorized local actual clock")
        prior=local_bytes(a.prior_source,LIMIT)
        receipt=local_bytes(a.prior_receipt,4096)
        if a.action=="register":
            if any(x is not None for x in (a.packet,a.packet_sha256,a.outcome_source,a.outcome_receipt,a.outcome_receipt_sha256)):
                raise ValueError("registration cannot accept outcomes or prior packets")
            output=freeze(spec,a.spec_sha256,prior,receipt,a.prior_receipt_sha256,now)
        else:
            if any(x is None for x in (a.packet,a.packet_sha256,a.outcome_source,a.outcome_receipt,a.outcome_receipt_sha256)):
                raise ValueError("all independent outcome and packet pins required")
            output=evaluate(local_bytes(a.packet,16384),a.packet_sha256,spec,a.spec_sha256,prior,receipt,
                            a.prior_receipt_sha256,local_bytes(a.outcome_source,LIMIT),
                            local_bytes(a.outcome_receipt,4096),a.outcome_receipt_sha256,now)
        write_receipt(a.output,output)
        print(hash_bytes(output))
        return 0
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print(f"blocked: {type(exc).__name__}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
