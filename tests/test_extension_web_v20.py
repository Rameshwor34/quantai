"""Generated source fixture byte parity and selective witness scope."""
import base64
import hashlib
import math
import re
import struct
from pathlib import Path

import pytest

from quantai.validate.selective_abstention import REGIMES, generate_cohorts

ROOT = Path(__file__).resolve().parents[1] / "apps/web/src"


# Exact byte identities read from the published M800 source tree (421b261...).
# The generator is pinned separately to the earlier M760 implementation.
FIXTURE_PINS = {
    "calibration": (512, "ef510f45792ea503546ff4098d34b0f00f81127d8527480c18e4c9ebc08d4acb"),
    "stationary": (1024, "7aeb1326accc2b286f682bb7a3eaf38c40ffc353c1a22fb0abe5f22bcb55a912"),
    "covariate_shift": (1024, "5d8b8635c33b86528e1f630f7469d198ee806092a80d04ff54bff4f54e099c7c"),
    "concept_ranking_shift": (
        1024,
        "d12b868c0421d78ff510ccce82aa0e0a640837f024f4eee6e0f055f0d31b9dd9",
    ),
}
GENERATOR_REVISION = "b692558ba10231ec07890809937d8a6b88c83cd1"
FLOAT_ABS_TOL = 2e-15
RECORD = struct.Struct("<ddBB")


def encoded_blocks():
    source = (ROOT / "lib/selectiveFixture.ts").read_text(encoding="utf-8")
    entries = re.findall(r'  ([a-z_]+):"([A-Za-z0-9+/=]+)"', source)
    assert len(entries) == len(FIXTURE_PINS)
    blocks = {key: base64.b64decode(value, validate=True) for key, value in entries}
    assert set(blocks) == set(FIXTURE_PINS)
    return blocks


def check_pinned_bytes(key, raw):
    count, sha = FIXTURE_PINS[key]
    assert len(raw) == count * RECORD.size
    assert hashlib.sha256(raw).hexdigest() == sha, "fixture byte digest mismatch"


def check_generated_values(raw, cohort):
    """Exact discrete values; tight absolute cross-platform expit tolerance."""
    assert len(raw) == len(cohort["forecast"]) * RECORD.size
    for i, (actual, expected) in enumerate(zip(
        RECORD.iter_unpack(raw),
        zip(cohort["forecast"], cohort["true_p"], cohort["y"], cohort["group"], strict=True),
        strict=True,
    )):
        q, p, y, group = actual
        q_expected, p_expected, y_expected, group_expected = expected
        assert (y, group) == (int(y_expected), int(group_expected)), f"discrete mismatch at {i}"
        for label, value, want in (("q", q, q_expected), ("p", p, p_expected)):
            assert math.isfinite(value) and 0 <= value <= 1
            assert math.isclose(value, float(want), rel_tol=0, abs_tol=FLOAT_ABS_TOL), (
                f"numeric drift at {i} {label}: {value} != {want}"
            )


@pytest.mark.parametrize("regime", REGIMES)
def test_exact_generated_selective_fixture(regime):
    blocks = encoded_blocks()
    model = (ROOT / "lib/selectiveWitness.ts").read_text(encoding="utf-8")
    assert f'SELECTIVE_REVISION="{GENERATOR_REVISION}"' in model
    # Verify all stored bytes independently, then compare this regime to its local generator.
    for key, raw in blocks.items():
        check_pinned_bytes(key, raw)
    cohorts = generate_cohorts(regime, 0)
    check_generated_values(blocks["calibration"], cohorts["calibration"])
    check_generated_values(blocks[regime], cohorts["test"])


def test_selective_fixture_rejects_numeric_and_byte_tampering():
    raw = encoded_blocks()["calibration"]
    generated = generate_cohorts("stationary", 0)["calibration"]
    q, p, y, group = RECORD.unpack_from(raw)
    changed = bytearray(raw)
    # This mutation exceeds the numerical tolerance even if the byte gate were bypassed.
    RECORD.pack_into(changed, 0, q + (1e-10 if q < .5 else -1e-10), p, y, group)
    with pytest.raises(AssertionError, match="numeric drift"):
        check_generated_values(bytes(changed), generated)
    with pytest.raises(AssertionError, match="fixture byte digest mismatch"):
        check_pinned_bytes("calibration", bytes(changed))
    # A single representable float step is allowed by the numeric comparison but must
    # still fail exact stored-byte admission. Discrete changes are never tolerated.
    RECORD.pack_into(changed, 0, math.nextafter(q, 1.0 if q < .5 else 0.0), p, y, group)
    check_generated_values(bytes(changed), generated)
    with pytest.raises(AssertionError, match="fixture byte digest mismatch"):
        check_pinned_bytes("calibration", bytes(changed))
    RECORD.pack_into(changed, 0, q, p, 1 - y, group)
    with pytest.raises(AssertionError, match="discrete mismatch"):
        check_generated_values(bytes(changed), generated)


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
