"""Generated-only contract schema-review controls."""
import copy
import json
from pathlib import Path

import pytest

from quantai import generated_api_schema_compatibility as c
from quantai.research.validation_change_control import digest

FIXTURE = Path(__file__).parent / "fixtures" / "generated_validation_openapi_v1.json"


@pytest.fixture
def baseline():
    raw = FIXTURE.read_bytes()
    assert digest(raw) == c.BASELINE
    return raw


def check(raw, candidate):
    output = json.dumps(candidate, sort_keys=True).encode()
    return json.loads(c.review(raw, c.BASELINE, output, digest(output)))


def schema(doc, name="ForecastGeneratedRequest"):
    return doc["components"]["schemas"][name]


def post(doc):
    return doc["paths"][c.ROUTE]["post"]


def test_exact(baseline):
    raw = c.review(baseline, c.BASELINE, baseline, c.BASELINE)
    assert raw == c.review(baseline, c.BASELINE, baseline, c.BASELINE)
    r = json.loads(raw)
    assert r["status"] == "normalized_schema_equal" and r["exact_bytes_equal"]
    assert not r["runtime_acceptance_established"]


def test_annotations_and_order(baseline):
    doc = json.loads(baseline)
    schema(doc)["required"].reverse()
    schema(doc, "GeneratedResponse")["properties"]["family"]["enum"].reverse()
    post(doc)["requestBody"]["content"]["application/json"]["schema"]["oneOf"].reverse()
    post(doc)["summary"] = "Updated documentation"
    assert check(baseline, doc)["normalized_schema_equal"]


@pytest.mark.parametrize(("target", "field", "constraint", "new", "expected"), [
    ("ForecastGeneratedRequest", "horizon_minutes", "maximum", 20000, "directional_schema_change_review_required"),
    ("ForecastGeneratedRequest", "horizon_minutes", "maximum", 60, "breaking_change"),
    ("ForecastGeneratedRequest", "horizon_minutes", "minimum", 2, "breaking_change"),
    ("ForecastGeneratedRequest", "horizon_minutes", "minimum", 0, "directional_schema_change_review_required"),
    ("GeneratedResponse", "native_receipt_base64", "maxLength", 24000, "directional_schema_change_review_required"),
    ("GeneratedResponse", "native_receipt_base64", "maxLength", 26000, "breaking_change"),
    ("StrategyGeneratedRequest", "basis", "enum", ["net"], "breaking_change"),
    ("StrategyGeneratedRequest", "basis", "enum", ["net", "gross", "unknown_basis"], "breaking_change"),
    ("GeneratedResponse", "native_status", "enum", ["support_withheld"], "breaking_change"),
    ("GeneratedResponse", "trade_authorized", "const", True, "breaking_change"),
    ("ForecastGeneratedRequest", "units", "const", "percentage", "breaking_change"),
    ("GeneratedResponse", "fixture_id", "maxLength", 50, "breaking_change"),
])
def test_direction(baseline, target, field, constraint, new, expected):
    doc = json.loads(baseline)
    schema(doc, target)["properties"][field][constraint] = new
    assert check(baseline, doc)["status"] == expected


@pytest.mark.parametrize(("name", "field", "expected"), [
    ("ForecastGeneratedRequest", "horizon_minutes", "directional_schema_change_review_required"),
    ("ForecastGeneratedRequest", "family", "breaking_change"),
    ("GeneratedResponse", "native_receipt_base64", "breaking_change"),
])
def test_requiredness(baseline, name, field, expected):
    doc = json.loads(baseline)
    schema(doc, name)["required"].remove(field)
    assert check(baseline, doc)["status"] == expected


def test_optional_unknown_field(baseline):
    doc = json.loads(baseline)
    schema(doc)["properties"]["private_NEW_field"] = {"type": "string", "maxLength": 20}
    result = check(baseline, doc)
    assert result["status"] == "unknown_review_required" and "private_NEW_field" not in json.dumps(result)


def test_http_status(baseline):
    doc = json.loads(baseline)
    post(doc)["responses"]["418"] = copy.deepcopy(post(doc)["responses"]["400"])
    assert check(baseline, doc)["status"] == "breaking_change"


def test_width(baseline):
    doc = json.loads(baseline)
    schema(doc)["additionalProperties"] = True
    assert check(baseline, doc)["status"] == "unknown_review_required"


@pytest.mark.parametrize("mutation", ["remote_ref", "unsupported_pattern", "additional_keyword",
                                      "duplicate_enum", "noninteger_bound", "missing_required",
                                      "unknown_media", "unknown_component"])
def test_unknown_semantics(baseline, mutation):
    doc = json.loads(baseline)
    if mutation == "remote_ref":
        post(doc)["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] = "https://invalid.test/schema"
    elif mutation == "unsupported_pattern":
        schema(doc)["properties"]["as_of_utc"]["pattern"] = ".*"
    elif mutation == "additional_keyword":
        schema(doc)["properties"]["as_of_utc"]["format"] = "date-time"
    elif mutation == "duplicate_enum":
        schema(doc, "GeneratedResponse")["properties"]["family"]["enum"].append("fill")
    elif mutation == "noninteger_bound":
        schema(doc)["properties"]["horizon_minutes"]["minimum"] = 0.5
    elif mutation == "missing_required":
        schema(doc)["required"].append("not_declared")
    elif mutation == "unknown_component":
        doc["components"]["schemas"]["new_component"] = {}
    else:
        post(doc)["requestBody"]["content"]["text/plain"] = {}
    result = check(baseline, doc)
    assert result["status"] == "unknown_review_required"
    assert result["changes"] == [{"category": "unsupported_schema_semantics", "locus": "contract", "direction": "unknown"}]


def test_wrong_pins_and_duplicate_json(baseline):
    with pytest.raises(ValueError):
        c.review(baseline, "0"*64, baseline, c.BASELINE)
    with pytest.raises(ValueError):
        c.review(baseline, c.BASELINE, baseline, "0"*64)
    raw = b'{"paths":{},"paths":{} }'
    assert json.loads(c.review(baseline, c.BASELINE, raw, digest(raw)))["status"] == "unknown_review_required"


def test_local_replay(baseline, tmp_path):
    left, right, output = (tmp_path / x for x in ("left.json", "right.json", "review.json"))
    left.write_bytes(baseline)
    right.write_bytes(baseline)
    raw = c.review_paths(left, c.BASELINE, right, c.BASELINE)
    c.persist(output, raw)
    assert output.read_bytes() == raw
    with pytest.raises((ValueError, FileExistsError)):
        c.persist(output, raw)
