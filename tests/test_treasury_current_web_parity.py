"""Native quote-coverage arithmetic and optional original private witness parity."""
import hashlib
import json
import os
import shutil
import subprocess
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from quantai.research import treasury_current_coverage as native

ROOT = Path(__file__).resolve().parents[1]


def test_treasury_browser_native_parity(tmp_path):
    node = shutil.which("node")
    web = Path(os.environ.get("QUANTAI_TREASURY_WEB_CORE", ROOT / "apps/web"))
    if not node or not (web / "node_modules/typescript").exists():
        pytest.skip("Node TypeScript dependencies not installed")
    env = {**os.environ, "NODE_PATH": str(web / "node_modules"), "QUANTAI_TREASURY_WEB_CORE": str(web)}
    script = ROOT / "apps/web/tests/extension-web-v51.cjs"

    def run(*args):
        return json.loads(subprocess.run([node, str(script), *map(str, args)], env=env,
                                         check=True, capture_output=True, text=True).stdout)

    fixture = run("--fixture")
    for y, n in [(2025, 249), (2026, 246)]:
        first = date(y, 1, 2)
        last = date(y, 12, 31) if y == 2025 else date(y, 12, 24)
        axis = [first + timedelta(days=i) for i in range((last-first).days+1)
                if (first+timedelta(days=i)).weekday() < 5]
        if y == 2025:
            prior = [d for d in axis if d < native.START_NEW][:31]
            later = [d for d in axis if d >= native.START_NEW]
            axis = prior + later[:n-32] + [last]
        else:
            axis = axis[:n-1] + [last]
        nominal = {d: dict.fromkeys(native.NOM.values(), Decimal("1")) for d in axis}
        bill = {d: dict.fromkeys(native.BILL.values(), Decimal("2")) for d in axis}
        for d in axis:
            if d < native.START_NEW:
                nominal[d]["1.5 Mo"] = None
                bill[d]["6 WEEKS BANK DISCOUNT"] = None
                bill[d]["6 WEEKS COUPON EQUIVALENT"] = None
        assert native.quote_coverage(nominal, bill) == fixture["coverage"][str(y)]
    fixture.pop("aggregate_sha256")

    def canonical(x):
        return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()

    path = tmp_path / "synthetic.json"
    path.write_bytes(canonical({**fixture, "aggregate_sha256": hashlib.sha256(canonical(fixture)).hexdigest()}) + b"\n")
    projection = run("--file", path)
    assert projection["coverage"]["2025"]["nominal"]["1.5 Mo"] == 31
    assert projection["context"]["2026"]["captureOnly"] == 0
    witness = os.environ.get("QUANTAI_TREASURY_WITNESS")
    if witness:
        raw = Path(witness).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == "1401be79a0ff38cc918aba606b2e7990e7464ef71fa55a69604fa735ecf199a4"
        actual = run("--file", witness)
        expected = json.loads(raw)
        for y in ("2025", "2026"):
            assert actual["coverage"][y]["nominal"] == expected["coverage"][y]["nominal_per_field_missing"]
            assert actual["schema"][y]["bill"]["alternate"] == expected["sources"]["current_xml"][y+"-bill"][
                "schema_coverage"]["alternate_13wk_fields_differ_from_display_field"]
            for k, z in expected["extended_context_coverage"][y]["scenarios"].items():
                assert actual["context"][y]["scenarios"][k]["extended"] == z["extended_archive_state_counts"]
                assert actual["context"][y]["scenarios"][k]["four"] == z["matched_all_four_targets"]
        private = os.environ.get("QUANTAI_TREASURY_PRIVATE_ROOT")
        if private:
            root = Path(private)
            assert native.receipt_bytes(root/"treasury-current-private", root, root/"cftc-multiyear-private",
                                        root/"cftc-current-private") == raw
