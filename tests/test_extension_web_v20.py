"""Generated source fixture byte parity and selective witness scope."""
import base64
import re
import struct
from pathlib import Path

import pytest

from quantai.validate.selective_abstention import REGIMES, generate_cohorts

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


def encode(cohort):
    return base64.b64encode(b"".join(
        struct.pack("<ddBB", float(q), float(p), int(y), int(g))
        for q, p, y, g in zip(
            cohort["forecast"], cohort["true_p"], cohort["y"], cohort["group"], strict=True
        )
    )).decode()


@pytest.mark.parametrize("regime", REGIMES)
def test_exact_generated_selective_fixture(regime):
    source = (ROOT / "lib/selectiveFixture.ts").read_text(encoding="utf-8")
    decode = dict(re.findall(r'  ([a-z_]+):"([A-Za-z0-9+/=]+)"', source))
    cohorts = generate_cohorts(regime, 0)
    assert decode["calibration"] == encode(cohorts["calibration"])
    assert decode[regime] == encode(cohorts["test"])


def test_selective_controls_keep_calibration_and_test_separate():
    model = (ROOT / "lib/selectiveWitness.ts").read_text(encoding="utf-8")
    component = (ROOT / "components/SelectiveWitness.tsx").read_text(encoding="utf-8")
    page = (ROOT / "app/method/page.tsx").read_text(encoding="utf-8")
    assert "<SelectiveWitness/>" in page
    assert "cal.map(({q,y})=>({q,y}))" in model
    assert "acceptance(test.map(r=>r.q),threshold)" in model
    assert "ALPHA/CUTOFFS.length" in model
    assert "binomialLower" in model
    assert "known_expected_accepted_risk" in model and "observed_accepted_risk" in model
    assert "infeasible diagnostic comparator" in component
    assert "not a test-risk guarantee after shift" in component
    assert "no event arrays/raw labels" in component
