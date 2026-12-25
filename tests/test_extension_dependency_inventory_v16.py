"""Declared dependency inventory, exact Git reproduction and negative controls."""
import copy
import json
from pathlib import Path

import pytest

from quantai.research.dependency_inventory import (
    PY_REF,
    ROOT_REF,
    WEB_REF,
    build_inventory,
    encode,
    marker_environment,
    npm_purl,
    sha,
    validate_inventory,
    verify_inventory,
)

ROOT=Path(__file__).resolve().parents[1]
REV="2110c761b18f64cc2f819cd7f550f167c342684f"
FILE=ROOT/"reports/dependency_inventory_cdx.json"
FILE_SHA="e02996b00f8691a64b61b0a4594db6c6b37a1daf855e137ee3415419cf15dfc0"


@pytest.fixture
def value():
    return json.loads(FILE.read_bytes())


def test_actual_declared_dependency_inventory_exactly_reproduced(value):
    actual=verify_inventory(ROOT,FILE,FILE_SHA)
    assert actual["revision"]==REV and actual["verified_exact_source_reproduction"]
    assert actual["python_components"]==112 and actual["npm_components"]==122
    assert actual["relationship_count"]==194 and actual["formal_schema_validation"] is False
    assert encode(build_inventory(ROOT,REV))==FILE.read_bytes()
    metadata={p["name"]:p["value"] for p in value["metadata"]["properties"]}
    assert json.loads(metadata["quantai:python_profile_counts"])=={"darwin-arm64":92,"darwin-x64":92,"linux-arm64":111,"linux-x64":111,"win32-x64":93}
    assert metadata["quantai:python_graph"].startswith("direct edges only")
    assert "hashes" not in value["components"][0]


def test_explicit_markers_purl_and_unknown_python_transitive_edges(value):
    assert marker_environment("linux-arm64")["platform_machine"]=="aarch64"
    assert marker_environment("win32-x64")["python_full_version"]=="3.12.0"
    assert npm_purl("@next/swc-win32-x64-msvc","14.2.33")=="pkg:npm/%40next/swc-win32-x64-msvc@14.2.33"
    graph={d["ref"]:d["dependsOn"] for d in value["dependencies"]}
    assert set(graph[ROOT_REF])=={PY_REF,WEB_REF}
    assert not any(ref.startswith("quantai:pypi:") for ref in graph)
    assert all(x.startswith("quantai:pypi:") for x in graph[PY_REF])


@pytest.mark.parametrize("mutation,match",[
    (lambda b:b["components"].append(copy.deepcopy(b["components"][0])),"duplicate"),
    (lambda b:b["dependencies"][0]["dependsOn"].append("missing"),"unresolved"),
    (lambda b:b["metadata"]["properties"].append(copy.deepcopy(b["metadata"]["properties"][0])),"duplicate"),
    (lambda b:b.update(vulnerabilities=[]),"unexpected BOM"),
])
def test_invalid_profile_refused(value,mutation,match):
    mutation(value)
    with pytest.raises(ValueError,match=match):
        validate_inventory(value)


def test_resealed_component_version_drift_refused_by_source_reproduction(value,tmp_path):
    item=next(c for c in value["components"] if c["type"]=="library")
    item["version"]="0.0.0"
    p=tmp_path/"edited.json"
    p.write_bytes(encode(value))
    with pytest.raises(ValueError,match="source reproduction"):
        verify_inventory(ROOT,p,sha(p.read_bytes()))
    with pytest.raises(ValueError,match="pinned BOM digest"):
        verify_inventory(ROOT,p,FILE_SHA)
