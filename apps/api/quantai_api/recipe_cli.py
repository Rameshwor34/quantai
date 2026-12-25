"""Local command-line workflow for contract-bound synthetic research recipes."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from quantai_api.consumer_batch import (
    MAX_BATCH_ENVELOPE,
    compare_batches,
    draft_batch,
    execute_batch,
    execute_batch_chunk,
    finish_checkpoint,
    parse_batch_input,
    prepare_conditional_batch,
    review_batch,
    review_checkpoint,
    review_effective_batch,
    verify_batch_report,
)
from quantai_api.consumer_conformance import (
    MAX_CONFORMANCE_ENVELOPE,
    execute_conformance,
    make_plan,
    parse_conformance_input,
    review_plan,
    verify_conformance_report,
)
from quantai_api.consumer_contract import (
    admit_consumer,
    consumer_inventory,
    execute_local_declared,
    recipe_impact,
    verify_consumer_report,
)
from quantai_api.contract import canonical_json, contract_inventory
from quantai_api.contract_audit import (
    MAX_AUDIT_ENVELOPE,
    audit_contracts,
    capture_release,
    parse_audit_input,
    verify_audit,
)
from quantai_api.offline_client import (
    ClientContractError,
    _parse_json,
    execute_local,
    response_receipt,
    retry_advice,
)
from quantai_api.recipe_document import (
    MAX_DOCUMENT_BYTES,
    MAX_ENVELOPE_BYTES,
    conditional_document,
    draft_document,
    import_document,
    local_contract,
    parse_document,
    review_document,
)
from quantai_api.result_archive import ResultArchive
from quantai_api.result_document import (
    MAX_RESULT_ENVELOPE_BYTES,
    aggregate_result,
    compare_equivalent_results,
    compare_results,
    parse_result_envelope,
    proof_bundle,
    verify_proof_bundle,
    verify_result,
)
from quantai_api.runtime_compatibility import MAX_REPORT_BYTES, compare_releases, verify_runtime_report
from quantai_api.semantic_recipe import recipe_equivalence


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        # Avoid echoing unexpected user-provided arguments.
        self.print_usage(sys.stderr)
        self.exit(2, "invalid arguments; use --help for supported options\n")


def _parser() -> argparse.ArgumentParser:
    p = _Parser(description="Local QuantAI recipe workflow; synthetic research, no network or credentials.")
    commands = p.add_subparsers(dest="action", required=True)
    commands.add_parser("contract", help="show installed contract fingerprint")
    commands.add_parser("response-contract-coverage", help="aggregate declared success response shapes and headers")
    for name, description in (
        ("draft", "validate a JSON specification, dry-run by default"),
        ("review", "dry-run a portable recipe document"),
        ("conditional", "prepare conditional replay from document and aggregate receipt"),
        ("execute", "execute one recipe in local TestClient; explicit flag required"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--input", type=Path, help="read bounded JSON from file; default stdin")
        if name in ("draft", "conditional"):
            command.add_argument("--emit-recipe", action="store_true",
                                 help="explicitly emit portable recipe with normalized synthetic inputs")
        if name == "execute":
            command.add_argument("--execute-local", action="store_true",
                                 help="authorize one local ASGI request; never contacts network")
            command.add_argument("--attempt", type=int, choices=(1, 2), default=1,
                                 help="label one explicit attempt; no automatic retries")
    for name, description in (
        ("result", "build aggregate result from document and receipt; conditional success needs prior result"),
        ("verify-result", "verify an aggregate result entry or opt-in proof bundle without execution"),
        ("compare-results", "compare two compatible aggregate result entries; metadata only"),
        ("compare-equivalent-results", "compare independently verified effective-equivalent result entries"),
        ("recipe-equivalence", "review normalized effective inputs separately from exact wire identities"),
        ("proof-bundle", "explicitly bundle reviewed synthetic settings and aggregate result, no raw response"),
    ):
        command = commands.add_parser(name, help=description)
        command.add_argument("--input", type=Path, help="read bounded JSON from file; default stdin")
        if name == "proof-bundle":
            command.add_argument("--include-recipe", action="store_true",
                                 help="explicit opt-in to output normalized synthetic request settings")
    for name in ("result-archive-store", "result-archive-list", "result-archive-get"):
        command = commands.add_parser(name, help="explicit local content-addressed proof archive")
        command.add_argument("--directory", type=Path, required=True, help="existing regular local archive directory")
        if name in ("result-archive-store", "result-archive-get"):
            command.add_argument("--include-recipe", action="store_true", help="explicit opt-in to synthetic settings")
        if name == "result-archive-store":
            command.add_argument("--input", type=Path, help="bounded proof bundle JSON; default stdin")
        if name == "result-archive-get":
            command.add_argument("--digest", required=True, help="exact bundle digest")
    runtime = commands.add_parser("runtime-release-compare", help="compare fixed local requests on trusted reviewed local commits")
    runtime.add_argument("--prior", required=True)
    runtime.add_argument("--current", required=True)
    runtime.add_argument("--execute-local", action="store_true", help="explicitly execute both trusted local sources")
    verify_runtime = commands.add_parser("runtime-release-verify", help="verify aggregate report metadata only")
    verify_runtime.add_argument("--input", type=Path, help="bounded JSON report; default stdin")
    capture = commands.add_parser("capture-contract", help="capture exact tracked local Git release OpenAPI without HTTP")
    capture.add_argument("--commit", required=True, help="local hexadecimal Git revision")
    for name in ("audit-contracts", "verify-contract-audit"):
        command = commands.add_parser(name, help="static compatibility audit or verify deterministic audit receipt")
        command.add_argument("--input", type=Path, help="bounded prior/current release snapshot envelope; default stdin")
    commands.add_parser("consumer-inspect", help="inspect admitted response status/model/header rules")
    for name in ("consumer-execute", "consumer-verify", "recipe-impact"):
        command = commands.add_parser(name, help="declared response verification or offline recipe drift review")
        command.add_argument("--input", type=Path, help="bounded JSON from file; default stdin")
        if name == "consumer-execute":
            command.add_argument("--execute-local", action="store_true", help="explicit single credential-free local request")
    for name in ("batch-draft", "batch-review", "batch-execute", "batch-verify", "batch-conditional", "batch-compare", "batch-effective-review"):
        command = commands.add_parser(name, help="bounded local research batch review, execution or aggregate comparison")
        command.add_argument("--input", type=Path, help="bounded JSON batch input; default stdin")
        if name in ("batch-draft", "batch-conditional"):
            command.add_argument("--emit-manifest", action="store_true",
                                 help="explicitly output normalized synthetic recipe settings")
        if name == "batch-execute":
            command.add_argument("--execute-local", action="store_true",
                                 help="explicit sequential local TestClient batch; no retries")
    for name in ("batch-checkpoint-execute", "batch-checkpoint-review", "batch-checkpoint-finish"):
        command = commands.add_parser(name, help="bounded verified batch prefix continuation or export")
        command.add_argument("--input", type=Path, help="bounded manifest/checkpoint envelope; default stdin")
        if name == "batch-checkpoint-execute":
            command.add_argument("--execute-local", action="store_true", help="explicit chunk of unrecorded local requests")
            command.add_argument("--max-attempts", type=int, choices=range(1,7), default=1)
    for name in ("conformance-draft", "conformance-review", "conformance-execute", "conformance-verify"):
        command = commands.add_parser(name, help="bounded local equivalent-wire conformance workflow")
        command.add_argument("--input", type=Path, help="bounded JSON input; default stdin")
        if name == "conformance-draft":
            command.add_argument("--emit-plan", action="store_true", help="explicitly output reviewed synthetic settings")
        if name == "conformance-execute":
            command.add_argument("--execute-local", action="store_true", help="explicit sequential local test only")
    return p


def _read(path: Path | None, *, envelope: bool = False, result: bool = False, audit: bool = False, batch: bool = False, conformance: bool = False) -> dict:
    limit = MAX_CONFORMANCE_ENVELOPE if conformance else MAX_BATCH_ENVELOPE if batch else MAX_AUDIT_ENVELOPE if audit else MAX_RESULT_ENVELOPE_BYTES if result else MAX_ENVELOPE_BYTES if envelope else MAX_DOCUMENT_BYTES
    try:
        if path is None:
            raw = sys.stdin.buffer.read(limit + 1)
        else:
            with path.open("rb") as source:
                raw = source.read(limit + 1)
    except OSError:
        raise ClientContractError("recipe input unavailable") from None
    return parse_conformance_input(raw) if conformance else parse_batch_input(raw) if batch else parse_audit_input(raw) if audit else parse_result_envelope(raw) if result else parse_document(raw, envelope=envelope)


def _print(payload: dict) -> None:
    sys.stdout.write(canonical_json(payload).decode("ascii") + "\n")


def _execute(document: dict, contract, attempt: int, *, consumer=None) -> tuple[dict, int]:
    # Explicit source checkout public bundle only. Never use arbitrary environment
    # overrides or perform a request to an external server.
    from fastapi.testclient import TestClient

    from quantai_api.main import app
    from quantai_api.store import WebStore

    recipe = import_document(contract, document)
    public = Path(__file__).resolve().parents[3] / "apps" / "web" / "public" / "data"
    if not (public / "index.json").is_file():
        raise ClientContractError("source checkout public demo bundle unavailable")
    previous = getattr(app.state, "store", None)
    had_store = hasattr(app.state, "store")
    app.state.store = WebStore(public)
    try:
        with TestClient(app) as client:
            if consumer is not None:
                report = execute_local_declared(client, consumer, recipe)
                return report, 0 if report["receipt"]["status_code"] in (200, 304) else 3
            verified, _ = execute_local(client, recipe)
    finally:
        if had_store:
            app.state.store = previous
        else:
            del app.state.store
    report = {
        "attempt": attempt,
        "receipt": response_receipt(recipe, verified),
        "retry_advice": retry_advice(recipe, verified, attempt=attempt),
    }
    return report, 0 if verified.status_code in (200, 304) else 3


def _execute_batch(consumer, manifest: dict, *, conformance: bool = False,
                   chunk: bool = False, checkpoint: dict | None = None, max_attempts: int = 1) -> tuple[dict, int]:
    from fastapi.testclient import TestClient

    from quantai_api.main import app
    from quantai_api.store import WebStore

    public = Path(__file__).resolve().parents[3] / "apps" / "web" / "public" / "data"
    if not (public / "index.json").is_file():
        raise ClientContractError("source checkout public demo bundle unavailable")
    previous = getattr(app.state, "store", None)
    had_store = hasattr(app.state, "store")
    app.state.store = WebStore(public)
    try:
        with TestClient(app) as client:
            if chunk:
                result = execute_batch_chunk(client, consumer, manifest, checkpoint=checkpoint, max_attempts=max_attempts)
            else:
                result = execute_conformance(client, consumer, manifest) if conformance else execute_batch(client, consumer, manifest)
    finally:
        if had_store:
            app.state.store = previous
        else:
            del app.state.store
    if chunk and not result["complete"]:
        return result, 0
    if conformance:
        return result, 0 if not (result["comparison_counts"]["difference"] or result["comparison_counts"]["unavailable"]) else 3
    failed = result["counts"]["verified_error"] + result["counts"]["verification_failure"] + result["counts"]["skipped"]
    return result, 3 if failed else 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        # Check explicit action before reading input or creating a TestClient.
        if args.action in ("execute", "consumer-execute", "batch-execute", "conformance-execute", "batch-checkpoint-execute") and not args.execute_local:
            raise ClientContractError("execution requires --execute-local")
        if args.action == "runtime-release-compare":
            if not args.execute_local:
                raise ClientContractError("execution requires --execute-local")
            report = compare_releases(Path(__file__).resolve().parents[3], args.prior, args.current)
            _print(report)
            return 0 if report["all_expected_statuses_met"] and report["counts"]["unchanged"] == 5 else 3
        if args.action == "runtime-release-verify":
            if args.input is None:
                raw = sys.stdin.buffer.read(MAX_REPORT_BYTES + 1)
            else:
                with args.input.open("rb") as source:
                    raw = source.read(MAX_REPORT_BYTES + 1)
            _print(verify_runtime_report(_parse_json(raw, max_bytes=MAX_REPORT_BYTES)))
            return 0
        if args.action == "capture-contract":
            _print(capture_release(Path(__file__).resolve().parents[3], args.commit))
            return 0
        if args.action in ("audit-contracts", "verify-contract-audit"):
            data = _read(args.input, audit=True)
            if args.action == "audit-contracts" and set(data) == {"prior", "current"}:
                _print(audit_contracts(data["prior"], data["current"]))
            elif args.action == "verify-contract-audit" and set(data) == {"prior", "current", "report"}:
                _print(verify_audit(data["prior"], data["current"], data["report"]))
            else:
                raise ClientContractError("invalid contract audit envelope")
            return 0
        if args.action == "recipe-impact":
            data = _read(args.input, audit=True)
            if set(data) != {"prior", "current", "document"}:
                raise ClientContractError("recipe impact requires prior/current snapshots and reviewed document")
            _print(recipe_impact(data["prior"], data["current"], data["document"]))
            return 0
        if args.action.startswith("conformance-"):
            from quantai_api.main import app

            schema = app.openapi()
            inventory = contract_inventory(schema)
            consumer = admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])
            data = _read(args.input, conformance=True)
            if args.action == "conformance-draft" and set(data) == {"documents"}:
                plan = make_plan(consumer, data["documents"])
            elif args.action == "conformance-review":
                plan = data
            elif args.action == "conformance-execute":
                result, status = _execute_batch(consumer, data, conformance=True)
                _print(result)
                return status
            elif args.action == "conformance-verify" and set(data) == {"plan", "report"}:
                _print(verify_conformance_report(consumer, data["plan"], data["report"]))
                return 0
            else:
                raise ClientContractError("invalid conformance workflow envelope")
            _print(plan if getattr(args, "emit_plan", False) else review_plan(consumer, plan))
            return 0
        if args.action.startswith("batch-"):
            from quantai_api.main import app

            schema = app.openapi()
            inventory = contract_inventory(schema)
            consumer = admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])
            data = _read(args.input, batch=True)
            if args.action == "batch-effective-review":
                _print(review_effective_batch(consumer, data))
                return 0
            if args.action == "batch-checkpoint-execute" and set(data) in ({"manifest"}, {"manifest", "checkpoint"}):
                if "checkpoint" in data and not isinstance(data["checkpoint"], dict):
                    raise ClientContractError("a supplied checkpoint must be a verified object")
                result, status = _execute_batch(consumer, data["manifest"], chunk=True,
                                                checkpoint=data.get("checkpoint"), max_attempts=args.max_attempts)
                _print(result)
                return status
            if args.action in ("batch-checkpoint-review", "batch-checkpoint-finish") and set(data) == {"manifest", "checkpoint"}:
                handler = review_checkpoint if args.action == "batch-checkpoint-review" else finish_checkpoint
                _print(handler(consumer, data["manifest"], data["checkpoint"]))
                return 0
            if args.action == "batch-draft" and set(data) == {"documents", "policy"}:
                manifest = draft_batch(consumer, data["documents"], policy=data["policy"])
            elif args.action == "batch-conditional" and set(data) == {"manifest", "report", "indexes"}:
                manifest = prepare_conditional_batch(consumer, data["manifest"], data["report"], data["indexes"])
            elif args.action == "batch-review":
                manifest = data
            elif args.action == "batch-execute":
                result, status = _execute_batch(consumer, data)
                _print(result)
                return status
            elif args.action == "batch-verify" and set(data) == {"manifest", "report"}:
                _print(verify_batch_report(consumer, data["manifest"], data["report"]))
                return 0
            elif args.action == "batch-compare" and set(data) == {"left", "right"}:
                a, b = data["left"], data["right"]
                if set(a) != {"manifest", "report"} or set(b) != {"manifest", "report"}:
                    raise ClientContractError("batch comparison requires two manifest/report pairs")
                _print(compare_batches(consumer, a["manifest"], a["report"], b["manifest"], b["report"]))
                return 0
            else:
                raise ClientContractError("invalid batch workflow envelope")
            _print(manifest if getattr(args, "emit_manifest", False) else review_batch(consumer, manifest))
            return 0
        if args.action in ("consumer-inspect", "consumer-execute", "consumer-verify"):
            from quantai_api.main import app

            schema = app.openapi()
            inventory = contract_inventory(schema)
            consumer = admit_consumer(canonical_json(schema), inventory, expected_sha256=inventory["canonical_schema_sha256"])
            if args.action == "consumer-inspect":
                _print(consumer_inventory(consumer))
                return 0
            data = _read(args.input, result=args.action == "consumer-verify")
            if args.action == "consumer-execute":
                report, status = _execute(data, consumer.admitted, 1, consumer=consumer)
                _print(report)
                return status
            if set(data) != {"document", "report"}:
                raise ClientContractError("consumer verification requires document and aggregate report")
            _print(verify_consumer_report(consumer, data["document"], data["report"]))
            return 0
        contract = local_contract()
        if args.action in ("result-archive-store", "result-archive-list", "result-archive-get"):
            if args.action == "result-archive-store" and not args.include_recipe:
                raise ClientContractError("archive persistence requires --include-recipe")
            archive = ResultArchive(contract, args.directory)
            if args.action == "result-archive-store":
                _print(archive.store(_read(args.input, result=True), include_recipe=True))
            elif args.action == "result-archive-list":
                _print(archive.inventory())
            else:
                _print(archive.get(args.digest, include_recipe=args.include_recipe))
            return 0
        if args.action == "response-contract-coverage":
            from quantai_api.main import app
            from quantai_api.response_contracts import response_coverage

            _print(response_coverage(app.openapi()) | {"canonical_schema_sha256": contract.schema_sha256})
            return 0
        if args.action == "contract":
            _print({
                "api_version": contract.api_version, "contract_sha256": contract.schema_sha256,
                "admitted_operation_count": len(contract.operation_ids),
                "scope": "Installed local contract; digest is not a signature.",
            })
            return 0
        if args.action in ("result", "verify-result", "compare-results", "compare-equivalent-results", "recipe-equivalence", "proof-bundle"):
            if args.action == "proof-bundle" and not args.include_recipe:
                raise ClientContractError("proof bundle requires explicit --include-recipe")
            data = _read(args.input, result=True)
            if args.action == "result":
                if set(data) not in ({"document", "receipt"}, {"document", "receipt", "parent_document", "parent_result"}):
                    raise ClientContractError("result input requires document and aggregate receipt")
                output = aggregate_result(contract, data["document"], data["receipt"],
                                          parent_document=data.get("parent_document"), parent_result=data.get("parent_result"))
            elif args.action == "verify-result":
                if "bundle_sha256" in data:
                    output = verify_proof_bundle(contract, data)
                else:
                    if set(data) not in ({"document", "result"}, {"document", "result", "parent_document", "parent_result"}):
                        raise ClientContractError("verification requires result and reviewed recipe")
                    output = verify_result(contract, data["document"], data["result"],
                                           parent_document=data.get("parent_document"), parent_result=data.get("parent_result"))
            elif args.action in ("compare-results", "compare-equivalent-results", "recipe-equivalence"):
                if set(data) != {"left", "right"}:
                    raise ClientContractError("comparison requires two result entries")
                handler = {"compare-results":compare_results, "compare-equivalent-results":compare_equivalent_results,
                           "recipe-equivalence":recipe_equivalence}[args.action]
                output = handler(contract, data["left"], data["right"])
            else:
                output = proof_bundle(contract, data)
            _print(output)
            return 0
        data = _read(args.input, envelope=args.action == "conditional")
        if args.action == "draft":
            document = draft_document(contract, data)
        elif args.action == "conditional":
            if set(data) != {"document", "receipt"}:
                raise ClientContractError("conditional input requires document and receipt")
            document = conditional_document(contract, data["document"], data["receipt"])
        elif args.action == "review":
            document = data
        else:
            report, status = _execute(data, contract, args.attempt)
            _print(report)
            return status
        # Portable output is opt-in; all routine reviews omit raw input values.
        if getattr(args, "emit_recipe", False):
            _print(document)
        else:
            _print(review_document(contract, document))
        return 0
    except Exception:
        # Do not include exception strings; callers can review schema and document
        # requirements without echoing potentially sensitive input or local paths.
        sys.stderr.write("recipe workflow rejected: invalid input, incompatible contract, or local verification failure\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
