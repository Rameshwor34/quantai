import hashlib
import json
from pathlib import Path

import pytest

from quantai.research.commercial_sources import assess_lineage, load_policy

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "reports/commercial_source_policy.json"


def test_only_synthetic_is_candidate_never_release():
    result = assess_lineage(load_policy(POLICY), {"model": ("synthetic-fixture",), "synthetic-fixture": ()}, "model")
    assert result["synthetic_demo_candidate_only"] is True
    assert result["commercial_release_cleared"] is False


@pytest.mark.parametrize("source", ["binance-vision", "coinmetrics-community", "sec-fundamentals",
                                    "treasury-rates", "ecb-fx-reference", "customer-authorized-data", "unknown"])
def test_any_real_or_unknown_source_blocks_descendants(source):
    graph = {"report": ("model",), "model": (source, "synthetic-fixture"), source: (), "synthetic-fixture": ()}
    result = assess_lineage(load_policy(POLICY), graph, "report")
    assert result["synthetic_demo_candidate_only"] is False
    assert result["commercial_release_cleared"] is False
    assert {r["source_id"] for r in result["declared_sources"]} == {source, "synthetic-fixture"}


@pytest.mark.parametrize("graph,target", [
    ({"a": ("a",)}, "a"),
    ({"a": ("b",)}, "a"),
    ({"a": (), "b": ()}, "a"),
    ({"a": ("synthetic-fixture", "synthetic-fixture"), "synthetic-fixture": ()}, "a"),
    ({"synthetic-fixture": ("unknown",), "unknown": ()}, "synthetic-fixture"),
    ({"a": ["b"], "b": ()}, "a"),
])
def test_invalid_lineage_rejected(graph, target):
    with pytest.raises(ValueError):
        assess_lineage(load_policy(POLICY), graph, target)


def test_policy_pin_rejects_modified_even_if_json_valid(tmp_path):
    data = json.loads(POLICY.read_text(encoding="utf-8"))
    data["sources"][0]["class"] = "synthetic-fixture"
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="digest mismatch"):
        load_policy(path)


def test_duplicate_and_unsorted_policy_keys_rejected(tmp_path):
    path = tmp_path / "policy.json"
    raw = POLICY.read_bytes().replace(b'"checked_on": "2026-12-26"', b'"checked_on": "2026-12-26", "checked_on": "2026-12-25"')
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="duplicate"):
        load_policy(path, hashlib.sha256(raw).hexdigest())
    data = json.loads(POLICY.read_bytes())
    data["sources"].reverse()
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    with pytest.raises(ValueError, match="sorted"):
        load_policy(path, hashlib.sha256(raw).hexdigest())
