import json
from fractions import Fraction

import pytest

from quantai.research import generated_return_journey as j


@pytest.fixture
def generated(tmp_path):
    root = tmp_path/"run"
    return root, j.create(root)


def test_actual_journey_hand_oracle(generated):
    root, receipt = generated
    marker = json.loads((root/j.COMPLETE).read_bytes())
    native = json.loads((root/"direct"/j.direct.NATIVE).read_bytes())
    assert receipt["files"] == 33
    assert marker["eight_steps_completed"] and not any(marker["authorization"].values())
    expected = Fraction(101,100)*Fraction(98,100)*Fraction(103,100)-1
    benchmark = Fraction(1002,1000)*Fraction(1001,1000)*Fraction(995,1000)*Fraction(101,100)-1
    assert native["strategy"]["total_return"] == pytest.approx(float(expected))
    assert native["benchmark"]["total_return"] == pytest.approx(float(benchmark))
    assert native["strategy"]["max_drawdown"] == pytest.approx(0.02)
    assert [r["cost_bps"] for r in native["cost_sensitivity"]["scenarios"]] == [0,5,10,25,50]
    assert marker["native_receipt_sha256"] == j.paths._sha((root/"direct"/j.direct.NATIVE).read_bytes())
    assert (root/"job"/j.jobs.COMPLETE).read_bytes() == (root/"restored"/j.jobs.COMPLETE).read_bytes()


def test_independent_repeat_and_refusal(generated, tmp_path):
    root, result = generated
    other = tmp_path/"repeat"
    assert j.create(other) == result
    assert j.verify(root, result["completion_sha256"])["verified"]
    assert j.verify(other, result["completion_sha256"])["verified"]
    with pytest.raises(FileExistsError):
        j.create(root)
    with pytest.raises(ValueError):
        j.verify(root, "0"*64)


@pytest.mark.parametrize("rel", ["inputs/strategy.txt", "direct/PRIVATE-native-strategy-receipt.json",
                                 "prepared/job-spec.json", "job/job-run.json",
                                 "status/jobs-status.csv", "backup.zip", "restored/job-run.json", j.REPORT])
def test_any_tamper_refuses_whole_journey(generated, rel):
    root, result = generated
    p = root/rel
    p.write_bytes(p.read_bytes()+b"tampered")
    with pytest.raises(ValueError):
        j.verify(root, result["completion_sha256"])


def test_extra_inventory_refused(generated):
    root, result = generated
    (root/"status"/"extra.txt").write_bytes(b"unexpected")
    with pytest.raises(ValueError):
        j.verify(root, result["completion_sha256"])


def test_partial_failure_no_completion(tmp_path, monkeypatch):
    root = tmp_path/"partial"

    def refusing(*args, **kw):
        raise ValueError("simulated archive refusal")

    monkeypatch.setattr(j.archive, "pack", refusing)
    with pytest.raises(ValueError):
        j.create(root)
    assert (root/"status").exists()
    assert not (root/j.COMPLETE).exists()


def test_status_private_categorical_and_archive_scope(generated):
    root, _ = generated
    raw = (root/"status"/j.exchange.CSV).read_bytes()
    assert b"2026-01-02" not in raw and b"0.01" not in raw and b"strategy.txt" not in raw
    marker = json.loads((root/j.COMPLETE).read_bytes())
    a = j.archive.inspect(root/"backup.zip", marker["archive_sha256"])
    assert not a["source_replayed"] and not a["private_native_present"] and not a["public_sharing_cleared"]
    assert not any("private-native" in n for n in j.inventory(root, True) if n.startswith("restored/"))
