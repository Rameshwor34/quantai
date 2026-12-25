"""Source-pinned public synthetic evidence, independent arithmetic and tamper checks."""
import copy
import json
from pathlib import Path

import pytest

from quantai.research.synthetic_annex import PIN, canonical, sha, verify_annex

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "reports/synthetic_witness_annex.json"
EXPECTED = "94f13b36b86bcd81b633cdc1c909637d4cd293cca9de009bd0eb258953cdb378"


def body():
    x = json.loads(FILE.read_bytes())
    x.pop("content_sha256")
    return x


def reseal(x, path):
    wire = canonical(x | {"content_sha256": sha(canonical(x))}) + b"\n"
    path.write_bytes(wire)
    return sha(wire)


def reseal_witness(w):
    w.pop("receipt_sha256")
    w["receipt_sha256"] = sha(canonical(w))


def test_pinned_annex_and_no_raw_event_arrays():
    result = verify_annex(ROOT, FILE, EXPECTED)
    assert result["verified"] and result["revision"] == PIN
    assert result["graph_trials"] == 12 and result["covariance_targets"] == 48
    assert result["source_files"] == 146
    def keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield k
                yield from keys(v)
        elif isinstance(node, list):
            for v in node:
                yield from keys(v)
    assert not ({"events", "raw_predictions", "raw_labels", "node_ids", "returns"} & set(keys(body()["witnesses"])))


def test_independent_pin_and_resealed_summary_tamper(tmp_path):
    x = body()
    x["summary"]["covariance"]["certified_targets"] = 47
    p = tmp_path / "wrong.json"
    digest = reseal(x, p)
    with pytest.raises(ValueError, match="independent hash"):
        verify_annex(ROOT, p, EXPECTED)
    with pytest.raises(ValueError, match="reduced summary"):
        verify_annex(ROOT, p, digest)


def test_resealed_source_inventory_tamper(tmp_path):
    x = body()
    x["source_inventory"]["scripts/run_conformal_shift.py"]["sha256"] = "0" * 64
    x["source_inventory_sha256"] = sha(canonical(x["source_inventory"]))
    p = tmp_path / "wrong.json"
    with pytest.raises(ValueError, match="exact source"):
        verify_annex(ROOT, p, reseal(x, p))


@pytest.mark.parametrize("study,match", [
    ("conformal", "support or infinite"),
    ("covariance", "certificate or reconciliation"),
    ("graph", "coverage or support"),
    ("selective", "coverage, subgroup or risk"),
])
def test_resealed_invalid_witness_arithmetic(tmp_path, study, match):
    x = body()
    w = copy.deepcopy(x["witnesses"][study])
    if study == "conformal":
        o = w["cells"][0]["methods"]["absolute_split"]["overall"]
        o["finite_intervals_descriptive"] -= 1
    elif study == "covariance":
        o = w["panels"][0]["rebalances"][0]["estimators"]["sample_ddof1"]
        o["certificate"]["scaled_gap"] = 1.
    elif study == "graph":
        o = w["records"][0]["result"]["evaluations"]["0.1"]["marginal"]
        o["empty"] += 1
    else:
        o = w["cells"][0]["policies"]["risk_calibration_control"]["confidence"]["overall"]
        o["accepted_total_descriptive"] += 1
    if study != "graph":
        reseal_witness(w)
    x["witnesses"][study] = w
    p = tmp_path / "wrong.json"
    with pytest.raises(ValueError, match=match):
        verify_annex(ROOT, p, reseal(x, p))


def test_resealed_wrong_revision(tmp_path):
    x = body()
    x["revision"] = "a" * 40
    p = tmp_path / "wrong.json"
    with pytest.raises(ValueError, match="fixed published"):
        verify_annex(ROOT, p, reseal(x, p))
