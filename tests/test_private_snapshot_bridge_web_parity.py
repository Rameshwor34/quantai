"""Generated embedded native endpoint receipts match fresh exact native output."""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
from pathlib import Path

from quantai.multicurrency.snapshot_bridge import PinnedSnapshot, receipt_bytes

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/"tests/fixtures"


def pin(blob):
    return hashlib.sha256(blob).hexdigest()


def snapshot(raw,config):
    return PinnedSnapshot({"native_json":raw},config,"native_json",{"native_json":pin(raw)},pin(config))


def test_browser_snapshot_bridge_embedded_native_receipt_parity():
    result = subprocess.run(["node","tests/extension-web-v48.cjs","--parity"],
                            cwd=ROOT/"apps/web",check=True,capture_output=True,
                            encoding="utf-8",timeout=60)
    cases = json.loads(result.stdout)
    assert set(cases)=={"complete","missing","flow"}
    prior = snapshot((FIX/"private_portfolio_table_native_synthetic.json").read_bytes(),
                     (FIX/"private_portfolio_table_config_synthetic.json").read_bytes())
    raw = (FIX/"private_portfolio_snapshot_current_synthetic.json").read_bytes()
    config = (FIX/"private_portfolio_snapshot_current_config_synthetic.json").read_bytes()
    for name,case in cases.items():
        source=raw
        if name!="complete":
            obj=json.loads(raw)
            if name=="missing":
                obj["positions"][0]["mark"]=None
            else:
                obj["cash"][1]["amount_major"]="21.00"
            source=(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
        expected=receipt_bytes(prior,snapshot(source,config))
        assert base64.b64decode(case["raw"],validate=True)==expected
        native=json.loads(expected)
        review=case["review"]
        assert review["receiptSha"]==pin(expected)
        assert review["bodySha"]==native["body_sha256"]
        assert review["amounts"]==native["attribution"]
        assert review["priorCoverage"]==native["prior"]["coverage"]
        assert review["currentCoverage"]==native["current"]["coverage"]
        assert review["reasons"]==native["withheld_reasons"]
        assert review["complete"]==(native["status"]=="complete_endpoint_bridge")
        assert review["sourceReplayed"] is False
