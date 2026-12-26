"""Independent CLI-to-browser exact synthetic paper receipt parity."""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = "3f9c08adaa18c0218f03ce62f0974cfb08006a66d885691b45389bbe36276bcf"
FIXTURE_PIN = "fb7d33f640822765698316d6fa080d3ca1e7ea7cefc819e7606229a9455e8e8a"


def test_pinned_paper_viewer_exact_cli_replay(tmp_path):
    implementation = Path(os.environ.get("QUANTAI_PAPER_REPO_ROOT", str(ROOT)))
    fixture = implementation / "scripts/fixtures/paper_demo.json"
    script = implementation / "scripts/paper_replay.py"
    out = tmp_path / "paper-replay"
    subprocess.run(
        [sys.executable, "-B", str(script), "run", "--fixture", str(fixture),
         "--expected-fixture-sha256", FIXTURE_PIN, "--out", str(out)],
        cwd=implementation, check=True, capture_output=True, timeout=60,
    )
    actual = (out / "receipt.json").read_bytes()
    assert hashlib.sha256(actual).hexdigest() == PIN
    result = subprocess.run(
        ["node", "tests/extension-web-v28.cjs", "--parity"],
        cwd=ROOT / "apps/web", check=True, capture_output=True, timeout=60,
    )
    assert result.stdout == actual
    subprocess.run(
        [sys.executable, "-B", str(script), "verify", "--fixture", str(fixture),
         "--expected-fixture-sha256", FIXTURE_PIN, "--receipt", str(out / "receipt.json"),
         "--expected-receipt-sha256", PIN],
        cwd=implementation, check=True, capture_output=True, timeout=60,
    )
