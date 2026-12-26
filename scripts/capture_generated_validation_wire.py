"""Capture exact generated in-process API wire bytes with independent SDK expectations."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"apps/api"), str(ROOT/"src")]

from starlette.testclient import TestClient  # noqa: E402

from quantai import sdk_local_jobs as jobs  # noqa: E402
from quantai.paper.journal import _checked_local_path  # noqa: E402
from quantai.paper.model import canonical  # noqa: E402
from quantai.research.external_strategy_validation import write_receipt  # noqa: E402
from quantai.research.private_validation_project import _output_path  # noqa: E402
from quantai.research.validation_change_control import digest, pinned_read, require  # noqa: E402
from quantai_api.generated_validation import (  # noqa: E402
    FIXTURES,
    MAX_OUTPUT,
    ROUTE,
    VERSION,
    create_generated_validation_app,
    expected_response,
    load_fixture,
    request_for,
)
from quantai_api.generated_validation_client import MAX_SCHEMA, admit_schema  # noqa: E402
from quantai_api.local_transport import send_local  # noqa: E402
from quantai_api.offline_client import _parse_json  # noqa: E402

CAPTURE = "quantai-generated-validation-wire-capture-v1"
EXPECTATIONS = "quantai-generated-validation-wire-expectations-v1"
CAPTURE_FILE = "wire-capture.json"
EXPECTATIONS_FILE = "sdk-expectations.json"


def capture(fixtures: Path, openapi: Path, openapi_pin: str, output: Path) -> dict:
    output = _output_path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("wire capture output already exists")
    schema = pinned_read(_checked_local_path(openapi, exists=True), openapi_pin, MAX_SCHEMA)
    app = create_generated_validation_app(fixtures)
    require(canonical(app.openapi()) == schema, "reviewed OpenAPI fixture mismatch")
    files = {}
    expected = {}
    captured = []
    with TestClient(app) as transport:
        admit_schema(transport, openapi_pin)
        for family in FIXTURES:
            fixture = load_fixture(fixtures, family)
            request = canonical(request_for(fixture).model_dump(mode="json"))
            # Compute SDK expectation separately from the ASGI response. Only
            # approved synthetic fixture bytes are ever loaded by this workflow.
            local_result = expected_response(fixture)
            expectation = {
                "family": family, "fixture_id": local_result.fixture_id, "units": local_result.units,
                "source_sha256": local_result.source_sha256, "metadata_sha256": local_result.metadata_sha256,
                "source_bytes": len(fixture.source.data), "metadata_bytes": len(fixture.metadata.data),
                "request_sha256": digest(request), "native_status": local_result.native_status,
                "native_receipt_sha256": local_result.native_receipt_sha256,
                "preflight_sha256": local_result.preflight_sha256,
                "redacted_summary_sha256": local_result.redacted_summary_sha256,
            }
            status, wire, headers = send_local(transport, "POST", ROUTE, request, {
                "accept": "application/json", "content-type": "application/json",
            })
            require(status == 200 and headers.get("content-type") == "application/json"
                    and headers.get("cache-control") == "private, no-store"
                    and headers.get("x-quantai-generated-contract") == VERSION, "generated wire metadata mismatch")
            require(canonical(_parse_json(wire, max_bytes=MAX_OUTPUT)) == canonical(local_result.model_dump(mode="json")),
                    "generated wire bytes differ from independent SDK result envelope")
            req_name, res_name = family+"-request.json", family+"-response.json"
            files[req_name], files[res_name] = request, wire
            expected[family] = expectation
            captured.append({
                "family": family, "request_file": req_name, "request_sha256": digest(request),
                "response_file": res_name, "response_sha256": digest(wire), "status_code": status,
                "content_type": headers["content-type"], "cache_control": headers["cache-control"],
                "contract_header": headers["x-quantai-generated-contract"],
            })
    expected_body = {
        "schema": EXPECTATIONS, "openapi_sha256": openapi_pin, "scope": "independent_local_sdk_generated_only",
        "families": expected, "actual_independent_validation": False,
    }
    files[EXPECTATIONS_FILE] = canonical(expected_body)+b"\n"
    index = canonical({
        "schema": CAPTURE, "openapi_sha256": openapi_pin, "scope": "generated_in_process_testclient_wire_only",
        "records": captured, "actual_customer_data_used": False,
    })+b"\n"
    output.mkdir()
    for name, raw in sorted(files.items()):
        write_receipt(output/name, raw)
    jobs._readback(output, files)
    write_receipt(output/CAPTURE_FILE, index)
    jobs._readback(output, {**files, CAPTURE_FILE: index})
    return {
        "capture_sha256": digest(index), "expectations_sha256": digest(files[EXPECTATIONS_FILE]),
        "openapi_sha256": openapi_pin, "generated_families": len(captured), "external_network_used": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixtures", type=Path, default=ROOT/"tests/fixtures")
    p.add_argument("--openapi", type=Path, required=True)
    p.add_argument("--openapi-sha256", required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    a = p.parse_args()
    try:
        print(json.dumps(capture(a.fixtures, a.openapi, a.openapi_sha256, a.output_dir), sort_keys=True))
    except (ValueError, OSError, TypeError, KeyError, ArithmeticError):
        print("Generated wire capture refused: review fixed fixture/schema pins and local output.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
